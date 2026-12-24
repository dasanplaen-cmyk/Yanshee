"""The only thread that talks to the robot. No ROS here, so it can be tested on its own.

Every call to the robot is an HTTP request (100-300 ms). The ROS callbacks only store what is wanted
and this thread sends it, so a slow or dropped Wi-Fi never blocks the callbacks.
"""
import threading
import time

ARM_SERVOS = ("RightShoulderRoll", "RightShoulderFlex", "RightElbowFlex",
              "LeftShoulderRoll", "LeftShoulderFlex", "LeftElbowFlex")
GAIT_STOPPED = (5, 7, 8)  # get_motion_gait_state: stopped, exited, idle
RUNTIME_MIN_MS, RUNTIME_MAX_MS = 200, 4000  # accepted by set_servos_angles


class RobotError(RuntimeError):
    """The robot answered, but with an error code."""


class DryRunApi:
    """Stands in for YanAPI with dry_run: logs the calls instead of moving the robot."""

    def __init__(self, log):
        self._log = log
        self._angles = {}

    def get_servos_angles(self, names):
        return {"code": 0, "data": {n: self._angles.get(n, 90) for n in names}}

    def get_robot_battery_info(self):
        return {"code": 0, "data": {}}

    def set_servos_angles(self, angles, runtime):
        self._angles.update(angles)
        self._log.info(f"[dry-run] set_servos_angles({angles}, {runtime})")
        return {"code": 0, "data": {}}

    def __getattr__(self, name):
        def call(*args, **kwargs):
            text = ", ".join([repr(a) for a in args] + [f"{k}={v!r}" for k, v in kwargs.items()])
            self._log.info(f"[dry-run] {name}({text})")
            return {"code": 0, "data": {}}
        return call


