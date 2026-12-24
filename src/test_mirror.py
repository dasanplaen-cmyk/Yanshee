"""Tests of the main loop with fake camera, models and window: python -m pytest test_mirror.py"""
import time
from types import SimpleNamespace as NS

import numpy as np
import pytest

import config as C
import mirror
from robot import DryRunRobot


class FakeModel:
    def detect_for_video(self, image, t_ms):
        return NS(pose_landmarks=[], pose_world_landmarks=[])

    def recognize_for_video(self, image, t_ms):
        return NS(handedness=[], gestures=[], hand_landmarks=[])

    def close(self):
        pass


class RecordingRobot(DryRunRobot):
    def __init__(self):
        super().__init__(C.ARM_SERVOS)
        self.calls = []

    def set_angles(self, angles, runtime_ms):
        self.calls.append("home" if set(angles.values()) == {90} else "move")
        return super().set_angles(angles, runtime_ms)

    def rest(self):
        self.calls.append("rest")
        raise ConnectionError("Wi-Fi down")  # must not prevent the rest of the shutdown


@pytest.fixture
def fake_io(monkeypatch):
    """No camera, no models, no window. `keys`: list of (seconds since start, key)."""
    keys, t0 = [], time.monotonic()

    class FrozenCamera(mirror.LatestFrame):
        """Delivers a single frame and then freezes, like a dropped Wi-Fi stream."""

        def run(self):
            self.frame, self.stamp = np.zeros((48, 64, 3), np.uint8), time.monotonic()

    def read_key(console):
        time.sleep(0.005)
        return keys.pop(0)[1] if keys and time.monotonic() - t0 >= keys[0][0] else ""

    monkeypatch.setattr(mirror, "LatestFrame", FrozenCamera)
    monkeypatch.setattr(mirror, "load_models", lambda: (FakeModel(), FakeModel()))
    monkeypatch.setattr(mirror, "read_key", read_key)
    for name in ("namedWindow", "imshow", "destroyAllWindows"):
        monkeypatch.setattr(mirror.cv2, name, lambda *a: None)
    monkeypatch.setattr(C, "LOST_TIMEOUT_S", 0.5)
    return keys


def test_frozen_video_disarms_and_exit_survives_a_network_failure(fake_io, capsys, tmp_path):
    fake_io += [(0.0, "x"), (1.5, "q")]  # x on the only frame: SYNC
    robot = RecordingRobot()
    log = tmp_path / "session.csv"
    mirror.run(mirror.parse_args(["--dry-run", "--source", "0", "--log", str(log)]), robot)
    out = capsys.readouterr().out
    assert "video lost" in out
    assert robot.calls[-1] == "rest" and "rest pose failed" in out
    assert log.read_text().count("\n") == 2  # closed properly: header + the frame


@pytest.mark.parametrize("text", ["1920", "axb", "1x2x3"])
def test_bad_resolution_is_rejected(text):
    with pytest.raises(SystemExit):
        mirror.parse_args(["--res", text])
