"""Upload the songs in music/ to the robot (only the ones it does not have yet), for --music.

  python src/upload_music.py [--ip IP] [--play SONG.mp3]
"""
import argparse
import os
import sys
import time

import config as C
from robot import MUSIC_DIR, local_songs
from yanapi_loader import load_yanapi

UPLOAD_TIMEOUT_S = 60.0  # a song takes several seconds over Wi-Fi


def upload_new_songs(api, music_dir=MUSIC_DIR):
    """Return (uploaded, failed) song names."""
    res = api.get_media_music_list()
    if res.get("code") != 0:
        raise RuntimeError(f"could not read the robot's song list: {res}")
    on_robot = {song["name"] for song in res["data"]["music"]}
    uploaded, failed = [], []
    for song in local_songs(music_dir):
        if song in on_robot:
            continue
        res = api.upload_media_music(os.path.join(music_dir, song))
        (uploaded if res.get("code") == 0 else failed).append(song)
    return uploaded, failed


def play_song(api, song, seconds):
    """Play one song for `seconds` seconds (to try the volume)."""
    try:
        api.set_robot_volume_value(C.ROBOT_VOL)
        print(api.start_play_music(song))
        time.sleep(seconds)
    finally:
        api.stop_play_music()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--ip", default=C.ROBOT_IP)
    ap.add_argument("--play", metavar="SONG", help="also play this song for 10 s, to try the volume")
    args = ap.parse_args()
    if not local_songs():
        sys.exit(f"No .mp3 or .wav files in {MUSIC_DIR}")
    api = load_yanapi(args.ip, UPLOAD_TIMEOUT_S)
    uploaded, failed = upload_new_songs(api)
    print(f"Uploaded songs: {', '.join(uploaded)}" if uploaded else "No new songs uploaded")
    if args.play:
        play_song(api, args.play, 10)
    if failed:
        sys.exit(f"Failed to upload: {', '.join(failed)}")


if __name__ == "__main__":
    main()
