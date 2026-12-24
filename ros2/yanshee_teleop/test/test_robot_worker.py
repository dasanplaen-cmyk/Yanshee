"""Tests of the driver's logic with a fake robot (no ROS, no network)."""
import logging

import pytest

from yanshee_teleop.robot_worker import ARM_SERVOS, RobotWorker

OK = {"code": 0, "data": {}}
LIMITS = {n: (20, 170) for n in ARM_SERVOS}


class FakeApi:
    def __init__(self):
        self.calls, self.fail = [], {}  # fail: {function: [exception or response, ...]}

    def __getattr__(self, name):
        def call(*args, **kwargs):
            self.calls.append((name, args, kwargs))
            res = self.fail[name].pop(0) if self.fail.get(name) else OK
            if isinstance(res, Exception):
                raise res
            return res
        return call

    def names(self):
        return [c[0] for c in self.calls]


class Clock:
    t = 100.0

    def __call__(self):
        return self.t


@pytest.fixture
def rig():
    api, clock = FakeApi(), Clock()

    def make(**kwargs):
        kwargs = {"state_period": 0, "battery_period": 0, **kwargs}
        return RobotWorker(api, logging.getLogger(), arm_limits=LIMITS, clock=clock, **kwargs)
    return api, clock, make


def test_gait_is_sent_once_and_stops_on_timeout(rig):
    api, clock, make = rig
    w = make(cmd_timeout=0.5)
    w.set_velocity(3, 0)
    w.step()
    w.step()
    assert api.names() == ["control_motion_gait"]
    clock.t += 0.6  # controller lost
    w.step()
    assert api.names()[-1] == "exit_motion_gait" and w.walking == (0, 0)


def test_failed_gait_stop_is_retried(rig):
    # The first version ignored the response and believed that the robot had stopped
    api, clock, make = rig
    w = make()
    w.set_velocity(3, 0)
    w.step()
    api.fail = {"exit_motion_gait": [{"code": 500}, ConnectionError()],
                "get_motion_gait_state": [{"code": 0, "data": {"status": 2}}]}
    w.set_velocity(0, 0)
    for _ in range(2):
        with pytest.raises(Exception):
            w.step()
        assert w.walking != (0, 0)
    w.step()
    assert w.walking == (0, 0) and api.names().count("exit_motion_gait") == 3


def test_gait_start_that_times_out_is_followed_by_a_stop(rig):
    api, clock, make = rig
    w = make()
    api.fail = {"control_motion_gait": [TimeoutError()]}  # it may have reached the robot
    w.set_velocity(3, 0)
    with pytest.raises(TimeoutError):
        w.step()
    w.set_velocity(0, 0)
    w.step()
    assert api.names()[-1] == "exit_motion_gait"


def test_emergency_stop_is_latched(rig):
    api, clock, make = rig
    w = make()
    w.set_velocity(5, 0)
    w.step()
    w.emergency_stop()
    w.step()
    assert api.names()[1:] == ["exit_motion_gait", "stop_play_motion", "start_play_motion"]
    n = len(api.calls)
    w.set_velocity(5, 0)  # the operator still holds the stick, and the camera node keeps publishing
    w.command_arms({"LeftElbowFlex": 120})
    w.play_motion("wave", "both")
    w.step()
    assert len(api.calls) == n
    w.clear_stop()
    w.step()
    assert len(api.calls) == n  # clearing it does not start the held command by itself
    w.set_velocity(2, 0)
    w.step()
    assert api.names()[-1] == "control_motion_gait"


def test_emergency_stop_survives_a_network_error(rig):
    api, clock, make = rig
    w = make()
    api.fail = {"exit_motion_gait": [ConnectionError()]}
    w.emergency_stop()
    with pytest.raises(ConnectionError):
        w.step()
    w.step()
    assert api.names()[-1] == "start_play_motion"


def test_motions_are_ignored_while_walking(rig):
    api, clock, make = rig
    w = make()
    w.set_velocity(1, 0)
    w.play_motion("bow")
    w.command_arms({"LeftElbowFlex": 120})
    w.step()
    assert api.names() == ["control_motion_gait"]


def test_arms_are_clipped_filtered_and_speed_limited(rig):
    api, clock, make = rig
    w = make(arm_speed=100.0)
    w._arm_angles = {n: 90 for n in ARM_SERVOS}
    w.command_arms({"LeftElbowFlex": 500, "LeftKneeFlex": 10, "RightElbowFlex": float("nan")})
    w.step()
    (_, (cmd, runtime), _), = api.calls
    assert cmd == {"LeftElbowFlex": 170} and runtime == 800  # 80 deg at 100 deg/s
    w.command_arms({"LeftElbowFlex": 170})
    w.step()
    assert len(api.calls) == 1  # already there


def test_finite_gait_is_refreshed(rig):
    api, clock, make = rig
    w = make(gait_steps=8, gait_refresh=1.0, cmd_timeout=10)
    w.set_velocity(2, 0)
    for _ in range(4):
        w.step()
        clock.t += 0.6
    assert api.names() == ["control_motion_gait"] * 2
    assert all(c[2]["steps"] == 8 for c in api.calls)


def test_shutdown_stops_the_gait(rig):
    api, clock, make = rig
    w = make()
    w.set_velocity(2, 0)
    w.step()
    w.shutdown()
    assert api.names()[-1] == "exit_motion_gait"


def test_shutdown_leaves_the_arms_at_rest(rig):
    api, clock, make = rig
    w = make()
    w.command_arms({"LeftElbowFlex": 120})
    w.step()
    w.shutdown()
    assert api.names() == ["set_servos_angles", "start_play_motion"]
    assert api.calls[-1][2]["name"] == "reset"


def test_shutdown_stops_the_gait_before_the_rest_pose(rig):
    api, clock, make = rig
    w = make()
    w.command_arms({"LeftElbowFlex": 120})
    w.step()
    w.set_velocity(2, 0)
    w.step()
    w.shutdown()
    assert api.names()[-2:] == ["exit_motion_gait", "start_play_motion"]


def test_shutdown_retries_the_rest_pose(rig):
    api, clock, make = rig
    w = make()
    w.command_arms({"LeftElbowFlex": 120})
    w.step()
    api.fail["start_play_motion"] = [ConnectionError("Wi-Fi")]
    w.shutdown()
    assert api.names()[-2:] == ["start_play_motion"] * 2


def test_shutdown_does_not_move_a_robot_already_at_rest(rig):
    api, clock, make = rig
    w = make()
    w.command_arms({"LeftElbowFlex": 120})
    w.step()
    w.play_motion("reset")
    w.step()
    calls = len(api.calls)
    w.shutdown()
    assert len(api.calls) == calls


def test_shutdown_completes_a_pending_emergency_stop(rig):
    api, clock, make = rig
    w = make()
    w.emergency_stop()
    w.shutdown()
    assert api.names() == ["exit_motion_gait", "stop_play_motion", "start_play_motion"]
