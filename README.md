# Yanshee mirror teleoperation

Make a UBTECH **Yanshee** humanoid copy your arm movements in real time from a camera.
A PC (or a Jetson) runs **MediaPipe Pose** on the video, turns your arm pose into angles for the
robot's six arm servos and sends them over Wi-Fi with the robot's REST API (`YanAPI`).
By default it works as a mirror: your right arm moves the robot's left arm.

Hand gestures arm/disarm the robot, an optional panel shows the video together with every servo
angle, and every session can be recorded to CSV to analyse detection and filtering offline.

> **The latest changes have only been tested in simulation**: the ROS 2 nodes, the arm control and the
> new timeouts ran with `dry_run` and automated tests, not on a real Yanshee. Start with `--dry-run` or
> `dry_run:=true`, which log the commands instead of moving the robot.

**Do I need ROS 2?** Only for the Xbox controller and the ROS nodes. The camera mirror is a plain Python
program that works without it.

| Ubuntu | ROS 2 | Python | Status |
|---|---|---|---|
| 24.04 | Jazzy | 3.12 | Latest changes built and tested here |
| 22.04 | Humble | 3.10 | Latest changes built and tested, in a `ros:humble` container |
| Others | Kilted, Rolling... | - | Not tested |

## Features

- Pose detection with MediaPipe Pose Landmarker (Tasks API, VIDEO mode) on the PC, not on the robot.
- Video from the robot's head camera (MJPEG stream) or from any local camera (`--source N`), which
  is much faster: ~30 fps vs. the robot's fixed ~10 fps.
- **Home sync**: the robot and the person both start from a T-pose; from then on the robot copies how
  far *you* move away from *your* T-pose, so it does not need a perfect one.
