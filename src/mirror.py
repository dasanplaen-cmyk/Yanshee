"""Mirror teleoperation: camera -> MediaPipe (Jetson or PC) -> Yanshee arm servos.

Usage:
  python src/mirror.py --ip 192.168.1.62 --source 0 --vis   # real robot, local camera, angle panel
  python src/mirror.py --ip 192.168.1.62 --dry-run  # uses the robot camera but does not move servos
  python src/mirror.py --dry-run --source 0          # local webcam, no robot

Gestures (held for GESTURE_HOLD_S): thumb up = arm, thumb down = disarm, middle finger = quit,
victory = next song (with --music).
Keys (window or terminal): x arms/disarms (fallback for the gestures), m adds a mark to the log,
n next song, q quits (robot back to rest).
Starts DISARMED with the robot at home (arms in a T-pose). Arming goes to SYNC: also stand in a
T-pose with straight elbows and hold it for HOME_HOLD_S; then it arms and the robot follows you.
"""
import argparse
import contextlib
import os
import queue
import select
import sys
import tempfile
import termios
import threading
import time
import tty

import cv2
import mediapipe as mp
import numpy as np
from mediapipe.tasks import python as mpt
from mediapipe.tasks.python import vision

import config as C
from filters import JointSmoother
from retarget import (L_ELBOW, L_SHOULDER, L_WRIST, R_ELBOW, R_SHOULDER, R_WRIST,
                      HomeSync, arm_angles, default_reference, driving_sides, home_error, human_to_robot,
                      DepthSign, rebuild_arms, segment_lengths)
from dashboard import Dashboard, overlay
from robot import CommandSender, DryRunRobot, MusicPlayer, YanAPIRobot, local_songs
from session_log import SessionLog

# Paths relative to the project root, not to the folder the program is launched from
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LANDMARKER_MODEL = os.path.join(ROOT, "config", "pose_landmarker_full.task")
GESTURE_MODEL = os.path.join(ROOT, "config", "gesture_recognizer.task")
WINDOW = "Yanshee mirror"
QUIT_KEY, ARM_KEY, MARK_KEY, NEXT_SONG_KEY = "q", "x", "m", "n"
ARM_GESTURE, DISARM_GESTURE = "Thumb_Up", "Thumb_Down"
NEXT_SONG_GESTURE = "Victory"     # like the n key
QUIT_GESTURE = "Middle_Finger"    # like the q key. Not in MediaPipe's model: see is_middle_finger
HAND_CONNECTIONS = [(c.start, c.end) for c in vision.HandLandmarksConnections.HAND_CONNECTIONS]
KEY_JOINTS = [L_SHOULDER, R_SHOULDER, L_ELBOW, R_ELBOW, L_WRIST, R_WRIST]

HAND_LABEL_MARGIN = 10  # px above the hand
HAND_LABEL_COLOR = (88, 205, 54)  # vibrant green


class LatestFrame(threading.Thread):
    """Reads the video source and keeps only the latest frame (avoids buffer lag)."""

    def __init__(self, source, size=C.LOCAL_CAMERA_SIZE):
        """size: requested resolution if `source` is a local camera (index)."""
        super().__init__(daemon=True)
        self.source = source
        self.size = size
        self.cap = None
        self.frame, self.stamp = None, 0.0
        self.lock = threading.Lock()
        self.running = True

    def _open(self):
        if isinstance(self.source, int):
            # Local camera: request format, resolution and fps (by default OpenCV opens YUYV 640x480)
            cap = cv2.VideoCapture(self.source, cv2.CAP_V4L2)
            cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*C.LOCAL_CAMERA_FOURCC))
            cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.size[0])
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.size[1])
            cap.set(cv2.CAP_PROP_FPS, C.LOCAL_CAMERA_FPS)
            # 2 buffers, not 1: with a single one V4L2 waits for it to be returned before capturing
            # the next frame and the camera drops from 30 to 16 fps. This thread keeps the latest frame anyway.
            cap.set(cv2.CAP_PROP_BUFFERSIZE, 2)
        else:
            cap = cv2.VideoCapture(self.source)
            cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        if not cap.isOpened():
            return None
        if isinstance(self.source, int):
            fourcc = int(cap.get(cv2.CAP_PROP_FOURCC)).to_bytes(4, "little").decode(errors="ignore")
            print(f"[camera {self.source}] {fourcc} {int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))}x"
                  f"{int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))} at {cap.get(cv2.CAP_PROP_FPS):.0f} fps")
        return cap

    def run(self):
        # The robot's video server takes a moment to start and the Wi-Fi may drop: if there is no
        # connection or a read fails, reopen instead of retrying read() forever.
        while self.running:
            if self.cap is None:
                self.cap = self._open()
                if self.cap is None:
                    time.sleep(0.5)
                    continue
            ok, frame = self.cap.read()
            if not ok:
                self.cap.release()
                self.cap = None
                time.sleep(0.5)
                continue
            with self.lock:
                self.frame, self.stamp = frame, time.monotonic()
        if self.cap is not None:
            self.cap.release()

    def get(self):
        with self.lock:
            return self.frame, self.stamp


