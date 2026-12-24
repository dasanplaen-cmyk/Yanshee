"""Yanshee clients (real YanAPI or --dry-run simulation), command sender thread and music player."""
import os
import random
import threading
import time

import config as C
from yanapi_loader import ROOT, load_yanapi

MUSIC_DIR = os.path.join(ROOT, "music")
MUSIC_EXTENSIONS = (".mp3", ".wav")  # the only formats the robot plays

# open_vision_stream returns this code ("Resource is not availble") if the stream is already open
STREAM_ALREADY_OPEN = 20001


def local_songs(music_dir=MUSIC_DIR):
    """Names of the songs in the local music/ folder ([] if it does not exist)."""
    if not os.path.isdir(music_dir):
        return []
    return sorted(f for f in os.listdir(music_dir) if f.lower().endswith(MUSIC_EXTENSIONS))


class DryRunRobot:
    """Simulates the servos. If given `stream` (a YanAPIRobot), it is used ONLY to open and close
    the real camera; the servos are never touched."""

    def __init__(self, servos, stream=None):
        self.angles = {s: 90 for s in servos}
        self.stream = stream

    def open_stream(self, resolution):
        if self.stream:
            self.stream.open_stream(resolution)
        else:
            print(f"[dry-run] open_vision_stream({resolution})")

    def close_stream(self):
        if self.stream:
            self.stream.close_stream()
        else:
            print("[dry-run] close_vision_stream()")

    def get_angles(self, names):
        return {n: self.angles[n] for n in names}

    def set_angles(self, angles, runtime_ms):
        print(f"[dry-run] set_servos_angles({angles}, runtime={runtime_ms})")
        self.angles.update(angles)
        return {"code": 0, "data": {n: True for n in angles}, "msg": "dry-run"}

    def rest(self):
        print("[dry-run] start_play_motion('reset')")


class YanAPIRobot:
    def __init__(self, ip):
        self.api = load_yanapi(ip, C.HTTP_TIMEOUT_S)
        self.print_battery()  # first request: fails here, with a clear error, if the robot is not reachable
        self.api.set_robot_volume_value(C.ROBOT_VOL)

    def print_battery(self):
        res = self.api.get_robot_battery_info()
        battery = res.get("data") or {}
        if res.get("code") != 0 or "percent" not in battery:
            print(f"[warning] could not read the robot battery: {res}")
            return
        charging = "charging" if battery.get("charging") else "not charging"
        print(f"Robot battery: {battery['percent']} % ({battery.get('voltage', 0) / 1000:.2f} V, {charging})")
        if battery["percent"] < C.LOW_BATTERY_PERCENT:
            print(f"[warning] low battery (< {C.LOW_BATTERY_PERCENT} %): the servos may lose strength "
                  "or the robot may shut down in the middle of the session.")

    def open_stream(self, resolution):
        res = self.api.open_vision_stream(resolution=resolution)
        if res.get("code") == STREAM_ALREADY_OPEN:
            # Left open by another program (or a previous run that did not close it): reuse it,
            # but with the resolution it was opened with, not necessarily `resolution`.
            print("[robot] camera stream was already open; reusing it")
        elif res.get("code") != 0:
            raise RuntimeError(f"open_vision_stream failed: {res}")

    def close_stream(self):
        self.api.close_vision_stream()

    def get_angles(self, names):
        """{servo: angle}, or {} if the read failed (the robot then sends an error or data = "{}")."""
        data = self.api.get_servos_angles(names).get("data")
        return data if isinstance(data, dict) else {}

    def set_angles(self, angles, runtime_ms):
        return self.api.set_servos_angles(angles, runtime_ms)

    def rest(self):
        self.api.start_play_motion(name="reset")