- Arm depth reconstructed from 2D foreshortening, because MediaPipe's depth barely sees movements
  towards the camera (see [How it works](#how-it-works)).
- Signed elbow (bending up and down) and both shoulder joints, with continuity between frames so the
  servos do not jump end to end.
- One Euro filter, deadband and step limit per servo; a sender thread that always sends the latest
  command and never queues stale ones.
- Safety: starts disarmed, arming requires holding the home pose, watchdog that disarms and sends the
  robot home if you are lost or the video freezes, legs and neck are never commanded, configurable
  servo limits, timeout on every request to the robot.
- Gestures: thumb up = arm, thumb down = disarm, middle finger = quit, victory = next song.
- `--vis`: one window with the video plus a panel with the state, a bar per servo (target and last
  sent value) and a 10 s plot.
- `--log`: per-frame CSV with raw landmarks, angles, targets and commands, plus the robot's responses.
- `--dry-run`: everything except moving the servos.
- **ROS 2 package** (Humble and Jazzy): a driver for the robot, an Xbox controller to walk, play motions
  and pose the arms, and the camera mirror as a node (see [ROS 2](#ros-2)).

## Architecture

```
 Yanshee (Raspberry Pi)                      PC / Jetson
 ┌───────────────────────┐   Wi-Fi    ┌────────────────────────────────────────────────┐
 │ camera -> MJPEG :8000 │ ─────────▶ │ 1. Frame reader thread (keeps only the latest) │
 │                       │            │    (robot camera, or a local USB camera)       │
 │                       │            │ 2. MediaPipe Pose + Gesture Recognizer         │
 │                       │            │ 3. Arm rebuild (2D depth) -> human angles      │
 │                       │            │ 4. Home sync -> servo targets (CALIB)          │
 │ REST API :9090        │ ◀───────── │ 5. One Euro + deadband + max step              │
 │   set_servos_angles   │   ~3-5 Hz  │ 6. Sender thread: latest command only          │
 └───────────────────────┘            │ 7. State machine, gestures, watchdog, UI, log  │
                                      └────────────────────────────────────────────────┘
```

## Requirements

- A Yanshee robot on the same network as the PC.
- Python 3.10 (Ubuntu 22.04) or 3.12 (Ubuntu 24.04), x86_64. The packages are in `requirements.txt`;
  OpenCV must be the GUI build, not `-headless`.
- `YanAPI.py` and `lib_ukit/` (UBTECH's SDK) are included in this repo, copied from the robot's
  Raspberry Pi. Their comments were translated into English; the code is UBTECH's, except for the fix
  described in [Setup](#setup).

## Setup

```bash
sudo apt install -y git wget python3-venv
git clone https://github.com/dasanplaen-cmyk/Yanshee.git ~/Yanshee
cd ~/Yanshee

python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt

# MediaPipe models, into config/
mkdir -p config
wget -P config https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_full/float16/latest/pose_landmarker_full.task
wget -P config https://storage.googleapis.com/mediapipe-models/gesture_recognizer/gesture_recognizer/float16/latest/gesture_recognizer.task
```

Set the robot IP in `src/config.py` (`ROBOT_IP`) or pass `--ip`.

**`YanAPI.py` fix for remote use.** The copy in this repo is already fixed. If you replace it with
the one from your robot, check `yan_api_init`: the original builds the URL as
`"http://" + robot_ip + ":9090/  v1/"` (two spaces). On the robot itself this goes unnoticed because
the default URL is used, but from a PC every call fails. It must be `":9090/v1/"`.

## Usage

```bash
# Real robot, local camera 2, video + angle panel
python src/mirror.py --ip 192.168.1.62 --source 2 --vis

# Robot camera, servos not moved
python src/mirror.py --ip 192.168.1.62 --dry-run

# Local webcam only, no robot at all
python src/mirror.py --dry-run --source 0 --vis

# Record a session for later analysis (the folder is created if needed)
python src/mirror.py --ip 192.168.1.62 --source 2 --log logs/session1.csv
```

| Option | Description |
|---|---|
| `--ip IP` | Robot IP (default `ROBOT_IP` in `config.py`) |
| `--source S` | Video source: local camera index (`0`, `2`, ...), a video file or a URL. Default: the robot's camera |
| `--res WxH` | Local camera resolution, e.g. `1920x1080` (default `1280x720`) |
| `--dry-run` | Do not move the servos (the robot's camera is still used unless `--source` is given) |
| `--vis` | Video and arm angles in the same window. Without it, only the video with a status line |
| `--log FILE.csv` | Record the session (see [Session logs](#session-logs)) |
| `--no-mirror` | Direct imitation (your right arm moves the robot's right arm) |
| `--music` | Play songs on the robot while it moves (see [Music](#music)) |

### Controls

| Action | Gesture (hold `GESTURE_HOLD_S`, 1 s) | Key (video window or terminal) |
|---|---|---|
| Arm (goes to SYNC) / disarm | thumb up / thumb down | `x` toggles |
| Add a mark to the log | – | `m` |
| Next song (`--music`) | victory | `n` |
| Quit (robot back to rest) | middle finger | `q` or Ctrl+C |

### States

1. **DISARMED**: the robot is at home (arms in a T-pose, all arm servos at 90) and does
   not follow you.
2. **SYNC**: after arming, stand in a T-pose with straight elbows and hold it for `HOME_HOLD_S`.
   Your angles at that moment become the reference.
3. **ARMED**: the robot follows you. Disarming, or not seeing your shoulders, elbows and
   wrists for `LOST_TIMEOUT_S` (or not receiving video for that long), sends the robot home and
   disarms. Quitting sends it to its rest pose.

Stand 2-3 m from the camera so your whole upper body including the hips is visible.

Without `--vis` the window shows only the video, with the state and notices in a small band at the
top left. With `--vis` a panel on the right shows the state (grey = DISARMED, yellow = SYNC,
red = ARMED), the fps, the detected gestures, and a bar per servo with its allowed range, home (90),
the target (coloured dot) and the last angle sent to the robot (white line), plus a 10 s plot.

### Music

`--music` plays the songs (`.mp3` or `.wav`) in the local `music/` folder on the robot, in random order, and every
`MUSIC_CHECK_S` seconds starts the next one if the robot has stopped playing. The robot plays files
from its own storage, so upload them first (it only uploads the ones the robot does not have):

```bash
python src/upload_music.py --ip 192.168.1.62 [--play SONG.mp3]   # --play: try the volume
```

The volume is `ROBOT_VOL` in `config.py`. `music/` is not part of the repo.

## ROS 2

`ros2/yanshee_teleop` is the same for ROS 2 Humble and Jazzy. All the nodes command the robot through a single
driver, which is the only one that talks to its REST API:

```
 joy_node --/joy--> teleop_twist_joy --/cmd_vel-----> yanshee_driver --HTTP--> Yanshee
    |---------------> gamepad_arms ----/arm_command-->    ^   |
    |-------------------------/joy (buttons)--------------+   +--> /joint_states, /battery_state
 camera ------------> arm_mirror ------/arm_command-->
```

### Install and build

If you do not have ROS 2 yet, follow the official guide:
[Humble](https://docs.ros.org/en/humble/Installation/Ubuntu-Install-Debs.html) for Ubuntu 22.04,
[Jazzy](https://docs.ros.org/en/jazzy/Installation/Ubuntu-Install-Debs.html) for Ubuntu 24.04.

Open a **new terminal without the venv** (run `deactivate` if the prompt starts with `(venv)`) and source
the line of your version:

```bash
source /opt/ros/humble/setup.bash   # Ubuntu 22.04
source /opt/ros/jazzy/setup.bash    # Ubuntu 24.04
```

From here on the commands are the same for both:

```bash
sudo apt install -y python3-colcon-common-extensions python3-rosdep
sudo rosdep init      # only the first time on this computer; it is fine if it says it already exists
rosdep update

cd ~/Yanshee
rosdep install --from-paths ros2 --ignore-src -y     # joy, teleop_twist_joy, requests
colcon build --base-paths ros2 --symlink-install
source install/setup.bash
```

If you cloned the repo somewhere else, also run `export YANSHEE_ROOT=/path/to/Yanshee`. Every new terminal
needs both `source` lines: the one of ROS and `source ~/Yanshee/install/setup.bash`. After changing ROS
version, delete `build`, `install` and `log` and build again.

### Run

```bash
# Xbox controller. First with dry_run: it only logs what it would send
ros2 launch yanshee_teleop teleop.launch.py dry_run:=true
ros2 launch yanshee_teleop teleop.launch.py robot_ip:=192.168.1.62

# Camera mirror (needs the venv from Setup)
ros2 launch yanshee_teleop mirror.launch.py source:=0 robot_ip:=192.168.1.62

# Both at the same time, each in its own terminal: walk with the controller while the camera moves the arms
ros2 launch yanshee_teleop teleop.launch.py robot_ip:=192.168.1.62
ros2 launch yanshee_teleop mirror.launch.py source:=0 driver:=false
```

### Xbox controller

| Control | Action |
|---|---|
| Hold **X** + left stick | Walk: vertical = forwards/backwards, horizontal = sidestep (speed up to 2 of 5) |
| Hold **RB** + left stick | Same, turbo (speed up to 5 of 5) |
| Hold **LB** + sticks | Pose the arms: each stick moves the arm on its side, centred = T-pose |
| Hold **LB** + **LT** / **RT** | Bend the left / right elbow |
| **A** / **B** / **Y** | Wave / bow / raise arms (only while standing still) |
| D-pad left / right | Turn (built-in "turn around" motion) |
| **Back** | **Emergency stop**: gait off, motions stopped, rest pose. Everything stays blocked until **Start** |
| **Start** | Unblock and go to the rest pose |

Releasing X (or losing the controller for `cmd_timeout`, 0.5 s) stops walking. The gait API takes
integer speeds in [-5, 5] and has no turn rate, so the stick's horizontal axis becomes a sidestep.

### Driver interface

| Name | Type | Meaning |
|---|---|---|
| `cmd_vel` (sub) | `geometry_msgs/Twist` | Walking: `linear.x` forwards, `angular.z` + `linear.y` sidestep |
| `arm_command` (sub) | `sensor_msgs/JointState` | Arm servos by their YanAPI name, in rad; 0 = T-pose (servo at 90 deg) |
| `joy` (sub) | `sensor_msgs/Joy` | Buttons of the table above |
| `joint_states` (pub) | `sensor_msgs/JointState` | Measured arm angles, only while standing still |
| `battery_state` (pub) | `sensor_msgs/BatteryState` | Every `battery_period` seconds |
| `~/emergency_stop`, `~/rest` | `std_srvs/Trigger` | Same as Back and Start |

When the driver closes it stops the gait and, if it had moved the arms, sends the robot to its rest pose.

`arm_command` is clipped to the limits in `CALIB` and its speed is limited to `arm_speed`. The
parameters (speeds, `invert_v`/`invert_h`, ...) are in `ros2/yanshee_teleop/config/xbox.yaml`.

**Wi-Fi drops while walking.** The gait is started with no step limit (`gait_steps: 0`), so if the
network drops the stop command cannot reach the robot and it keeps walking until the connection is
back (the driver keeps retrying). With `gait_steps` > 0 the robot stops by itself after that many
steps and the driver renews the command every `gait_refresh` seconds. This mode has **not been tried on
the real robot** yet: check that renewing the command does not make the gait jerk before relying on it.

`arm_mirror` uses the project's venv because MediaPipe needs NumPy 2, and the system Python of ROS 2 has
NumPy 1. The driver uses the system Python.

### Problems

| Symptom | Fix |
|---|---|
| `ros2: command not found` | Source ROS in this terminal: `source /opt/ros/<humble or jazzy>/setup.bash` |
| `Package 'yanshee_teleop' not found` | `source ~/Yanshee/install/setup.bash` |
| `colcon build` fails with a missing module (`em`, `catkin_pkg`) | The venv is active: run `deactivate` and build again |
| `mirror.launch.py` does not find Python or MediaPipe | Do the [Setup](#setup) first, and set `YANSHEE_ROOT` if the repo is not in `~/Yanshee` |
| The controller does nothing | `ros2 topic echo /joy` has to change when you press a button. If not, try `joy_dev:=1` |

## How it works

### Arm angles (`retarget.py`)

The robot's shoulder is "pitch then abduction": `ShoulderRoll` swings the arm forwards/backwards and
`ShoulderFlex` opens it out to the side. Each person's arm is decomposed the same way:

- **pitch**: rotation about the shoulder axis (0 = arm in the plane of the body, 90 = forwards).
- **abduction**: opening out to the side (0 = down, 90 = T-pose, 180 = up over the side).
- **elbow**: signed elbow flexion (positive = forearm bends up in a T-pose, negative = down).

Every arm direction has two solutions, `(p, a)` and `(p + 180, 180 - a)`. The previous frame's
branch is kept while its pitch is reachable (`BRANCH_KEEP_DEG`); switching branch moves both shoulder
servos almost end to end. Near the T-pose the pitch is undefined (gimbal lock), so it is attenuated
towards 0, and the abduction is then computed as the one that best points the robot arm at yours.

### Depth from 2D foreshortening (`rebuild_arms`)

MediaPipe's world `z` compresses depth: with a forearm pointing at the camera it reported 7-29 deg of
elbow while the forearm was shortened to 10% in the image. So, after syncing in the T-pose (arms in
the image plane, full length visible), each segment's depth is computed from how much it shrinks in
the image, `sqrt(1 - r^2)`. Only the *sign* (towards or away from the camera) comes from MediaPipe,
made robust by `DepthSign` (median of the wrist and three hand points, median over 5 frames and a
3 cm hysteresis). If the upper arm and forearm are aligned in the image, the arm is treated as
straight and both segments share the depth and the upper arm's sign.

### Mapping to the robot (`config.py` → `CALIB`)

```
servo = home + sign * (human - human_at_home)      clipped to [min, max]
```

`human` says which human angle drives each servo, `home` is the servo angle in the home pose (90),
`sign` its direction and `min`/`max` the allowed range (inside the manufacturer's 0-180).

### Filtering and sending (`filters.py`, `robot.py`)

Each target goes through a One Euro filter, then a deadband (`DEADBAND_DEG`) and a maximum step per
command (`MAX_STEP_DEG`). `CommandSender` sends at most `SEND_HZ` commands per second and merges
pending servo values instead of replacing them, so a servo that changed is never lost. Going home drops
whatever was pending and is retried until the robot accepts it.

## Configuration

Everything is in `src/config.py`. The most relevant parameters:

| Parameter | Meaning |
|---|---|
| `CALIB` | Per-servo mapping: driving human angle, home, sign, min/max |
| `ARM_SERVOS` | Servos that may be commanded (comment out a side to test one arm) |
| `MIRROR` | Mirror mode (your right arm -> robot's left arm) |
| `ONE_EURO_MIN_CUTOFF`, `ONE_EURO_BETA` | Smoothing vs. lag |
| `DEADBAND_DEG`, `MAX_STEP_DEG`, `SEND_HZ`, `RUNTIME_MS` | Command shaping |
| `HOME_HOLD_S`, `HOME_TOL_DEG` | How long and how precisely the T-pose must be held to arm |
| `MIN_VISIBILITY`, `LOST_TIMEOUT_S` | When the person counts as lost |
| `LOCAL_CAMERA_*`, `UI_HEIGHT` | Local camera format/resolution/fps and window size |
| `GESTURE_HOLD_S`, `GESTURE_EVERY_N_FRAMES` | Gesture timing |

Verify the `sign` of every servo with `--dry-run --vis` before enabling the real robot: move one
arm and check that the corresponding bar moves in the expected direction.

## Session logs

`--log logs/session.csv` writes two files:

- `session.csv`: one row per processed frame with the state, the mark number, the raw MediaPipe
  landmarks (world and image coordinates and visibility for shoulders, elbows, wrists, hips and hand
  points), the human angles, and the target, smoothed and commanded value of each servo.
- `session_sent.csv`: one row per command sent to the robot with the response code and the latency.

The `state` column is `DISARMED`, `SYNC` or `ARMED`.

Press `m` between movements to split the recording into blocks. Because the raw landmarks are saved,
any change to the retargeting can be re-run on a recording without repeating the test.

## Tests

```bash
(cd src && env -u PYTHONPATH python -m pytest -p no:anyio)   # in the venv
(cd ros2/yanshee_teleop && python3 -m pytest test)             # system Python, does not need ROS
```

`test_retarget.py` covers the angle decomposition, branch continuity, depth rebuild, home sync,
filters and sender with synthetic poses; `test_gestures.py` covers gesture parsing and triggering;
`test_robot.py` and `test_mirror.py` cover network failures, frozen video and the shutdown. The ones in
`ros2/` cover the driver's logic (emergency stop, retries, limits) and the controller mapping.
(`env -u PYTHONPATH` and `-p no:anyio` avoid incompatible pytest plugins from ROS 2 and the system.)

## Project structure

| Path | Contents |
|---|---|
| `src/mirror.py` | Main loop: camera, pose and gestures, state machine, sending, watchdog, UI, log |
| `src/retarget.py` | Landmarks -> human angles -> servo targets; depth rebuild; home sync |
| `src/filters.py` | One Euro filter, deadband and step limit |
| `src/robot.py` | YanAPI client, dry-run simulator, sender thread, music player |
| `src/yanapi_loader.py` | Loads `YanAPI.py` with a timeout on every request |
| `src/dashboard.py` | `--vis` panel and the status overlay |
| `src/session_log.py` | `--log` CSV recording |
| `src/upload_music.py` | Uploads the songs in `music/` to the robot (for `--music`) |
| `src/config.py` | All parameters and the servo calibration |
| `src/test_*.py` | Tests |
| `config/` | MediaPipe `.task` models (downloaded, see Setup; not in the repo) |
| `YanAPI.py`, `lib_ukit/` | UBTECH SDK, copied from the robot |
| `ros2/yanshee_teleop/` | ROS 2 package: driver, Xbox controller and camera mirror nodes |
| `ros2/.../robot_worker.py` | Driver logic without ROS: gait, motions, arms, emergency stop |
| `ros2/.../driver.py`, `gamepad_arms.py`, `arm_mirror.py` | The nodes |
| `requirements.txt` | Python packages of the venv |
| `logs/`, `music/` | Local session recordings and songs (not in the repo) |

## Measured behaviour and known limitations

- **Robot camera**: always 640x480 at ~10 fps, whatever resolution is requested. A local camera in
  MJPG gives ~30 fps at 720p/1080p (YUYV only reaches 30 fps at 640x480).
- **Latency**: each `set_servos_angles` call takes ~290 ms to return (a read takes ~100 ms), so the
  robot receives ~3-4 commands per second and lags ~0.3-0.5 s behind you.
- **Arm pointing at the camera**: both segments are very short in the image and their direction is
  mostly noise; tracking is unreliable in that pose.
- **Forwards vs. backwards**: in the image both look the same; the sign comes from MediaPipe, which
  can be systematically wrong for arms behind the body.
- **Reach**: with `ShoulderRoll` limited to 10-170 (±80 deg of pitch) the robot cannot point its arm
  straight forwards at shoulder height; it stays at its limit instead of jumping between solutions.

## Safety

- The robot starts disarmed and only moves after the home sync.
- The camera teleoperation only commands the six arm servos, never the legs or the neck. Walking is only
  available from the ROS 2 driver, through the robot's own gait.
- Use `--dry-run --vis` first after any change to `CALIB`.
- Keep the robot on a stable surface with space around its arms; `q`, Ctrl+C or a thumb down stop it.

## Third-party components

- `YanAPI.py` and `lib_ukit/` are part of UBTECH's Yanshee SDK
  ([UBTEDU/Yanshee-SDK](https://github.com/UBTEDU/Yanshee-SDK),
  [YanAPI documentation](https://ubtrobot-new.oss-cn-shenzhen.aliyuncs.com/static/MINI/Yanshee/yanapi/html-en/YanAPI.html)).
- MediaPipe models from Google ([Pose Landmarker](https://ai.google.dev/edge/mediapipe/solutions/vision/pose_landmarker),
  [Gesture Recognizer](https://ai.google.dev/edge/mediapipe/solutions/vision/gesture_recognizer)).