class ConsoleKeys(threading.Thread):
    """Reads single key presses from the terminal, without Enter, in addition to the OpenCV window.

    cv2.waitKey only receives keys while the video window has focus. cbreak mode (not raw) is used
    so that Ctrl+C keeps working.
    """

    def __init__(self):
        super().__init__(daemon=True)
        self.keys = queue.SimpleQueue()
        self.running = True
        self.fd = sys.stdin.fileno() if sys.stdin.isatty() else None
        self.old_attrs = None

    def start(self):
        if self.fd is None:
            return  # no terminal (e.g. redirected output): window only
        self.old_attrs = termios.tcgetattr(self.fd)
        tty.setcbreak(self.fd)
        super().start()

    def run(self):
        while self.running:
            ready, _, _ = select.select([self.fd], [], [], 0.1)
            if ready:
                self.keys.put(os.read(self.fd, 1).decode(errors="ignore"))

    def get(self):
        try:
            return self.keys.get_nowait()
        except queue.Empty:
            return None

    def stop(self):
        self.running = False
        if self.old_attrs is not None:
            termios.tcsetattr(self.fd, termios.TCSADRAIN, self.old_attrs)  # restore the terminal


def read_key(console):
    """Key pressed in the OpenCV window or in the terminal ('' if none)."""
    key = cv2.waitKey(1) & 0xFF
    if key != 0xFF:
        return chr(key).lower()
    ch = console.get() if console else None
    return ch.lower() if ch else ""


# Lines MediaPipe/LiteRT print while loading the models that are not problems: the "sparsity"
# warning (the .task files contain sparse tensors; XNNPACK runs them fine) and per-model init info.
NATIVE_LOG_NOISE = (
    "Sparsity tensors may not yet be fully supported",
    "Creating LiteRT environment", "RegisterAccelerator", "XNNPACK",
    "Flatbuffer model initialized", "Logging before InitGoogle",
    "Custom gesture classifier is not defined",
)


@contextlib.contextmanager
def filtered_native_stderr(noise=NATIVE_LOG_NOISE):
    """Hides the known noise lines that C++ code writes straight to stderr (fd 2).

    LiteRT and absl ignore GLOG_minloglevel / TF_CPP_MIN_LOG_LEVEL, so fd 2 is captured to a
    temporary file and, on exit, every line that is not known noise is written back (real errors,
    including those of a failed model load, are still shown).
    """
    sys.stderr.flush()
    saved = os.dup(2)
    with tempfile.TemporaryFile() as tmp:
        os.dup2(tmp.fileno(), 2)
        try:
            yield
        finally:
            sys.stderr.flush()
            os.dup2(saved, 2)
            os.close(saved)
            tmp.seek(0)
            for line in tmp.read().decode(errors="replace").splitlines():
                if line.strip() and not any(n in line for n in noise):
                    print(line, file=sys.stderr)


def make_landmarker(model_path):
    opts = vision.PoseLandmarkerOptions(
        base_options=mpt.BaseOptions(model_asset_path=model_path),
        running_mode=vision.RunningMode.VIDEO,
        num_poses=1,
        min_pose_detection_confidence=0.5,
        min_tracking_confidence=0.5,
    )
    return vision.PoseLandmarker.create_from_options(opts)


def make_gesture_model(model_path):
    # VIDEO mode: uses tracking between frames (faster and steadier than IMAGE)
    options = vision.GestureRecognizerOptions(
        base_options=mpt.BaseOptions(model_asset_path=model_path),
        running_mode=vision.RunningMode.VIDEO,
        num_hands=2,
    )
    return vision.GestureRecognizer.create_from_options(options)