class CommandSender(threading.Thread):
    """Thread that sends only the latest pending command to the robot, at a fixed rate.

    This way detection never waits for the network and no queue of stale commands builds up. It is
    the only thread that moves the servos, so a command can never overtake a later one.
    """

    def __init__(self, robot, hz, on_sent=None):
        """on_sent(t, angles, runtime_ms, latency_s, response): called after every send (log)."""
        super().__init__(daemon=True)
        self.robot, self.period = robot, 1.0 / hz
        self.on_sent = on_sent
        self._lock = threading.Lock()
        self._pending = None  # (angles, runtime_ms)
        self._must_arrive = False  # the pending command is a move to home: retry it until it arrives
        self._halt = threading.Event()  # not `_stop`: that name hides a Thread method and breaks join()
        self._last_error = None

    def submit(self, angles, runtime_ms):
        if not angles:
            return
        with self._lock:
            # Merge, do not replace: each command only carries the servos that changed on that frame.
            # If replaced, a servo that changed two frames ago and was not sent yet would be lost (in
            # session2.csv, LeftShoulderFlex got 4 commands during 15 s of fast movement).
            if self._pending:
                merged = {**self._pending[0], **angles}
                runtime_ms = max(runtime_ms, self._pending[1])
            else:
                merged = dict(angles)
            self._pending = (merged, runtime_ms)

    def home(self, angles, runtime_ms):
        """Drop whatever is pending and send this instead, retrying until the robot accepts it."""
        with self._lock:
            self._pending, self._must_arrive = (dict(angles), runtime_ms), True

    def run(self):
        while not self._halt.is_set():
            t0 = time.monotonic()
            self.send_pending()
            self._halt.wait(max(0.0, self.period - (time.monotonic() - t0)))

    def send_pending(self):
        t0 = time.monotonic()
        with self._lock:
            job, self._pending = self._pending, None
            must_arrive, self._must_arrive = self._must_arrive, False
        if not job:
            return
        try:
            res = self.robot.set_angles(*job)
        except Exception as e:  # the network may fail: don't kill the loop
            res = {"code": "exception", "msg": str(e)}
        ok = self._report(job, res, t0)
        if must_arrive and not ok:
            with self._lock:
                if self._pending is None:  # unless something newer was requested meanwhile
                    self._pending, self._must_arrive = job, True

    def _report(self, job, res, t0):
        """Log the response and return whether the whole command was accepted."""
        # set_servos_angles replies {"code": 0, "data": {servo: true/false}}; if the robot rejects
        # the command or some servo, warn (once per kind of error, so as not to flood the console).
        data = res.get("data") if isinstance(res, dict) else None  # sometimes it is the string "{}"
        failed = [n for n, ok in data.items() if ok is False] if isinstance(data, dict) else []
        error = None
        if not isinstance(res, dict) or res.get("code") != 0:
            error = f"command rejected: {res}"
        elif failed:
            error = f"servos that did not accept the command: {failed}"
        if error and error != self._last_error:
            print(f"[robot] {error}  (command: {job[0]})")
        self._last_error = error
        if self.on_sent:
            self.on_sent(t0, job[0], job[1], time.monotonic() - t0, res)
        return error is None

    def stop(self):
        """Stop and wait for the command in flight, so that nothing is sent after the rest pose."""
        self._halt.set()
        if self.is_alive():
            self.join(timeout=C.HTTP_TIMEOUT_S + 1.0)


class MusicPlayer(threading.Thread):
    """Plays the songs on the robot in random order, starting the next one when the robot goes quiet.

    In its own thread because every request takes ~100 ms, i.e. three camera frames.
    """

    def __init__(self, api, songs, check_s):
        super().__init__(daemon=True)
        if not songs:
            raise ValueError("no songs to play")
        self.api, self.songs, self.check_s = api, list(songs), check_s
        self._queue = []
        self._wake = threading.Event()
        self._skip = self._halt = False

    def next_song(self):
        """Skip to the next song (returns immediately)."""
        self._skip = True
        self._wake.set()

    def _pick(self):
        if not self._queue:
            self._queue = random.sample(self.songs, len(self.songs))
        return self._queue.pop()

    def is_playing(self):
        data = self.api.get_media_music_state().get("data")
        return isinstance(data, dict) and data.get("status") == "run"

    def run(self):
        while not self._halt:
            try:
                skip, self._skip = self._skip, False
                if skip or not self.is_playing():
                    self.api.start_play_music(self._pick())
            except Exception as e:  # music must never interfere with the teleoperation
                print(f"[music] {e}")
            self._wake.wait(self.check_s)
            self._wake.clear()

    def stop(self):
        self._halt = True
        self._wake.set()
        if self.is_alive():
            self.join(timeout=C.HTTP_TIMEOUT_S + 1.0)
        self.api.stop_play_music()