class RobotWorker(threading.Thread):
    """Gait, built-in motions, arm servos and a latched emergency stop.

    After emergency_stop() nothing moves until clear_stop(): the teleoperation nodes keep publishing
    while the operator holds the stick, so without the latch the robot would start again at once.
    """

    def __init__(self, api, log, *, arm_limits, rate_hz=5.0, cmd_timeout=0.5, gait_period=1, gait_steps=0,
                 gait_refresh=1.0, motion_speed="normal", arm_speed=120.0, state_period=1.0,
                 battery_period=30.0, on_state=None, on_battery=None, clock=time.monotonic):
        """arm_limits: {servo: (min, max)} in degrees; servos that are not in it are never commanded.
        arm_speed: maximum arm speed, deg/s. on_state({servo: deg}), on_battery(dict): new readings."""
        super().__init__(daemon=True)
        self.api, self.log, self.clock = api, log, clock
        self.arm_limits, self.arm_speed = dict(arm_limits), arm_speed
        self.period, self.cmd_timeout = 1.0 / rate_hz, cmd_timeout
        self.gait_period, self.gait_steps, self.gait_refresh = gait_period, gait_steps, gait_refresh
        self.motion_speed = motion_speed
        self.state_period, self.battery_period = state_period, battery_period
        self.on_state, self.on_battery = on_state, on_battery

        self._lock = threading.Lock()
        self._wake, self._halt = threading.Event(), threading.Event()
        self._target, self._target_t = (0, 0), -float("inf")  # (speed_v, speed_h) wanted
        self._motions = []  # pending (name, direction)
        self._arms = {}  # pending {servo: deg}
        self.stopped = False  # emergency stop latched
        self._stop_pending = False
        self.walking, self._gait_t = (0, 0), 0.0  # what the robot was last told, and when
        self._arm_angles = {}  # last known {servo: deg}
        self._arms_moved = False  # by command_arms, since the last rest pose
        self._next_state = self._next_battery = 0.0

    # ---------- called from other threads: they return immediately ----------

    def set_velocity(self, speed_v, speed_h):
        with self._lock:
            self._target, self._target_t = (int(speed_v), int(speed_h)), self.clock()

    def play_motion(self, name, direction=""):
        with self._lock:
            if not self.stopped:
                self._motions.append((name, direction))
        self._wake.set()

    def command_arms(self, angles):
        """{servo: deg}. Clipped to the limits; servos other than the arms' are ignored."""
        with self._lock:
            if self.stopped:
                return
            for name, angle in angles.items():
                if name in self.arm_limits and angle == angle:  # not NaN
                    low, high = self.arm_limits[name]
                    self._arms[name] = max(low, min(high, angle))

    def emergency_stop(self):
        with self._lock:
            self.stopped = self._stop_pending = True
            self._motions, self._arms = [], {}
        self._wake.set()

    def clear_stop(self):
        with self._lock:
            was, self.stopped = self.stopped, False
            self._stop_pending = False
            # A stick that is still held must not make the robot walk the moment it is cleared
            self._target, self._target_t = (0, 0), -float("inf")
        return was

    # ---------- worker thread ----------

    def run(self):
        while not self._halt.is_set():
            t0 = self.clock()
            self._wake.clear()
            try:
                self.step()
            except Exception as e:  # the Wi-Fi may drop: keep going and retry
                self.log.error(f"robot request failed: {e}")
            self._wake.wait(max(0.0, self.period - (self.clock() - t0)))

    def step(self):
        """One cycle: the emergency stop first, then at most one kind of movement."""
        now = self.clock()
        with self._lock:
            stop = self._stop_pending
            target = self._target if now - self._target_t < self.cmd_timeout and not self.stopped else (0, 0)
            motions, self._motions = self._motions, []
        if stop:
            self._do_emergency_stop()
            return
        self._update_gait(target, now)
        for name, direction in motions:
            self._play(name, direction)
        self._send_arms()
        self._poll(now)

    def _call(self, function, /, *args, **kwargs):  # positional-only: YanAPI has arguments called `name`
        res = getattr(self.api, function)(*args, **kwargs)
        if not isinstance(res, dict) or res.get("code") != 0:
            raise RobotError(f"{function}: {res}")
        return res.get("data")

    def _stop_gait(self):
        """Raises if the robot may still be walking, so that the caller tries again."""
        try:
            self._call("exit_motion_gait")
        except RobotError:
            # It may complain only because there was no gait to stop
            data = self._call("get_motion_gait_state")
            if not isinstance(data, dict) or data.get("status") not in GAIT_STOPPED:
                raise
        self.walking = (0, 0)

    def _do_emergency_stop(self):
        self._stop_gait()
        for name, kwargs in (("stop_play_motion", {}), ("start_play_motion", {"name": "reset"})):
            try:
                self._call(name, **kwargs)
            except RobotError as e:  # e.g. no motion to stop. Network errors do propagate: retried
                self.log.warning(str(e))
        with self._lock:
            self._stop_pending = False
        self._arms_moved = False
        self.log.warning("emergency stop done: gait off, motions stopped, rest pose")

    def _update_gait(self, target, now):
        # With a finite number of steps the command has to be repeated before they run out
        refresh = self.gait_steps > 0 and target != (0, 0) and now - self._gait_t >= self.gait_refresh
        if target == self.walking and not refresh:
            return
        if target == (0, 0):
            self._stop_gait()
            self.log.info("gait: stop")
            return
        changed = target != self.walking
        # Before the request: if it times out the robot may be walking anyway and must be stopped
        self.walking, self._gait_t = target, now
        try:
            self._call("control_motion_gait", speed_v=target[0], speed_h=target[1], steps=self.gait_steps,
                       period=self.gait_period, wave=True)
        except Exception:
            self._gait_t = -float("inf")
            self.walking = (None, None)  # unknown: sent again on the next cycle, whatever the target
            raise
        if changed:
            self.log.info(f"gait: speed_v={target[0]} speed_h={target[1]}")

    def _play(self, name, direction):
        if self.walking != (0, 0):
            self.log.warning(f"ignoring '{name}': stop walking first")
            return
        self.log.info(f"motion: {name} {direction}".strip())
        self._call("start_play_motion", name=name, direction=direction, speed=self.motion_speed)
        if name == "reset":
            self._arms_moved = False

    def _send_arms(self):
        with self._lock:
            arms, self._arms = self._arms, {}
        if self.walking != (0, 0):
            return  # the gait swings the arms itself
        cmd = {n: int(round(a)) for n, a in arms.items()}
        cmd = {n: a for n, a in cmd.items() if a != self._arm_angles.get(n)}
        if not cmd:
            return
        # Time for the longest move at the maximum speed. Unknown starting point: the worst case
        travel = max(abs(a - self._arm_angles[n]) if n in self._arm_angles else 180.0 for n, a in cmd.items())
        runtime = int(max(RUNTIME_MIN_MS, min(RUNTIME_MAX_MS, 1000.0 * travel / self.arm_speed)))
        self._arms_moved = True  # before the request: if it times out they may have moved anyway
        self._call("set_servos_angles", cmd, runtime)
        self._arm_angles.update(cmd)

    def _poll(self, now):
        """Slow readings, only while standing still so that they do not delay the gait commands."""
        if self.walking != (0, 0):
            return
        if self.state_period > 0 and now >= self._next_state:
            self._next_state = now + self.state_period
            data = self._call("get_servos_angles", list(self.arm_limits))
            if isinstance(data, dict) and data:
                self._arm_angles = {n: float(a) for n, a in data.items() if isinstance(a, (int, float))}
                if self.on_state:
                    self.on_state(dict(self._arm_angles))
        elif self.battery_period > 0 and now >= self._next_battery:
            self._next_battery = now + self.battery_period
            data = self._call("get_robot_battery_info")
            if isinstance(data, dict) and "percent" in data and self.on_battery:
                self.on_battery(data)

    def shutdown(self):
        """Stop the thread, then the gait if the robot was walking, and leave the arms at rest.

        The rest pose is sent from here because Ctrl+C on a launch file closes all the nodes at once:
        the one that moved the arms can no longer ask for it.
        """
        self._halt.set()
        self._wake.set()
        if self.is_alive():
            self.join(timeout=5.0)
        for _ in range(3):
            try:
                if self.walking != (0, 0):
                    self._stop_gait()
                if self._stop_pending:
                    self._do_emergency_stop()
                elif self._arms_moved:
                    self._play("reset", "")
                return
            except Exception as e:
                self.log.error(f"could not stop the robot on exit: {e}")