def is_middle_finger(landmarks) -> bool:
    """Middle finger extended, index, ring and pinky folded (the thumb does not matter).

    A finger is extended if its tip is clearly further from the wrist than its middle knuckle (PIP),
    and folded otherwise. It is a ratio of distances: independent of hand size and rotation.
    """
    wrist = np.array([landmarks[0].x, landmarks[0].y])

    def reach(tip, pip):  # >1: finger extended; <1: folded
        t = np.linalg.norm(np.array([landmarks[tip].x, landmarks[tip].y]) - wrist)
        p = np.linalg.norm(np.array([landmarks[pip].x, landmarks[pip].y]) - wrist)
        return t / (p + 1e-9)

    middle = reach(12, 10)
    others = (reach(8, 6), reach(16, 14), reach(20, 18))  # index, ring, pinky
    return middle > 1.3 and all(r < 1.0 for r in others)


def detect_gestures(result) -> dict:
    """{'Left': gesture, 'Right': gesture}, with 'None' for a hand that is not seen or has no gesture.

    Note: MediaPipe labels the hand assuming a selfie (mirrored) image; with a non-mirrored camera
    'Left' is actually the person's right hand. It does not matter for arming/disarming.
    """
    gestures = {"Left": "None", "Right": "None"}
    for handedness, gesture in zip(result.handedness, result.gestures):
        if handedness and gesture and handedness[0].category_name in gestures:
            gestures[handedness[0].category_name] = gesture[0].category_name
    for handedness, landmarks in zip(result.handedness, getattr(result, "hand_landmarks", [])):
        if handedness and handedness[0].category_name in gestures and is_middle_finger(landmarks):
            gestures[handedness[0].category_name] = QUIT_GESTURE
    return gestures


class GestureTrigger:
    """Turns a held gesture into ONE event: fires once the gesture has been held for `hold_s` and does
    not fire again until it is released (otherwise disarming would send home on every frame)."""

    def __init__(self, hold_s: float):
        self.hold_s = hold_s
        self.gesture, self.since, self.fired = None, 0.0, False

    def update(self, gesture, t: float):
        """gesture: gesture seen on this frame (or None). Returns the gesture if it fires now."""
        if gesture != self.gesture:
            self.gesture, self.since, self.fired = gesture, t, False
            return None
        if gesture is None or self.fired or t - self.since < self.hold_s:
            return None
        self.fired = True
        return gesture

    def progress(self, t: float) -> float:
        if self.gesture is None or self.fired:
            return 0.0
        return min(1.0, (t - self.since) / self.hold_s)


def draw_hands(frame, result, gestures):
    """Draws on `frame` (BGR, in place) the 21 points of each hand, their connections and the gesture."""
    h, w = frame.shape[:2]
    for handedness, landmarks in zip(result.handedness, result.hand_landmarks):
        pts = [(int(p.x * w), int(p.y * h)) for p in landmarks]
        for a, b in HAND_CONNECTIONS:
            cv2.line(frame, pts[a], pts[b], (255, 255, 255), 1, cv2.LINE_AA)
        for x, y in pts:
            cv2.circle(frame, (x, y), 2, (0, 0, 255), -1)
        label = handedness[0].category_name
        x0 = min(x for x, _ in pts)
        y0 = max(15, min(y for _, y in pts) - HAND_LABEL_MARGIN)
        cv2.putText(frame, f"{label}: {gestures.get(label, 'None')}", (x0, y0), cv2.FONT_HERSHEY_DUPLEX,
                    0.5, HAND_LABEL_COLOR, 1, cv2.LINE_AA)


