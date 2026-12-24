"""Xbox controller layout and helpers (Linux xpad driver, as published by joy_node). No ROS here."""

BTN_A, BTN_B, BTN_X, BTN_Y, BTN_LB, BTN_RB, BTN_BACK, BTN_START = range(8)
# Sticks: +1 = left / up. Triggers: +1 released, -1 fully pressed. D-pad: +1 = left / up
AXIS_LX, AXIS_LY, AXIS_LT, AXIS_RX, AXIS_RY, AXIS_RT, AXIS_DPAD_X, AXIS_DPAD_Y = range(8)


def axis(axes, index):
    return axes[index] if len(axes) > index else 0.0


class ButtonEdges:
    """Buttons that have just been pressed (joy_node repeats the message while they are held)."""

    def __init__(self):
        self.previous = []

    def update(self, buttons):
        before = self.previous + [0] * (len(buttons) - len(self.previous))
        self.previous = list(buttons)
        return {i for i, (now, old) in enumerate(zip(buttons, before)) if now and not old}


class DpadEdge:
    """'left' / 'right' once per press of the D-pad, otherwise None."""

    def __init__(self):
        self.previous = 0.0

    def update(self, axes):
        value, old = axis(axes, AXIS_DPAD_X), self.previous
        self.previous = value
        if abs(value) <= 0.5 or abs(old) > 0.5:
            return None
        return "left" if value > 0 else "right"


class Trigger:
    """Analog trigger as 0 (released) .. 1 (fully pressed).

    joy_node reports 0.0, i.e. half pressed, until the trigger is touched for the first time.
    """

    def __init__(self, index):
        self.index, self.touched = index, False

    def update(self, axes):
        raw = axis(axes, self.index)
        self.touched = self.touched or raw != 0.0
        return (1.0 - raw) / 2.0 if self.touched else 0.0


class ArmMapper:
    """Sticks and triggers -> offset of each arm servo from the T-pose, in degrees.

    Absolute mapping: with the sticks centred the arms are in the T-pose. Each stick moves the arm on
    its side: up/down raises/lowers it, and towards the centre of the body brings it forwards (only
    visible with the arm out of the T-pose, where that servo just rotates the arm). Each trigger bends
    its elbow upwards.
    """

    def __init__(self, calib, shoulder_range=80.0, elbow_range=90.0):
        self.calib, self.shoulder_range, self.elbow_range = calib, shoulder_range, elbow_range
        self.triggers = {"Left": Trigger(AXIS_LT), "Right": Trigger(AXIS_RT)}

    def update(self, axes):
        out = {}
        for side, x, y, inwards in (("Left", AXIS_LX, AXIS_LY, -1), ("Right", AXIS_RX, AXIS_RY, +1)):
            human = {"abduction": axis(axes, y) * self.shoulder_range,
                     "pitch": inwards * axis(axes, x) * self.shoulder_range,
                     "elbow": self.triggers[side].update(axes) * self.elbow_range}
            for joint in ("ShoulderRoll", "ShoulderFlex", "ElbowFlex"):
                c = self.calib[side + joint]
                out[side + joint] = c["sign"] * human[c["human"]]
        return out
