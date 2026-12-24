"""Tests of the robot client threads (no robot needed): python -m pytest test_robot.py"""
import time

import pytest

import config as C
from robot import CommandSender, MusicPlayer, YanAPIRobot, local_songs
from yanapi_loader import RequestsWithTimeout

HOME = {"RightElbowFlex": 90}


class FakeRobot:
    def __init__(self, responses=()):
        self.commands, self.responses = [], list(responses)

    def set_angles(self, angles, runtime_ms):
        self.commands.append(dict(angles))
        res = self.responses.pop(0) if self.responses else {"code": 0, "data": {}}
        if isinstance(res, Exception):
            raise res
        return res


def test_home_replaces_pending_commands():
    robot = FakeRobot()
    s = CommandSender(robot, hz=5)
    s.submit({"LeftElbowFlex": 120}, 200)
    s.home(HOME, 1500)
    s.send_pending()
    s.send_pending()
    assert robot.commands == [HOME]


def test_home_is_retried_until_it_arrives():
    robot = FakeRobot([ConnectionError("wifi"), {"code": 500, "msg": "busy"}])
    s = CommandSender(robot, hz=5)
    s.home(HOME, 1500)
    for _ in range(5):
        s.send_pending()
    assert robot.commands == [HOME] * 3  # two failures and the one that was accepted


def test_failed_tracking_command_is_not_retried():
    robot = FakeRobot([ConnectionError("wifi")])
    s = CommandSender(robot, hz=5)
    s.submit({"RightElbowFlex": 100}, 200)
    s.send_pending()
    s.send_pending()
    assert len(robot.commands) == 1  # it is stale by then


def test_stop_waits_for_the_thread():
    # The stop event used to be called `_stop`, which hides a Thread method: join() raised TypeError
    s = CommandSender(FakeRobot(), hz=50)
    s.start()
    s.stop()
    assert not s.is_alive()


def test_stop_before_start():
    CommandSender(FakeRobot(), hz=5).stop()


@pytest.mark.parametrize("response", [{"code": 0, "data": "{}"}, {"code": 1, "msg": "error"}])
def test_failed_angle_read_returns_empty(response):
    robot = YanAPIRobot.__new__(YanAPIRobot)
    robot.api = type("Api", (), {"get_servos_angles": staticmethod(lambda names: response)})
    assert robot.get_angles(C.ARM_SERVOS) == {}


def test_requests_get_a_default_timeout():
    seen = []

    class FakeRequests:
        exceptions = "untouched"

        @staticmethod
        def get(url, **kwargs):
            seen.append(kwargs["timeout"])

    proxy = RequestsWithTimeout(FakeRequests, 3.0)
    proxy.get("http://robot")
    proxy.get("http://robot", timeout=10)
    assert seen == [3.0, 10] and proxy.exceptions == "untouched"


class FakeMusicApi:
    def __init__(self):
        self.played, self.stopped = [], False

    def get_media_music_state(self):
        return {"code": 0, "data": {"status": "run" if self.played else "idle"}}

    def start_play_music(self, name):
        self.played.append(name)

    def stop_play_music(self):
        self.stopped = True


def test_music_starts_skips_and_stops():
    api = FakeMusicApi()
    player = MusicPlayer(api, ["a.mp3", "b.mp3"], check_s=0.02)
    player.start()
    time.sleep(0.15)
    assert len(api.played) == 1  # it is still playing: not restarted on every check
    player.next_song()
    time.sleep(0.1)
    player.stop()
    assert sorted(api.played) == ["a.mp3", "b.mp3"] and api.stopped


def test_local_songs_without_folder(tmp_path):
    assert local_songs(str(tmp_path / "missing")) == []
    (tmp_path / "x.mp3").touch()
    (tmp_path / "notes.txt").touch()
    assert local_songs(str(tmp_path)) == ["x.mp3"]
