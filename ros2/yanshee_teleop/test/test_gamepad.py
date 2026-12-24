"""Tests of the controller helpers (no ROS)."""
import pytest

from yanshee_teleop.gamepad import AXIS_LT, AXIS_LY, AXIS_RX, AXIS_RY, ArmMapper, ButtonEdges, DpadEdge, Trigger

CALIB = {f"{side}{joint}": {"human": human, "sign": sign}
         for side, sign in (("Left", 1), ("Right", -1))
         for joint, human in (("ShoulderRoll", "pitch"), ("ShoulderFlex", "abduction"), ("ElbowFlex", "elbow"))}


def axes(**values):
    out = [0.0] * 8
    for index, value in values.items():
        out[int(index[1:])] = value
    return out


def test_button_edges():
    b = ButtonEdges()
    assert b.update([0, 1]) == {1}
    assert b.update([0, 1]) == set()  # held
    assert b.update([1, 0]) == {0}
    assert b.update([1, 1]) == {1}


def test_dpad_fires_once_per_press():
    d = DpadEdge()
    assert [d.update([0] * 6 + [v, 0]) for v in (0, 1, 1, 0, -1)] == [None, "left", None, None, "right"]
    assert d.update([]) is None  # controller without a D-pad


def test_trigger_is_released_until_touched():
    t = Trigger(AXIS_LT)
    assert t.update(axes()) == 0.0  # joy_node reports 0.0 = "half pressed" before the first touch
    assert t.update(axes(**{f"_{AXIS_LT}": -1.0})) == 1.0
    assert t.update(axes()) == 0.5  # now it really is half pressed
    assert t.update(axes(**{f"_{AXIS_LT}": 1.0})) == 0.0


def test_centred_sticks_are_the_t_pose():
    assert set(ArmMapper(CALIB).update(axes()).values()) == {0.0}


def test_both_sticks_up_raise_both_arms_symmetrically():
    out = ArmMapper(CALIB, shoulder_range=80).update(axes(**{f"_{AXIS_LY}": 1.0, f"_{AXIS_RY}": 1.0}))
    assert out["LeftShoulderFlex"] == pytest.approx(80) and out["RightShoulderFlex"] == pytest.approx(-80)


def test_right_stick_only_moves_the_right_arm():
    out = ArmMapper(CALIB).update(axes(**{f"_{AXIS_RX}": 1.0}))
    assert out["RightShoulderRoll"] != 0
    assert all(v == 0 for n, v in out.items() if n.startswith("Left"))