def parse_args(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--ip", default=C.ROBOT_IP)
    ap.add_argument("--dry-run", action="store_true", help="do not move the servos")
    ap.add_argument("--source", help="alternative video source (camera index such as 0, a video file or a URL)")
    ap.add_argument("--res", type=parse_resolution, default=C.LOCAL_CAMERA_SIZE, metavar="WxH",
                    help="local camera resolution, e.g. 1920x1080 (default %dx%d)" % C.LOCAL_CAMERA_SIZE)
    ap.add_argument("--no-mirror", action="store_true", help="direct imitation instead of mirror")
    ap.add_argument("--vis", action="store_true", help="video and arm angles in the same window")
    ap.add_argument("--log", metavar="SESSION.csv", help="record landmarks, angles and commands for later analysis")
    ap.add_argument("--music", action="store_true", help="play music on the robot while it moves")
    return ap.parse_args(argv)


def parse_resolution(text):
    try:
        width, height = (int(v) for v in text.lower().split("x"))
    except ValueError:
        raise argparse.ArgumentTypeError(f"expected WIDTHxHEIGHT, got {text!r}") from None
    return width, height


def load_models():
    for path in (LANDMARKER_MODEL, GESTURE_MODEL):
        if not os.path.exists(path):
            raise SystemExit(f"[error] missing model {path}: download it as explained in the README (Setup)")
    with filtered_native_stderr():
        return make_landmarker(LANDMARKER_MODEL), make_gesture_model(GESTURE_MODEL)


def safely(name, step):
    """Run one shutdown step: if the Wi-Fi dropped, a failed request must not skip the next ones."""
    try:
        step()
    except Exception as e:
        print(f"[exit] {name} failed: {e}")


def run(args, robot, music=None):
    """Main loop. `robot`: any object with the DryRunRobot interface. `music`: a MusicPlayer or None."""
    landmarker, gesture_model = load_models()  # before anything moves: it is what fails most easily
    if args.source is None:
        source = C.STREAM_URL.format(ip=args.ip)
    else:
        source = int(args.source) if args.source.isdigit() else args.source

    t_start = time.monotonic()
    log = SessionLog(args.log, C.ARM_SERVOS) if args.log else None
    on_sent = (lambda t, *rest: log.sent(t - t_start, *rest)) if log else None
    home_angles = {n: C.CALIB[n]["home"] for n in C.ARM_SERVOS}

    cam = LatestFrame(source, args.res)
    sender = CommandSender(robot, C.SEND_HZ, on_sent=on_sent)
    smoother = JointSmoother(C.DEADBAND_DEG, C.MAX_STEP_DEG, C.ONE_EURO_MIN_CUTOFF, C.ONE_EURO_BETA)
    console = ConsoleKeys()
    mirror = C.MIRROR and not args.no_mirror
    # Only the person's arms that drive an active servo must hold the home pose
    active_sides = driving_sides(C.ARM_SERVOS, mirror)

    # States: DISARMED --arm--> SYNC: robot at home, waiting for the person to hold the same pose
    # --> ARMED: the robot copies how far the person moves away from their home.
    # Disarm, or person/video lost: DISARMED and robot to home. q: quit and robot to rest.
    state, first_move = C.DISARMED, False
    sync = HomeSync(C.HOME_HOLD_S, C.HOME_TOL_DEG)
    reference = default_reference()  # until synced, a theoretical perfect T-pose
    prev_human = {}  # previous frame's angles, for arm_angles' branch hysteresis
    arm_lengths = {}  # full 2D upper arm/forearm length, measured when syncing (rebuild_arms)
    depth = DepthSign()  # robust upper arm/forearm depth sign (median + hysteresis)
    ui = Dashboard(C.ARM_SERVOS, C.CALIB, height=C.UI_HEIGHT) if args.vis else None
    trigger = GestureTrigger(C.GESTURE_HOLD_S)
    frame_count, gesture_res = 0, None
    last_stamp, pending_key = 0.0, ""

    def disarm(reason):
        nonlocal state
        state = C.DISARMED
        smoother.reset()
        sender.home(home_angles, C.HOME_RUNTIME_MS)
        print(f"DISARMED: {reason}")

    print("Person's arm(s) driving the robot: " + ", ".join(sorted(active_sides)).upper())
    print(f"Gestures (hold {C.GESTURE_HOLD_S:.0f} s): thumb up = arm (SYNC), thumb down = disarm, "
          f"middle finger = quit" + (", victory = next song" if music else "") + ".\n"
          f"Keys (window or terminal): {ARM_KEY} = arm/disarm, {MARK_KEY} = mark in the log, "
          + (f"{NEXT_SONG_KEY} = next song, " if music else "") + f"{QUIT_KEY} = quit")
    try:
        sender.start()
        sender.home(home_angles, C.HOME_RUNTIME_MS)
        if args.source is None:
            robot.open_stream(C.STREAM_RESOLUTION)
        cam.start()
        console.start()
        if music:
            music.start()

        # Without a window, waitKey gets no keys: until the first frame arrives there is no way to
        # quit with q, so wait with a time limit and exit with a clear error.
        print(f"Waiting for video from {source} ...")
        deadline = time.monotonic() + C.CAMERA_TIMEOUT_S
        while cam.get()[0] is None:
            if time.monotonic() > deadline:
                print(f"[error] no video from {source} after {C.CAMERA_TIMEOUT_S:.0f} s. "
                      "Is the robot (or the camera) on, and on the same network?")
                return
            time.sleep(0.1)
        cv2.namedWindow(WINDOW, cv2.WINDOW_NORMAL | cv2.WINDOW_KEEPRATIO)  # resizable
        last_seen = time.monotonic()

        while True:
            frame, stamp = cam.get()
            if stamp == last_stamp:
                # Waiting for a frame: the key is not lost, it stays pending for the next frame
                pending_key = pending_key or read_key(console)
                if pending_key == QUIT_KEY:
                    break
                # The watchdog must also run here: if the video freezes no more frames are processed
                if state != C.DISARMED and time.monotonic() - stamp > C.LOST_TIMEOUT_S:
                    disarm("[safety] video lost, robot sent home")
                continue
            last_stamp = stamp
            now = time.monotonic()
            t_ms = int((now - t_start) * 1000)

            image = mp.Image(image_format=mp.ImageFormat.SRGB, data=cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
            res = landmarker.detect_for_video(image, t_ms)
            if gesture_res is None or frame_count % C.GESTURE_EVERY_N_FRAMES == 0:
                gesture_res = gesture_model.recognize_for_video(image, t_ms)
            frame_count += 1
            gestures = detect_gestures(gesture_res)
            seen = set(gestures.values())
            # If each hand makes a different gesture: disarm (the safe choice) > quit > arm > next song
            gesture = next((g for g in (DISARM_GESTURE, QUIT_GESTURE, ARM_GESTURE, NEXT_SONG_GESTURE)
                            if g in seen), None)
            fired = trigger.update(gesture, now)

            status = state
            visible = False
            human = targets = smoothed = cmd = None
            if res.pose_world_landmarks:
                img_lms = res.pose_landmarks[0]
                visible = all((img_lms[i].visibility or 0) >= C.MIN_VISIBILITY for i in KEY_JOINTS)
            if visible:
                last_seen = now
                world = np.array([[p.x, p.y, p.z] for p in res.pose_world_landmarks[0]])
                img = np.array([[p.x * frame.shape[1], p.y * frame.shape[0]] for p in img_lms])
                if arm_lengths:
                    pts = rebuild_arms(world, img, arm_lengths, dz=depth.update(world))
                elif state == C.SYNC and C.DEPTH_FROM_2D:
                    # In a T-pose the arms are in the image plane: measure them in 2D. MediaPipe's z
                    # gives ~30 deg of elbow with a straight arm (session1.csv) and syncing failed.
                    pts = rebuild_arms(world, img, segment_lengths(img))
                else:
                    pts = world
                human = {side: arm_angles(pts, side, prev_human.get(side)) for side in ("left", "right")}
                prev_human = human
                if state == C.SYNC:
                    ref = sync.update({s: human[s] for s in active_sides}, now,
                                      frame=(world, img) if C.DEPTH_FROM_2D else None)
                    if ref is not None:
                        reference = {**reference, **ref}
                        arm_lengths.update({s: r["lengths"] for s, r in ref.items() if "lengths" in r})
                        prev_human = {}  # from now on the arms are measured rebuilt
                        state, first_move = C.ARMED, True
                        smoother.reset()
                        print("ARMED. The person's home reference: " + ", ".join(
                            f"{side} abd={r['abduction']:.0f} elbow={r['elbow']:.0f}" for side, r in ref.items()))
                targets = human_to_robot(human, C.CALIB, mirror, reference, C.ARM_SERVOS)
                smoothed = smoother.smooth(targets, now)
                if state == C.ARMED:
                    current = robot.get_angles(C.ARM_SERVOS) if first_move else {}
                    if current or not first_move:  # if the read failed, try again on the next frame
                        cmd = smoother.next_command(smoothed, current)
                        sender.submit(cmd, C.FIRST_MOVE_RUNTIME_MS if first_move else C.RUNTIME_MS)
                        first_move = False
                for p in img_lms:
                    cv2.circle(frame, (int(p.x * frame.shape[1]), int(p.y * frame.shape[0])), 3, (0, 255, 0), -1)
                if state == C.SYNC:
                    err = max(home_error(human[s]) for s in active_sides)
                    status = (f"SYNC: stand in a T-pose with straight elbows. "
                              f"Deviation {err:.0f}/{C.HOME_TOL_DEG:.0f}, {sync.progress(now) * 100:.0f}%")

            if log:
                lms = res.pose_landmarks[0] if res.pose_landmarks else None
                wlms = res.pose_world_landmarks[0] if res.pose_world_landmarks else None
                log.frame(now - t_start, state, wlms, lms, human, targets, smoothed, cmd)
            if not visible:
                depth.reset()  # its history no longer belongs to the current pose
                prev_human = {}  # no reliable continuity: the next branch is chosen from home
                if state == C.SYNC:
                    sync.reset()  # the home pose must be held continuously and fully visible

            # Watchdog: if the person is lost, disarm and send the robot home
            if state == C.ARMED and now - last_seen > C.LOST_TIMEOUT_S:
                disarm("[safety] person lost, robot sent home")

            draw_hands(frame, gesture_res, gestures)
            if not visible:
                status = f"{state}: person not fully visible (shoulders, elbows and wrists)"
            notes = []
            if trigger.progress(now) > 0:
                notes.append(f"Holding {trigger.gesture}: {trigger.progress(now) * 100:.0f}%")
            if log:
                notes.append(f"REC  {os.path.basename(args.log)}  (marks: {log.mark})")
            if ui:  # --vis: video + angle panel
                ui.add(now - t_start, smoothed)
                hands = f"Gestures: left {gestures['Left']} / right {gestures['Right']}"
                cv2.imshow(WINDOW, ui.render(frame, state, status, smoothed,
                                             smoother.sent if state == C.ARMED else {}, [hands] + notes))
            else:   # video only, with the state on top
                cv2.imshow(WINDOW, overlay(frame, state, status, notes))

            key = pending_key or read_key(console)  # each key is read only once and used here
            pending_key = ""
            if key == QUIT_KEY or fired == QUIT_GESTURE:
                break
            if music and (key == NEXT_SONG_KEY or fired == NEXT_SONG_GESTURE):
                music.next_song()
            if key == MARK_KEY and log:
                log.mark += 1
                print(f"[log] mark {log.mark}")
            if state == C.DISARMED and (fired == ARM_GESTURE or key == ARM_KEY):
                state = C.SYNC
                sync.reset()
                arm_lengths.clear()  # measured again in the new T-pose
                sender.home(home_angles, C.HOME_RUNTIME_MS)
                print("SYNC: robot at home; stand in a T-pose with straight elbows")
            elif state != C.DISARMED and (fired == DISARM_GESTURE or key == ARM_KEY):
                disarm("requested by the user")

    except KeyboardInterrupt:
        pass  # Ctrl+C: clean exit, the finally block sends the robot to rest
    finally:
        console.stop()  # first of all, restore the terminal
        sender.stop()  # nothing may be sent to the servos after the rest pose
        safely("rest pose", robot.rest)
        cam.running = False
        if cam.is_alive():
            cam.join(timeout=2)  # let it leave cap.read() (otherwise: 'FATAL: exception not rethrown')
        if args.source is None:
            safely("closing the camera stream", robot.close_stream)
        if music:
            safely("stopping the music", music.stop)
        if log:
            log.close()
            print(f"[log] session saved in {args.log}")
        # Close them here: if they close on their own when Python exits, MediaPipe prints __del__ errors
        landmarker.close()
        gesture_model.close()
        cv2.destroyAllWindows()


def main():
    args = parse_args()
    # With the robot camera, dry-run must still really turn it on
    real = YanAPIRobot(args.ip) if not args.dry_run or args.source is None else None
    robot = DryRunRobot(C.ARM_SERVOS, stream=real) if args.dry_run else real
    music = None
    if args.music:
        songs = local_songs()
        if args.dry_run or not songs:
            print("[music] disabled: " + ("--dry-run" if args.dry_run else "no songs in music/"))
        else:
            music = MusicPlayer(robot.api, songs, C.MUSIC_CHECK_S)
    run(args, robot, music)


if __name__ == "__main__":
    main()
