# coding=UTF-8

''' Wrapper of the Yanshee RESTful API.
For the message format see "http://[robotIP]:9090/v1/ui".
This is an open source API. Have fun.
'''

from io import StringIO
import sys
import requests
import json
import time
import asyncio
from typing import List
from typing import Dict
import logging
import nest_asyncio
from lib_ukit import lib_send
from socket import *
import fcntl
import struct
import subprocess
import re
import os
import cv2
from multiprocessing import Process
from enum import Enum, unique


basic_url = "http://127.0.0.1:9090/v1/"
ip = "127.0.0.1"
headers = {'Content-Type': 'application/json'}
nest_asyncio.apply()

def get_ip_address(ifname):
    s = socket(AF_INET, SOCK_DGRAM)
    return inet_ntoa(fcntl.ioctl(s.fileno(), 0x8915, struct.pack('256s', ifname[:15]))[20:24])

def yan_api_init(robot_ip: str):
    """Initialise the SDK

    Args:
        robot_ip(str): robot IP address

    """
    global basic_url
    global ip
    basic_url = "http://"+robot_ip+":9090/v1/"
    ip = robot_ip
    logging.basicConfig(level=logging.ERROR,format="%(asctime)s %(funcName)s %(levelname)s %(message)s",datefmt = '%Y-%m-%d  %H:%M:%S %a')


def get_robot_battery_info():
    """Get the robot's battery information

    Returns:
           Dict:
           e.g::

                {
                    code:integer (int32) return code, 0 = OK
                    data:
                    {
                        voltage: integer   battery voltage (mV)
                        charging: integer  charging state: 1 = charging, 0 = not charging
                        percent: integer   battery percentage
                    }
                    msg:string   message
                }
    """
    devices_url = basic_url+"devices/battery"
    response = requests.get(url=devices_url, headers=headers)
    res = json.loads(str(response.content.decode("utf-8")))
    return res

def get_robot_battery_value():
    """Get the robot's battery percentage

    Returns:
        int: battery percentage (0-100)

    """
    devices_url = basic_url+"devices/battery"
    response = requests.get(url=devices_url, headers=headers)
    res = json.loads(str(response.content.decode("utf-8")))
    if __resIsSuccess(res):
        batteryInfo = RobotBatteryInfo(res["data"])
        return batteryInfo.batteryPercentage
    else:
        logging.error("error code = %d msg = %s",res.get("code",-1),res.get("msg",""))
        return -1


def get_robot_fall_management_state():
    """Get the state of the fall management

    Returns:
           Dict:
           e.g::

           {
                code: integer (int32) return code, 0 = OK
                data:
                    {
                        enable: boolean (True = on, False = off)
                    }
                msg: string message
            }

    """
    devices_url = basic_url+"devices/fall_management"
    response = requests.get(url=devices_url, headers=headers)
    res = json.loads(str(response.content.decode("utf-8")))
    return res


def set_robot_fall_management_state(enable: bool):
    """Turn the fall management on or off

    Args:
        enable(bool): True = on, False = off

    Returns:
           Dict:
           e.g::

                {
                    code: integer (int32)  return code, 0 = OK
                    msg: string  message
                }

    """
    devices_url = basic_url+"devices/fall_management"
    param = {"enable": enable}
    json_data = json.dumps(param)
    response = requests.put(url=devices_url, data=json_data, headers=headers)
    res = json.loads(str(response.content.decode("utf-8")))
    return res


def get_robot_language():
    """Get the robot's language

    Returns:
           json: 
           e.g::

           {
                code: integer (int32) return code, 0 = OK
                data:
                                        {
                        language:string one of: zh, en Default: zh
                    }
                    msg:string message
            }

    """
    languages_url = basic_url+"devices/languages"
    response = requests.get(url=languages_url, headers=headers)
    res = json.loads(str(response.content.decode("utf-8")))
    return res


def set_robot_language(language: str):
    """Set the robot's language

    Args:
        language(str): 'zh' Chinese, 'en' English

    Returns:
           json: 
           e.g::

                {
                    code: integer (int32) return code, 0 = OK
                    msg: string message
                 }

    """
    languages_url = basic_url+"devices/languages"
    param = {"language": language}
    json_data = json.dumps(param)
    response = requests.put(url=languages_url, data=json_data, headers=headers)
    res = json.loads(str(response.content.decode("utf-8")))
    return res

def __get_robot_led_info():
    """Get the robot's LED information
    Returns:
        RobotLedInfo: robot LED information
    """
    led_url = basic_url+"devices/led"
    response = requests.get(url=led_url, headers=headers)
    res = json.loads(str(response.content.decode("utf-8")))
    if __resIsSuccess(res):
        ledInfo = RobotLedInfo(res["data"])
        return ledInfo
    else:
        logging.error("error code = %d msg = %s",res.get("code",-1),res.get("msg",""))
        return RobotLedInfo()

def get_button_led_color_value():
    """Return the colour of the chest button LED

    Returns:
        str:colour of the chest button LED  (white,red,green,blue,yellow,purple,cyan)
    """

    return __get_robot_led_info().buttonLedColor


def get_button_led_mode_value():
    """Return the mode of the chest button LED

    Returns:
        str: mode of the chest button LED (on, off, blink, breath)
    """

    return __get_robot_led_info().buttonLedMode


def get_eye_led_color_value():
    """Return the colour of the eye LEDs

    Returns:
        str: colour of the eye LEDs (red,green,blue)

    """

    return __get_robot_led_info().eyeLedColor

def get_eye_led_mode_value():
    """Return the mode of the eye LEDs

    Returns:
        str: mode of the eye LEDs (on, off, blink)

    """

    return __get_robot_led_info().eyeLedMode

def get_robot_led():
    """Get the robot's LEDs

    Returns:
           Dict:
           e.g::
  
                {
                    code: integer return code, 0 = OK
                    data:[
                            {
                                type:string  (LED type. Default: button Enum: button, camera)
                                color:string  (if type is button, one of: white/red/green/blue/yellow/purple/cyan, if type is camera, one of: red/green/blue Default: white)
                                mode: string  (if type is button, one of: red/green/blue Default: white,if type is camera, one of: on/off/blink Default: on)
                            }
                        ]
                    msg: string message
                }

    """
    led_url = basic_url+"devices/led"
    response = requests.get(url=led_url, headers=headers)
    res = json.loads(str(response.content.decode("utf-8")))
    return res


def set_robot_led(type: str, color: str, mode: str):
    """Set the robot's LEDs

    Args:
        type(str):LED type. Default: button Enum: button, camera
        color(str):if type is button, one of: white/red/green/blue/yellow/purple/cyan, if type is camera, one of: red/green/blue Default: white
        mode(str):if type is button, one of: on/off/blink/breath ,if type is camera, one of: on/off/blink Default: on

    Returns:
           Dict:
           e.g::

                {
                    code: integer (int32)  return code, 0 = OK
                    msg: string message
                }

    """
    led_url = basic_url+"devices/led"
    param = {"type": type, "color": color, "mode": mode}
    json_data = json.dumps(param)
    response = requests.put(url=led_url, data=json_data, headers=headers)
    res = json.loads(str(response.content.decode("utf-8")))
    return res


def sync_set_led(type: str, color: str, mode: str):
    """Set the robot's LEDs and return when done

    Args:
        type(str):LED type. Default: button Enum: button, camera
        color(str):if type is button, one of: white/red/green/blue/yellow/purple/cyan, if type is camera, one of: red/green/blue Default: white
        mode(str):if type is button, one of: on/off/blink/breath ,if type is camera, one of: on/off/blink Default: on

    Returns:
           bool:True = success, False = failure
    """
    res = set_robot_led(type = type, color = color, mode = mode)
    if res['code'] != 0:
        logging.error("set led failed error code = %d msg = %s",res.get("code",-1),res.get("msg",""))
        return False
    coroutine = __wait_result_color(type = type, color = color, mode = mode, getFuc = get_robot_led)
    loop = asyncio.get_event_loop()
    tasks = loop.create_task(coroutine)
    loop.run_until_complete(tasks)
    return True


def get_robot_version_info_value(type:str):
    """Get the robot's version information
    Args:
        type(str): module, one of: core/servo/sn

    Returns:
        str: (version, servo version, serial number)

    """
    version_url = basic_url+"devices/versions"
    params = {'type': type}
    response = requests.get(url=version_url, headers=headers ,params=params)
    res = json.loads(str(response.content.decode("utf-8")))
    if __resIsSuccess(res):
        versionInfo = RobotVersionInfo(res["data"])
        ret = getattr(versionInfo,type)
        return ret
    else:
        logging.error("error code = %d msg = %s",res.get("code",-1),res.get("msg",""))
        return ""

def get_robot_version_info(type: str):
    """Get the robot's version information

    Args:
        type(str): module, one of: core/servo/sn

    Returns:
           Dict:
           e.g::
 
                {
                    code: integer (int32) return code, 0 = OK
                    data:
                        {
                            core:string  version of the robot's main software (including the hardware version)
                            servo:string servo version
                            sn:string   robot serial number
                        }
                    msg:string message
                }

    """
    version_url = basic_url+"devices/versions"
    params = {'type': type}
    response = requests.get(url=version_url, headers=headers, params=params)
    res = json.loads(str(response.content.decode("utf-8")))
    return res

def get_robot_mode():
    """Get the robot's running mode

    Note:
        energy_saving_mode: power saving mode

        calibration_mode: calibration mode

    Returns:
           json: 
           e.g::

            {
                "code": 0,
                "data": {
                            "energy_saving_mode": true(false)
                            "calibration_mode": true(false)
                        },
                "msg": "Success"
            }

    """
    request_url = basic_url+"devices/mode"
    response = requests.get(url=request_url, headers=headers)
    res = json.loads(str(response.content.decode("utf-8")))
    return res


def get_robot_volume_value():
    """Get the robot's volume
    Returns:
        int: robot volume, -1 = could not be read
    """
    volume_url = basic_url+"devices/volume"
    response = requests.get(url=volume_url, headers=headers)
    res = json.loads(str(response.content.decode("utf-8")))
    if not __resIsSuccess(res):
        logging.error("error code = %d msg = %s",res.get("code",-1),res.get("msg",""))
        return -1
    return res["data"]["volume"] if isinstance(res["data"]["volume"], int) else -1

def get_robot_volume():
    """Get the robot's volume

    Returns:
           Dict:
           e.g::
 
                {
                    code:integer (int32) return code, 0 = OK
                    data:
                        {
                            volume:integer maximum:100
                        }
                    msg:string message
                }

    """
    volume_url = basic_url+"devices/volume"
    response = requests.get(url=volume_url, headers=headers)
    res = json.loads(str(response.content.decode("utf-8")))
    return res

def set_robot_volume_value(volume: int):
    """Set the robot's volume

    Args:
        volume(int):volume (0-100) 

    Returns:
        bool (True = success, False = failure)

    """
    volume_url = basic_url+"devices/volume"
    param = {"volume": volume}
    json_data = json.dumps(param)
    response = requests.put(url=volume_url, data=json_data, headers=headers)
    res = json.loads(str(response.content.decode("utf-8")))
    if not __resIsSuccess(res):
        logging.error("error code = %d msg = %s",res.get("code",-1),res.get("msg",""))
    return (__resIsSuccess(res))

def set_robot_volume(volume: int):
    """Set the robot's volume

    Args:
        volume(int):volume (0-100) 

    Returns:
           Dict:
           e.g::
 
                {
                    code:integer (int32) return code, 0 = OK
                    msg:string message
                }

    """
    volume_url = basic_url+"devices/volume"
    param = {"volume": volume}
    json_data = json.dumps(param)
    response = requests.put(url=volume_url, data=json_data, headers=headers)
    res = json.loads(str(response.content.decode("utf-8")))
    return res

def get_joystick_buttons_list():
    """Get the state of the gamepad buttons

    Returns:
           Dict:
           e.g::
 
                {
                    code:integer (int32) return code, 0 = OK
                    data:
                        {
                            L1:integer button L1 state: 1 = pressed, 0 = released
                            L2:integer button L2 state: 1 = pressed, 0 = released
                            R1:integer button R1 state: 1 = pressed, 0 = released
                            R2:integer button R2 state: 1 = pressed, 0 = released
                            A:integer button A state: 1 = pressed, 0 = released
                            B:integer button B state: 1 = pressed, 0 = released
                            X:integer button X state: 1 = pressed, 0 = released
                            Y:integer button Y state: 1 = pressed, 0 = released
                            DPAD_UP:integer button DPAD_UP state: 1 = pressed, 0 = released
                            DPAD_DOWN:integer button DPAD_DOWN state: 1 = pressed, 0 = released
                            DPAD_LEFT:integer button DPAD_LEFT state: 1 = pressed, 0 = released
                            DPAD_RIGHT:integer button DPAD_RIGHT state: 1 = pressed, 0 = released
                            DPAD_UP_LEFT:integer button DPAD_UP_LEFT state: 1 = pressed, 0 = released
                            DPAD_UP_RIGHT:integer button DPAD_UP_RIGHT state: 1 = pressed, 0 = released
                            DPAD_DOWN_LEFT:integer button DPAD_DOWN_LEFT state: 1 = pressed, 0 = released
                            DPAD_DOWN_RIGHT:integer button DPAD_DOWN_RIGHT state: 1 = pressed, 0 = released
                            L_STICK:integer button L_STICK state: 1 = pressed, 0 = released
                            R_STICK:integer button R_STICK state: 1 = pressed, 0 = released
                            L_STICK_UP:integer button L_STICK_UP state: 1 = pressed, 0 = released
                            L_STICK_DOWN:integer button L_STICK_DOWN state: 1 = pressed, 0 = released
                            L_STICK_LEFT:integer button L_STICK_LEFT state: 1 = pressed, 0 = released
                            L_STICK_RIGHT:integer button L_STICK_RIGHT state: 1 = pressed, 0 = released
                            R_STICK_UP:integer button R_STICK_UP state: 1 = pressed, 0 = released
                            R_STICK_DOWN:integer button R_STICK_DOWN state: 1 = pressed, 0 = released
                            R_STICK_LEFT:integer button R_STICK_LEFT state: 1 = pressed, 0 = released
                            R_STICK_RIGHT:integer button R_STICK_RIGHT state: 1 = pressed, 0 = released
                            BT:integer button BT state: 1 = pressed, 0 = released
                            START:integer button START state: 1 = pressed, 0 = released
                            POWER:integer button POWER state: 1 = pressed, 0 = released
                        }
                    msg:string message
                }

    """
    volume_url = basic_url+"devices/joystick"
    response = requests.get(url=volume_url, headers=headers)
    res = json.loads(str(response.content.decode("utf-8")))
    return res

def get_joystick_buttons_list_value():
    """Get the state of the gamepad buttons

    Returns:
           Dict:
           e.g::
            {
                L1:integer button L1 state: 1 = pressed, 0 = released
                L2:integer button L2 state: 1 = pressed, 0 = released
                R1:integer button R1 state: 1 = pressed, 0 = released
                R2:integer button R2 state: 1 = pressed, 0 = released
                A:integer button A state: 1 = pressed, 0 = released
                B:integer button B state: 1 = pressed, 0 = released
                X:integer button X state: 1 = pressed, 0 = released
                Y:integer button Y state: 1 = pressed, 0 = released
                DPAD_UP:integer button DPAD_UP state: 1 = pressed, 0 = released
                DPAD_DOWN:integer button DPAD_DOWN state: 1 = pressed, 0 = released
                DPAD_LEFT:integer button DPAD_LEFT state: 1 = pressed, 0 = released
                DPAD_RIGHT:integer button DPAD_RIGHT state: 1 = pressed, 0 = released
                DPAD_UP_LEFT:integer button DPAD_UP_LEFT state: 1 = pressed, 0 = released
                DPAD_UP_RIGHT:integer button DPAD_UP_RIGHT state: 1 = pressed, 0 = released
                DPAD_DOWN_LEFT:integer button DPAD_DOWN_LEFT state: 1 = pressed, 0 = released
                DPAD_DOWN_RIGHT:integer button DPAD_DOWN_RIGHT state: 1 = pressed, 0 = released
                L_STICK:integer button L_STICK state: 1 = pressed, 0 = released
                R_STICK:integer button R_STICK state: 1 = pressed, 0 = released
                L_STICK_UP:integer button L_STICK_UP state: 1 = pressed, 0 = released
                L_STICK_DOWN:integer button L_STICK_DOWN state: 1 = pressed, 0 = released
                L_STICK_LEFT:integer button L_STICK_LEFT state: 1 = pressed, 0 = released
                L_STICK_RIGHT:integer button L_STICK_RIGHT state: 1 = pressed, 0 = released
                R_STICK_UP:integer button R_STICK_UP state: 1 = pressed, 0 = released
                R_STICK_DOWN:integer button R_STICK_DOWN state: 1 = pressed, 0 = released
                R_STICK_LEFT:integer button R_STICK_LEFT state: 1 = pressed, 0 = released
                R_STICK_RIGHT:integer button R_STICK_RIGHT state: 1 = pressed, 0 = released
                BT:integer button BT state: 1 = pressed, 0 = released
                START:integer button START state: 1 = pressed, 0 = released
                POWER:integer button POWER state: 1 = pressed, 0 = released
            }

    """
    volume_url = basic_url+"devices/joystick"
    response = requests.get(url=volume_url, headers=headers)
    res = json.loads(str(response.content.decode("utf-8")))
    return res["data"]


######media########

def delete_media_music(name: str):
    """Delete a music file

    Only files uploaded by the user can be deleted: /home/pi/Document/music

    Args:
        name(str):name of the song to delete

    Returns:
           Dict:
           e.g::
 
                {
                    code:integer (int32) return code, 0 = OK
                    msg:string message
                }

    """
    music_url = basic_url+"media/music"
    param = {"name": name}
    json_data = json.dumps(param)
    response = requests.delete(url=music_url, data=json_data, headers=headers)
    res = json.loads(str(response.content.decode("utf-8")))
    return res


def get_media_music_state():
    """Get the music playback state

    Returns:
           Dict:
           e.g::
 
                {
                "code": integer (int32) return code, 0 = OK
                "data": {
                            "name": string  song name "SorrySorry.mp3",
                            "status": string playback state "run"
                        },
                "msg": string message "success"
                }

    """
    music_url = basic_url+"media/music"
    response = requests.get(url=music_url, headers=headers)
    res = json.loads(str(response.content.decode("utf-8")))
    return res


def upload_media_music(filePath: str):
    """Upload a music file

    Uploads to /home/pi/Documents/music
    Only wav and mp3 files are supported

    Args:
        filePath(str):file path

    Returns:
           Dict:
           e.g::
 
                {
                    "code": integer (int32) return code, 0 = OK
                    "msg": string message "success"
                }

    """
    music_url = basic_url+"media/music"
    headers = {'Authorization': 'multipart/form-data'}
    files = {'file': open(filePath, 'rb')}
    response = requests.post(url=music_url, files=files, headers=headers)
    res = json.loads(str(response.content.decode("utf-8")))
    return res

def start_play_music(name: str = ""):
    """Play music

    Note:
        Supported formats: wav and mp3

    Args:
        name(str): song name (optional). Default: SorrySorry.mp3

    Returns:
           Dict:
           e.g::
 
                {
                    "code": integer (int32) return code, 0 = OK
                    "msg": string message "success"
                }

    """
    return __control_media_music(operation='start',name=name)

def stop_play_music():
    """Stop the music

    Returns:
           Dict:
           e.g::
 
                {
                    "code": integer (int32) return code, 0 = OK
                    "msg": string message "success"
                }

    """
    return __control_media_music(operation='stop')


def __control_media_music(operation: str, name: str = ""):
    """Play / stop music

    Note:
        Supported formats: wav and mp3

    Args:
        operation(str): playback control. Default: start  start, stop
        name(str): song name (optional). Default: SorrySorry.mp3

    Returns:
           Dict:
           e.g::
 
                {
                    "code": integer (int32) return code, 0 = OK
                    "msg": string message "success"
                }

    """
    music_url = basic_url+"media/music"
    param = {"operation": operation}
    if (len(name) > 0):
        param["name"] = name
    json_data = json.dumps(param)
    response = requests.put(url=music_url, data=json_data, headers=headers)
    res = json.loads(str(response.content.decode("utf-8")))
    return res


def get_media_music_list():
    """Get the list of songs

    Includes the built-in songs and the ones uploaded by the user

    Returns:
           Dict:
           e.g::
 
                {
                    "code": integer (int32) return code, 0 = OK
                    "data": {
                                "name": string  song name "SorrySorry.mp3",
                                "status": string playback state "run"
                            },
                    "msg": string message "success"
                }
    """
    music_url = basic_url+"media/music/list"
    response = requests.get(url=music_url, headers=headers)
    res = json.loads(str(response.content.decode("utf-8")))
    return res


def sync_play_music(name: str = ""):
    """Play music and return when it finishes

    Returns:
           BOOL: False = failure, True = success

    """
    res = start_play_music(name)
    if res['code'] != 0:
        logging.error("play music failed error code = %d msg = %s",res.get("code",-1),res.get("msg",""))
        return False
    coroutine = __wait_result_music(name = name, start_time = None, getFuc = get_media_music_state)
    loop = asyncio.get_event_loop()
    tasks = loop.create_task(coroutine)
    loop.run_until_complete(tasks)
    # Success Example
    return True


####motions####


def delete_motion(name: str):
    """Delete a motion file

    Deletes a user file from /home/pi/Documents/motions

    Args:
        name(str):name of the motion file to delete, without the .hts extension

    Returns:
           Dict:
           e.g::
 
                {
                    "code": integer (int32) return code, 0 = OK
                    "data": {},
                    "msg": string message "success"
                }

    """
    motions_url = basic_url+"motions"
    param = {"name": name}
    json_data = json.dumps(param)
    response = requests.delete(
        url=motions_url, data=json_data, headers=headers)
    res = json.loads(str(response.content.decode("utf-8")))
    return res


def get_current_motion_play_state():
    """Get the state of the motion being played

    Returns:
           Dict:
           e.g::
 
                {
                    "code": 0,
                    "data": {
                                "name": "",
                                "status": "idle"
                                "timestamp": 1551838515
                            },
                    "msg": "success"
                }

    """
    motions_url = basic_url+"motions"
    response = requests.get(url=motions_url, headers=headers)
    res = json.loads(str(response.content.decode("utf-8")))
    return res

def get_current_layer_motion_play_state():
    """Get the state of the motion being played

    Returns:
           Dict:
           e.g::
 
                {
                    "code": 0,
                    "data": [{
                                "name": "",
                                "status": "idle"
                                "timestamp": 1551838515
                            }],
                    "msg": "success"
                }

    """
    motions_url = basic_url+"motions/all"
    response = requests.get(url=motions_url, headers=headers)
    res = json.loads(str(response.content.decode("utf-8")))
    return res

def __control_motion_play_state(operation: str = "start", name: str = "reset", direction: str = "", speed: str = "normal", repeat: int = 1, timestamp: int = 0, version: str = "v1"):
    """Control a robot motion

    Args:
        operation(str):motion control. Default: start    Enum: start, pause, resume, stop
        name(str): motion name
        direction(str):
        repeat(int): 
        speed(str): 
        timestamp(int):(int64) timestamp, Unix time

    Returns:
           Dict:
           e.g::
 
                {
                    code:integer (int32) return code, 0 = OK
                    data:
                        {
                            total_time:integer (int32) time needed to finish (ms)
                        }
                    msg:string message
                }

    """
    motion_url = basic_url+"motions"
    param = {"operation": operation, "motion":
             {"name": name, "repeat": repeat, "speed": speed}, "timestamp": timestamp,"version": version}
    if(len(direction) != 0):
        param["motion"]["direction"] = direction
    json_data = json.dumps(param)
    response = requests.put(url=motion_url, data=json_data, headers=headers)
    res = json.loads(str(response.content.decode("utf-8")))
    return res

def start_play_motion(name: str = "reset", direction: str = "", speed: str = "normal", repeat: int = 1, timestamp: int = 0,version: str="v1"):
    """Play a motion

    Args:
        name(str): motion name. Besides the default and the motions uploaded by the user: raise | crouch | stretch | come on | wave | bend | walk | turn around | head | bow
        direction(str):If name is "raise | stretch | come on | wave" "direction" is one of: left | right | both,
                       If name is "bend | turn around" "direction" is one of: left|right
                       If name is "walk", "direction" "direction" is one of: forward | backward | left | right
                       If name is "head", "direction" "direction" is one of: forward | left | right
        repeat(int): repetitions  1 - 100
        speed(str): motion speed (very slow, slow, normal, fast, very fast) 
        timestamp(int):(int64) timestamp, Unix time
        version(str):motion type: v1 = original hts motions, v2 = new layered motions

    Returns:
           Dict:
           e.g::
 
                {
                    code:integer (int32) return code, 0 = OK
                    data:
                        {
                            total_time:integer (int32) time needed to finish (ms)
                        }
                    msg:string message
                }

    """
    return __control_motion_play_state(operation = "start", name = name, direction = direction, speed = speed, repeat = repeat, timestamp = timestamp, version = version)

def pause_play_motion(name: str = "",timestamp: int = 0,version: str ="v1"):
    """Pause a motion

    Args:
        name(str): motion to pause; default "" = all of them
        timestamp(int):(int64) timestamp, Unix time
        version(str):motion type: v1 = original hts motions, v2 = new layered motions
    Returns:
           Dict:
           e.g::
 
                {
                    code:integer (int32) return code, 0 = OK
                    data:
                        {
                            total_time:integer (int32) time needed to finish (ms)
                        }
                    msg:string message
                }

    """
    return __control_motion_play_state(name = name,operation = "pause",timestamp = timestamp,version = version)

def resume_play_motion(name: str = "",timestamp: int = 0,version: str ="v1"):
    """Resume a motion

    Args:
        name(str): motion to resume; default "" = all of them
        timestamp(int):(int64) timestamp, Unix time
        version(str):motion type: v1 = original hts motions, v2 = new layered motions
    Returns:
           Dict:
           e.g::
 
                {
                    code:integer (int32) return code, 0 = OK
                    data:
                        {
                            total_time:integer (int32) time needed to finish (ms)
                        }
                    msg:string message
                }

    """
    return __control_motion_play_state(name = name,operation = "resume",timestamp = timestamp,version = version)

def stop_play_motion(name: str = "",timestamp: int = 0,version: str ="v1"):
    """Stop a motion

    Args:
        name(str): motion to stop; default "" = all of them
        timestamp(int):(int64) timestamp, Unix time
        version(str):motion type: v1 = original hts motions, v2 = new layered motions
    Returns:
           Dict:
           e.g::
 
                {
                    code:integer (int32) return code, 0 = OK
                    data:
                        {
                            total_time:integer (int32) time needed to finish (ms)
                        }
                    msg:string message
                }

    """
    return __control_motion_play_state(name = name,operation = "stop",timestamp = timestamp,version = version)


def sync_play_motion(name: str = "reset", direction: str = "", speed: str = "normal", repeat: int = 1,version: str = "v1"):
    """Play a motion and return when it finishes

    Args:
        name(str): motion name. Besides the default and the motions uploaded by the user: raise | crouch | stretch | come on | wave | bend | walk | turn around | head | bow
        direction(str):If name is "raise | stretch | come on | wave" "direction" is one of: left | right | both,
                       If name is "bend | turn around" "direction" is one of: left|right
                       If name is "walk", "direction" "direction" is one of: forward | backward | left | right
                       If name is "head", "direction" "direction" is one of: forward | left | right
        repeat(int): repetitions  1 - 100
        speed(str): motion speed (very slow, slow, normal, fast, very fast)
        version(str):motion type: v1 = original hts motions, v2 = new layered motions

    Returns:
           BOOL:True = success, False = failure

    """
    t = int(time.time() * 1000)
    res = start_play_motion(direction = direction, speed = speed, repeat = repeat,name = name, timestamp = t, version = version)
    if res['code'] != 0:
        logging.error("play motion failed error code = %d msg = %s",res.get("code",-1),res.get("msg","unknow error"))
        return False
    if version == "v1":
        coroutine = __wait_result_motion(name = name, start_time = t, getFuc = get_current_motion_play_state)
    elif version == "v2":
        coroutine = __wait_result_layer_motion(name = name, start_time = t, getFuc = get_current_layer_motion_play_state)
    loop = asyncio.get_event_loop()
    tasks = loop.create_task(coroutine)
    loop.run_until_complete(tasks)
    return True



def upload_motion(filePath: str):
    """Upload a motion file

    Uploads the motion file to /home/pi/Documents/motions

    Args:
        file(str):path of the .hts file (including its name)

    Returns:
           Dict:
           e.g::
 
                {
                    "code": integer (int32) return code, 0 = OK
                    "data": {},
                    "msg": string message "success"
                }

    """
    motions_url = basic_url+"motions"
    headers = {'Authorization': 'multipart/form-data'}
    files = {'file': open(filePath, 'rb')}
    response = requests.post(url=motions_url, files=files, headers=headers)
    res = json.loads(str(response.content.decode("utf-8")))
    return res

def get_motion_list_value():
    """Get the list of motion files

    Returns:
           List:
           e.g::              
    [A, B, C, D, E, F ,G]
    """
    motions_url = basic_url+"motions/list"
    response = requests.get(url=motions_url, headers=headers)
    res = json.loads(str(response.content.decode("utf-8")))
    if not __resIsSuccess(res):
        logging.error("error code = %d msg = %s",res.get("code",-1),res.get("msg",""))
        return []
    motion = []
    for item in res['data']['system_hts_motions']:
        motion.append(item['name'].rsplit('.', 1)[0])
    for item in res['data']['system_layers_motions']:
        motion.append(item['name'].rsplit('.', 1)[0])
    for item in res['data']['user_hts_motions']:
        motion.append(item['name'].rsplit('.', 1)[0])
    for item in res['data']['user_layers_motions']:
        motion.append(item['name'].rsplit('.', 1)[0])
    return motion

def get_motion_list():
    """Get the list of motion files

    Returns:
           Dict:
           e.g::
                {
                    "code": 0,
                    "data": {
                    "system_hts_motions": [
      {
        "music": true,
        "name": "A"
      },
      {
        "music": false,
        "name": "B"
      }
    ],
    "system_layers_motions": [
      {
        "music": true,
        "name": "C"
      },
      {
        "music": false,
        "name": "D"
      }
    ],
    "user_hts_motions": [
      {
        "music": true,
        "name": "E"
      },
      {
        "music": false,
        "name": "F"
      }
    ],
    "user_layers_motions": [
      {
        "music": true,
        "name": "G"
      },
      {
        "music": false,
        "name": "H"
      }
    ]
                    },
                    "msg": "Success"
                }

    """
    motions_url = basic_url+"motions/list"
    response = requests.get(url=motions_url, headers=headers)
    res = json.loads(str(response.content.decode("utf-8")))
    return res


def control_motion_gait(speed_v: int = 0, speed_h: int = 0, steps: int = 0, period: int = 1, wave: bool = False):
    """Control the walking gait

    Args:
        period : integer (int32) in [0, 5]. period = 0 stops the gait.
        speed_v : integer (int32) forwards/backwards walking speed, in [-5, 5].
        speed_h : integer (int32) sideways walking speed, in [-5, 5].
        steps: integer (int32) total number of steps, positive. steps = 0 (the default) means a huge value, one billion.
        wave: bool whether to swing the arms, true or false.

    Returns:
           Dict:
           e.g::
 
                {
                    code:integer (int32) return code, 0 = OK
                    msg:string message
                }

    """
    motion_url = basic_url + "motions/gait"
    timestamp = int(time.time()*1000)
    param = {
        "speed_v": speed_v,
        "speed_h": speed_h,
        "steps": steps,
        "period": period,
        "timestamp": timestamp,
        "wave": wave
    }
    json_data = json.dumps(param)
    response = requests.put(url=motion_url, data=json_data, headers=headers)
    res = json.loads(str(response.content.decode("utf-8")))
    return res


def get_motion_gait_state():
    """Get the state of the walking gait

    Returns:
           Dict:
           e.g::
 
                {
                    "code": 0,
                    "data": {
                                "status": 8,
                                "timestamp": 0
                            },
                    "msg": "Success"
                }

    Note:
        Meaning of the status field:

        0 --> Start to enter gait ready state.

        1 --> Already enter gait ready state.

        2 --> Start to walk.

        3 --> Reach the maximum steps.

        4 --> Start to entery gait stop state.

        5 --> Already enter gait stop state.

        6 --> Start to exit gait ready state.

        7 --> Already exit gait ready state.

        8 --> Idle state(no gait task).


    """
    motion_url = basic_url + "motions/gait"
    response = requests.get(url=motion_url, headers=headers)
    res = json.loads(str(response.content.decode("utf-8")))
    return res


def exit_motion_gait():
    """Exit the walking gait

    The robot goes from the crouched gait pose back to standing

    Returns:
           Dict:
           e.g::
 
                {
                    "code": 0,
                    "data": {},
                    "msg": "Success"
                }

    """
    motion_url = basic_url + "motions/gait"
    payload = {"timestamp": 0}
    response = requests.delete(url=motion_url, headers=headers,data = json.dumps(payload))
    res = json.loads(str(response.content.decode("utf-8")))
    return res


def sync_do_motion_gait(speed_v: int = 0, speed_h: int = 0, steps: int = 0, period: int = 1, wave: bool = False):
    """Control the walking gait and return when it finishes

    Args:
        period : integer (int32) in [0, 5]. period = 0 stops the gait.
        speed_v : integer (int32) forwards/backwards walking speed, in [-5, 5].
        speed_h : integer (int32) sideways walking speed, in [-5, 5].
        steps: integer (int32) total number of steps, positive. steps = 0 (the default) means a huge value, one billion.
        wave: bool whether to swing the arms, true or false.

    Returns:
           BOOL:False = failure, True = finished

    """
    # No stand up, since we could do multiple times
    t = int(time.time() * 1000)
    res = control_motion_gait(speed_v = speed_v, speed_h = speed_h, steps = steps, period = period, wave = wave)
    if res['code'] != 0:
        logging.error("do motion gait failed error code = %d msg = %s",res.get("code",-1),res.get("msg","unknow error"))
        return False
    coroutine = __wait_result_gait(start_time=t, type='start', getFuc=get_motion_gait_state)
    loop = asyncio.get_event_loop()
    tasks = loop.create_task(coroutine)
    loop.run_until_complete(tasks)
    return True
####aprilTag
def get_aprilTag_recognition_status():
    """Get the state of the AprilTag recognition

    Returns:
           Dict: state of the AprilTag recognition
           e.g::

                {
                    "status":"run",
                    "data":{
                        "AprilTagStatus":
                        [
                            {"id":10,"orientation-x":2.00,"orientation-y":2.00,"orientation-z":2.00,"orientation-w":2.00,"postion-x":1,"postion-y":1,"postion-z":1},
                            {"id":11,"orientation-x":2.00,"orientation-y":2.00,"orientation-z":2.00,"orientation-w":2.00,"postion-x":1,"postion-y":1,"postion-z":1},
                        ]
                    },
                    "code":0,
                    "msg":""
                }
    """
    servos_url = basic_url+"visions/aprilTag"
    response = requests.get(url=servos_url, headers=headers)
    res = json.loads(str(response.content.decode("utf-8")))
    if not __resIsSuccess(res):
        logging.error("error code = %d msg = %s",res.get("code",-1),res.get("msg",""))
        return -1
    return res

PaprilTagStream = None
def start_aprilTag_recognition(tags: List,enableStream: bool = False):
    """Start the AprilTag recognition
    Args:
        tags: id and size of the AprilTags to recognise
        enableStream: whether to open the video stream
    Returns:
           Dict:
           e.g::
 
                {
                    code:integer (int32) return code, 0 = OK
                    msg:string message
                    stream_url:string  video stream address
                }
    """
    motion_url = basic_url + "visions/aprilTag"
    # aprilTags = []
    # for key,value in tags.items():
    #     tag = {"id":key,"size":value}
    #     aprilTags.append(tag)
    param = {
                "operation": "start",
                "tags":tags,
                "remote_stream_enable":enableStream
            }
    json_data = json.dumps(param)
    response = requests.put(url=motion_url, data=json_data, headers=headers)
    res = json.loads(str(response.content.decode("utf-8")))
    global PaprilTagStream
    global ip
    streamUrl = ""
    if not (PaprilTagStream is None) and PaprilTagStream.is_alive():
       return res
    if (res["code"] == 0 or res['code'] == 20003) and enableStream:
        streamUrl = res["streamUrl"]
        if res['code'] == 20003:
            if ip != "127.0.0.1":
                port = res["streamUrl"][7:][res["streamUrl"][7:].find(':') + 1:]
                streamUrl = "http://" + ip + ":" + port
        PaprilTagStream=Process(target=__openStreamWindow,args=('aprilTag',streamUrl,ip)) # the trailing comma is required
        PaprilTagStream.start()
    return res

def __openStreamWindow(windowName,url,ip_addr:str = ip):
    camera = cv2.VideoCapture(url)
    ret = camera.isOpened()
    counter = 0
    if not ret:
        print('Unable to accquire data')
        cv2.destroyAllWindows()
        cv2.waitKey(1)
        if windowName == "aprilTag":
            yan_api_init(ip_addr)
            __stop_aprilTag_recognition()
        return
    try:
        while True:
            ret, frame = camera.read()
            if not ret:
                print('fail to read data, ip may not correct')
                if counter > 2:
                    print('maximum 2 retry occur, exit...')
                    cv2.destroyAllWindows()
                    cv2.waitKey(1)
                    camera.release()
                    exit(0)
                else:
                    # cv2.destroyAllWindows()
                    print('retry  VideoCapture')
                    cv2.waitKey(1)
                    camera.release()
                    counter += 1
                    camera = cv2.VideoCapture(url)
                    continue
            else:
                counter = 0
            cv2.imshow(windowName, frame)
            cv2.waitKey(1)
            if cv2.getWindowProperty(windowName, cv2.WND_PROP_VISIBLE) <= 0 and sys.platform != "darwin":
               if windowName == "aprilTag":
                    yan_api_init(ip_addr)
                    __stop_aprilTag_recognition()
               break
    except:
        print('program crash')
        if windowName == "aprilTag":
            yan_api_init(ip_addr)
            __stop_aprilTag_recognition()
        cv2.destroyAllWindows()
        cv2.waitKey(1)

def __stop_aprilTag_recognition():
    """Stop the AprilTag recognition
    Returns:
           Dict:
           e.g::
 
                {
                    code:integer (int32) return code, 0 = OK
                    msg:string message
                }
    """
    motion_url = basic_url + "visions/aprilTag"
    timestamp = int(time.time()*1000)
    param = {
            "operation": "stop",
            "timestamp": timestamp
            }
    json_data = json.dumps(param)
    response = requests.put(url=motion_url, data=json_data, headers=headers)
    res = json.loads(str(response.content.decode("utf-8")))
    return res

def stop_aprilTag_recognition():
    """Stop the AprilTag recognition
    Returns:
           Dict:
           e.g::
 
                {
                    code:integer (int32) return code, 0 = OK
                    msg:string message
                }
    """
    res = __stop_aprilTag_recognition()
    global PaprilTagStream
    if not (PaprilTagStream is None) and PaprilTagStream.is_alive():
        PaprilTagStream.terminate()
        PaprilTagStream = None
    return res
####QR code
def get_QR_code_recognition_status():
    """Get the state of the QR code recognition

    Returns:
           Dict: state of the QR code recognition
           e.g::

                {
                    "status":"run",
                    "data":{
                         "content":""
                    }
                    "code":0,
                    "msg":""
                }
    """
    servos_url = basic_url+"visions/QR"
    response = requests.get(url=servos_url, headers=headers)
    res = json.loads(str(response.content.decode("utf-8")))
    if not __resIsSuccess(res):
        logging.error("error code = %d msg = %s",res.get("code",-1),res.get("msg",""))
    return res

PqrStream = None
def start_QR_code_recognition(enableStream: bool = False):
    """Start the QR code recognition
    Args:
        timeOut: maximum wait in seconds; 0 = forever
    Returns:
        Dict:
           e.g::
                {
                    code:integer (int32) return code, 0 = OK
                    msg:string message
                }
        
    """
    motion_url = basic_url + "visions/QR"
    param = {
              "operation": "start",
              "remote_stream_enable":enableStream
            }
    json_data = json.dumps(param)
    response = requests.put(url=motion_url, data=json_data, headers=headers)
    res = json.loads(str(response.content.decode("utf-8")))
    global PqrStream
    global ip
    streamUrl = ""
    if not (PqrStream is None) and PqrStream.is_alive():
       PqrStream.terminate()
       PqrStream = None
    if (res["code"] == 0 or res['code'] == 20003) and enableStream:
        streamUrl = res["streamUrl"]
        if res['code'] == 20003:
            if ip != "127.0.0.1":
                port = res["streamUrl"][7:][res["streamUrl"][7:].find(':') + 1:]
                streamUrl = "http://" + ip + ":" + port
        PqrStream=Process(target=__openStreamWindow,args=('qrCode',streamUrl)) # the trailing comma is required
        PqrStream.start()
    return res

def stop_QR_code_recognition():
    """Stop the QR code recognition
    Returns:
           Dict:
           e.g::
                {
                    code:integer (int32) return code, 0 = OK
                    msg:string message
                }
    """
    motion_url = basic_url + "visions/QR"
    param = {
                "operation": "stop",
            }
    json_data = json.dumps(param)
    response = requests.put(url=motion_url, data=json_data, headers=headers)
    res = json.loads(str(response.content.decode("utf-8")))
    global PqrStream
    if not (PqrStream is None) and PqrStream.is_alive():
        PqrStream.terminate()
        PqrStream = None
    return res

def sync_do_QR_code_recognition(timeOut:int = 8):
    """Start the QR code recognition and return on success or timeout
    Args:
        timeOut: maximum wait in seconds; <= 0 = forever
    Returns:
           Dict:
           e.g::

                {
                    code: integer  return code: 0 = OK
                    content: string recognised text
                    status: string state
                    msg: string  message
                }
    """
    res = start_QR_code_recognition(True)
    if not (res['code'] == 0 or res['code'] == 20003):
        logging.error("start QR code recognition failed error code = %d msg = %s",res.get("code",-1),res.get("msg","unknow error"))
        return res
    coroutine = __wait_result_QR(get_QR_code_recognition_status,timeOut,True)
    loop = asyncio.get_event_loop()
    tasks = loop.create_task(coroutine)
    loop.run_until_complete(tasks)
    return tasks.result()

####ObjectTracking####
def get_object_tracking_status():
    """Get the state of the object tracking

    Returns:
           e.g::

                {
                    "status":"run",
                    "code":0,
                    "msg":"Success"
                }
    """
    object_tracking_url = basic_url+"visions/object/tracking"
    response = requests.get(url=object_tracking_url, headers=headers)
    res = json.loads(str(response.content.decode("utf-8")))
    if not __resIsSuccess(res):
        logging.error("error code = %d msg = %s",res.get("code",-1),res.get("msg",""))
    return res

def start_object_tracking(name: str = "", width: int = 0, height: int = 0):
    """Start the object tracking
    Args:
        name: object to track: wukong, yanshee, rubik_cube, orange, red_apple. Optional
        width: with an object, width of its cross-section seen by the camera, in m. Optional, uses the system default
        height: with an object, height of its cross-section seen by the camera, in m. Optional, uses the system default
        Without an object, the largest one recognised is tracked, with the default cross-section (object seen from the front)

        Default width and height:
        yanshee 0.1 0.365
        wukong 0.06 0.24
        orange 0.075 0.085
        red apple 0.08 0.075
        rubik cube 0.057 0.057

    Returns:
           e.g::

                {
                    "data":{},
                    "code":0,
                    "msg":"Success"
                }
    """
    object_tracking_url = basic_url+"visions/object/tracking"
    if name != "":
        msg = {"operation":"start", "name":name, "width":width, "height": height}
    else:
        msg = {"operation":"start"}
    response = requests.put(url=object_tracking_url, data = json.dumps(msg), headers=headers)
    res = json.loads(str(response.content.decode("utf-8")))
    if not __resIsSuccess(res):
        logging.error("error code = %d msg = %s",res.get("code",-1),res.get("msg",""))
    return res

def stop_object_tracking():
    """Stop the object tracking
    Returns:
           e.g::

                {
                    "data":{},
                    "code":0,
                    "msg":"Success"
                }
    """
    object_tracking_url = basic_url+"visions/object/tracking"
    msg = {"operation":"stop"}
    response = requests.put(url=object_tracking_url, data = json.dumps(msg), headers=headers)
    res = json.loads(str(response.content.decode("utf-8")))
    if not __resIsSuccess(res):
        logging.error("error code = %d msg = %s",res.get("code",-1),res.get("msg",""))
    return res


def config_object_tracking(track_timeout: int, detect_timeout: int):
    """Configure the object tracking
    Args:
        track_timeout: timeout after losing the object, in s, 1 - 100, default 5 s
        detect_timeout: timeout when no object is detected, in s, 0 - 100, 0 = no limit, default 10 s
        The object tracking must be stopped to configure it
    Returns:
           e.g::

                {
                    "data":{},
                    "code":0,
                    "msg":"Success"
                }
    """
    object_tracking_config_url = basic_url+"visions/object/tracking/config"
    msg = {"track_timeout":track_timeout, "detect_timeout":detect_timeout}
    response = requests.put(url=object_tracking_config_url, data = json.dumps(msg), headers=headers)
    res = json.loads(str(response.content.decode("utf-8")))
    if not __resIsSuccess(res):
        logging.error("error code = %d msg = %s",res.get("code",-1),res.get("msg",""))
    return res

####Servos####
def get_servo_angle_value(name:str):
    """Get servo angles

    One servo per call

    Args:
        name:String servo name

    Note:
        Available parameters

        ("RightShoulderRoll","right_shoulder_roll"), #servo No.1

        ("RightShoulderFlex","right_shoulder_flex"), #servo No.2

        ("RightElbowFlex","right_elbow_flex"),       #servo No.3

        ("LeftShoulderRoll","left_shoulder_roll"),   #servo No.4

        ("LeftShoulderFlex","left_shoulder_flex"),   #servo No.5

        ("LeftElbowFlex","left_elbow_flex"),         #servo No.6

        ("RightHipLR","right_hip_lr"),               #servo No.7

        ("RightHipFB","right_hip_fb"),               #servo No.8

        ("RightKneeFlex","right_knee_flex"),         #servo No.9

        ("RightAnkleFB","right_ankle_fb"),           #servo No.10

        ("RightAnkleUD","right_ankle_ud"),           #servo No.11

        ("LeftHipLR","left_hip_lr"),                 #servo No.12

        ("LeftHipFB","left_hip_fb"),                 #servo No.13

        ("LeftKneeFlex","left_knee_flex"),           #servo No.14

        ("LeftAnkleFB","left_ankle_fb"),             #servo No.15

        ("LeftAnkleUD","left_ankle_ud"),             #servo No.16

        ("NeckLR","neck_lr")                         #servo No.17

    Returns:
           int: servo angle

    Examples:
        Get servo 2
        >>> res = YanAPI.get_servo_angle_value("RightShoulderFlex")

    """
    servos_url = basic_url+"servos/angles"
    params = {'names':[name]}
    response = requests.get(url=servos_url, headers=headers, params=params)
    res = json.loads(str(response.content.decode("utf-8")))
    if not __resIsSuccess(res):
        logging.error("error code = %d msg = %s",res.get("code",-1),res.get("msg",""))
        return -1
    values =  res["data"].popitem()
    return values[1]



def get_servos_angles(names: List[str]):
    """Get servo angles

    One or more servos per call

    Args:
        names: list[String] list of servo names

    Note:
        Available parameters

        ("RightShoulderRoll","right_shoulder_roll"), #servo No.1

        ("RightShoulderFlex","right_shoulder_flex"), #servo No.2

        ("RightElbowFlex","right_elbow_flex"),       #servo No.3

        ("LeftShoulderRoll","left_shoulder_roll"),   #servo No.4

        ("LeftShoulderFlex","left_shoulder_flex"),   #servo No.5

        ("LeftElbowFlex","left_elbow_flex"),         #servo No.6

        ("RightHipLR","right_hip_lr"),               #servo No.7

        ("RightHipFB","right_hip_fb"),               #servo No.8

        ("RightKneeFlex","right_knee_flex"),         #servo No.9

        ("RightAnkleFB","right_ankle_fb"),           #servo No.10

        ("RightAnkleUD","right_ankle_ud"),           #servo No.11

        ("LeftHipLR","left_hip_lr"),                 #servo No.12

        ("LeftHipFB","left_hip_fb"),                 #servo No.13

        ("LeftKneeFlex","left_knee_flex"),           #servo No.14

        ("LeftAnkleFB","left_ankle_fb"),             #servo No.15

        ("LeftAnkleUD","left_ankle_ud"),             #servo No.16

        ("NeckLR","neck_lr")                         #servo No.17

    Returns:
           Dict:
           e.g::
 
                {
                    code:integer (int32) return code, 0 = OK
                    data:
                                                {
                            RightShoulderRoll:integer maximum:180 servo 1
                            RightShoulderFlex: integer maximum:180 servo 2
                            RightElbowFlex: integer maximum:180 servo 3
                            LeftShoulderRoll: integer maximum:180 servo 4
                            LeftShoulderFlex:integer maximum:180 servo 5
                            LeftElbowFlex: integer maximum:180 servo 6
                            RightHipLR: integer maximum:180 servo 7
                            RightHipFB: integer maximum:180 servo 8
                            RightKneeFlex:integer maximum:180 servo 9
                            RightAnkleFB:integer maximum:180 servo 10
                            RightAnkleUD: integer maximum:180 servo 11
                            LeftHipLR: integer maximum:180 servo 12
                            LeftHipFB: integer maximum:180 servo 13
                            LeftKneeFlex:integer maximum:180 servo 14
                            LeftAnkleFB: integer maximum:180 servo 15
                            LeftAnkleUD:integer maximum:180 servo 16
                            NeckLR: integer minimum:45 maximum:135 servo 17
                        }
                    msg: string message
                }

    Examples:
        Get the angles of servos 2 and 17

        >>> res = YanAPI.get_servos_angles(["RightShoulderFlex","NeckLR"])
            print (res["data"])

    """
    servos_url = basic_url+"servos/angles"
    params = {'names': names}
    response = requests.get(url=servos_url, headers=headers, params=params)
    res = json.loads(str(response.content.decode("utf-8")))
    return res


def set_servos_angles(angles: Dict[str, int], runtime: int = 200):
    """Set servo angles

    One or more servos per call

    Args:
        angles(map) : {servoName:angle}  servoName: servo name, angle: [0-180]
        runtime(int): minimum:200 maximum:4000 run time, ms

    Note:
        ID1/2/3/4/5/6/9/10/14/15: the range of the servo is 0-180; moving beyond it is risky.

        ID7: the range of the servo is 0-120; moving beyond it is risky.

        ID8: the range of the servo is 10-180; moving beyond it is risky.

        ID11: the range of the servo is 65-180; moving beyond it is risky.

        ID12: the range of the servo is 60-180; moving beyond it is risky.

        ID13: the range of the servo is 0-170; moving beyond it is risky.

        ID16: the range of the servo is 0-115; moving beyond it is risky.

        ID17: the range of the servo is 15-165; moving beyond it is risky.

    Returns:
           Dict:
           e.g::
 
                {
                    code:integer (int32) return code, 0 = OK
                    data:
                                                {
                            RightShoulderRoll:boolean servo 1, true = success, false = failure
                            RightShoulderFlex:boolean servo 2, true = success, false = failure
                            RightElbowFlex:boolean servo 3, true = success, false = failure
                            LeftShoulderRoll:boolean servo 4, true = success, false = failure
                            LeftShoulderFlex:boolean servo 5, true = success, false = failure
                            LeftElbowFlex:boolean servo 6, true = success, false = failure
                            RightHipLR:boolean servo 7, true = success, false = failure
                            RightHipFB:boolean servo 8, true = success, false = failure
                            RightKneeFlex:boolean servo 9, true = success, false = failure
                            RightAnkleFB:boolean servo 10, true = success, false = failure
                            RightAnkleUD:boolean servo 11, true = success, false = failure
                            LeftHipLR:boolean servo 12, true = success, false = failure
                            LeftHipFB: boolean servo 13, true = success, false = failure
                            LeftKneeFlex:boolean servo 14, true = success, false = failure
                            LeftAnkleFB:boolean servo 15, true = success, false = failure
                            LeftAnkleUD:boolean servo 16, true = success, false = failure
                            NeckLR:boolean servo 17, true = success, false = failure
                        }
                    msg:string message
                }

    """
    servos_url = basic_url+"servos/angles"
    param = {"angles": angles, "runtime": runtime}
    json_data = json.dumps(param)
    response = requests.put(url=servos_url, data=json_data, headers=headers)
    res = json.loads(str(response.content.decode("utf-8")))
    return res

def set_servos_angles_layers(data: Dict[str,Dict[int,int]]):
    """Set servo angles

    One or more servos per call

    Args:
        angles(map) : {servoName:{angle,isNeedBessel,runtime}}  servoName: servo name, angle: [0-180],isNeedBessel: whether to use variable speed (Bezier curve), runtime:minimum:200 maximum:4000 run time, ms

    Note:
        ID1/2/3/4/5/6/9/10/14/15: the range of the servo is 0-180; moving beyond it is risky.

        ID7: the range of the servo is 0-120; moving beyond it is risky.

        ID8: the range of the servo is 10-180; moving beyond it is risky.

        ID11: the range of the servo is 65-180; moving beyond it is risky.

        ID12: the range of the servo is 60-180; moving beyond it is risky.

        ID13: the range of the servo is 0-170; moving beyond it is risky.

        ID16: the range of the servo is 0-115; moving beyond it is risky.

        ID17: the range of the servo is 15-165; moving beyond it is risky.

    Returns:
           Dict:
           e.g::
 
                {
                    code:integer (int32) return code, 0 = OK
                    data:
                                                {
                        }
                    msg:string message
                }

    """
    servos_url = basic_url+"servos/angles/layers"
    param = {"data": data}
    json_data = json.dumps(param)
    response = requests.put(url=servos_url, data=json_data, headers=headers)
    res = json.loads(str(response.content.decode("utf-8")))
    return res

def sync_set_servo_rotate(angles: Dict[str, int], runtime: int = 200):
    """Set servo angles and return when done

    Args:
        angles(map) : {servoName:angle}  servoName: servo name, angle: [0-180]
        runtime(int): minimum:200 maximum:4000 run time, ms

    Note:
        ID1/2/3/4/5/6/9/10/14/15: the range of the servo is 0-180; moving beyond it is risky.

        ID7: the range of the servo is 0-120; moving beyond it is risky.

        ID8: the range of the servo is 10-180; moving beyond it is risky.

        ID11: the range of the servo is 65-180; moving beyond it is risky.

        ID12: the range of the servo is 60-180; moving beyond it is risky.

        ID13: the range of the servo is 0-170; moving beyond it is risky.

        ID16: the range of the servo is 0-115; moving beyond it is risky.

        ID17: the range of the servo is 15-165; moving beyond it is risky.

    Returns:
           BOOL:
           e.g::
 
                {
                    code:integer (int32) return code, 0 = OK
                    data:
                                                {
                            RightShoulderRoll:boolean servo 1, true = success, false = failure
                            RightShoulderFlex:boolean servo 2, true = success, false = failure
                            RightElbowFlex:boolean servo 3, true = success, false = failure
                            LeftShoulderRoll:boolean servo 4, true = success, false = failure
                            LeftShoulderFlex:boolean servo 5, true = success, false = failure
                            LeftElbowFlex:boolean servo 6, true = success, false = failure
                            RightHipLR:boolean servo 7, true = success, false = failure
                            RightHipFB:boolean servo 8, true = success, false = failure
                            RightKneeFlex:boolean servo 9, true = success, false = failure
                            RightAnkleFB:boolean servo 10, true = success, false = failure
                            RightAnkleUD:boolean servo 11, true = success, false = failure
                            LeftHipLR:boolean servo 12, true = success, false = failure
                            LeftHipFB: boolean servo 13, true = success, false = failure
                            LeftKneeFlex:boolean servo 14, true = success, false = failure
                            LeftAnkleFB:boolean servo 15, true = success, false = failure
                            LeftAnkleUD:boolean servo 16, true = success, false = failure
                            NeckLR:boolean servo 17, true = success, false = failure
                        }
                    msg:string message
                }

    """
    res = set_servos_angles(angles = angles, runtime = runtime)
    if res['code'] != 0:
        logging.error("set servo failed error code = %d msg = %s",res.get("code",-1),res.get("msg","unknow error"))
        return res
    coroutine = __wait_result_by_time(runtime / 1000) # ms --> s
    loop = asyncio.get_event_loop()
    tasks = loop.create_task(coroutine)
    loop.run_until_complete(tasks)
    return res


def get_servos_mode(names: List[str]):
    """Get the working mode of the servos

    One or more servos per call

    Args:
        names(list[str]): list of servo names

    Returns:
           Dict:
           e.g::
 
                {
                    code (integer): Return code, 0 means success ,
                    data (ServosMode),
                    msg (string): Return message
                }

    Note:
       ServosMode:

                LeftAnkleFB (string, optional): Servo 15 = ['work', 'program', 'unknown', 'nonsupport']

                LeftAnkleUD (string, optional): Servo 16 = ['work', 'program', 'unknown', 'nonsupport']

                LeftElbowFlex (string, optional): Servo 6 = ['work', 'program', 'unknown', 'nonsupport']

                LeftHipFB (string, optional): Servo 13 = ['work', 'program', 'unknown', 'nonsupport']

                LeftHipLR (string, optional): Servo 12 = ['work', 'program', 'unknown', 'nonsupport']

                LeftKneeFlex (string, optional): Servo 14 = ['work', 'program', 'unknown', 'nonsupport']

                LeftShoulderFlex (string, optional): Servo 5 = ['work', 'program', 'unknown', 'nonsupport']

                LeftShoulderRoll (string, optional): Servo 4 = ['work', 'program', 'unknown', 'nonsupport']

                NeckLR (string, optional): Servo 17 = ['work', 'program', 'unknown', 'nonsupport']

                RightAnkleFB (string, optional): Servo 10 = ['work', 'program', 'unknown', 'nonsupport']

                RightAnkleUD (string, optional): Servo 11 = ['work', 'program', 'unknown', 'nonsupport']

                RightElbowFlex (string, optional): Servo 3 = ['work', 'program', 'unknown', 'nonsupport']

                RightHipFB (string, optional): Servo 8 = ['work', 'program', 'unknown', 'nonsupport']

                RightHipLR (string, optional): Servo 7 = ['work', 'program', 'unknown', 'nonsupport']

                RightKneeFlex (string, optional): Servo 9 = ['work', 'program', 'unknown', 'nonsupport']

                RightShoulderFlex (string, optional): Servo 2 = ['work', 'program', 'unknown', 'nonsupport']

                RightShoulderRoll (string, optional): Servo 1 = ['work', 'program', 'unknown', 'nonsupport']

    Examples:
        >>> res = YanAPI.get_servos_mode(["NeckLR","RightShoulderFlex"])
           print(res)
           ==============
           {
                "code": 0,
                "data": {
                            "NeckLR": "nonsupport",
                            "RightShoulderFlex": "nonsupport"
                        },
                "msg": "success"
            }

    """
    servos_url = basic_url+"servos/mode"
    params = {"names": names}
    response = requests.get(url=servos_url, headers=headers, params=params)
    res = json.loads(str(response.content.decode("utf-8")))
    return res


def set_servos_mode(mode: str, servos: List[str]):
    """Set the working mode of the servos

    There are two modes: work and program. In program mode the servos are unpowered and can be read back. One or more servos per call.

    Args:
        mode(str): work or program
        servos(list[str]):  servo name

    Returns:
           Dict:
           e.g::
 
                {
                    "code": 0,
                    "data": {
                                "NeckLR": true,
                                "RightShoulderFlex": true
                            },
                    "msg": "success"
                }

    """
    servos_url = basic_url+"servos/mode"
    param = {"mode": mode, "servos": []}
    for i in range(len(servos)):
        param["servos"].append({"name": servos[i]})
    json_data = json.dumps(param)
    response = requests.put(url=servos_url, data=json_data, headers=headers)
    res = json.loads(str(response.content.decode("utf-8")))
    return res

####Sensors####

def sensor_calibration(id: int):
    """Calibrate a sensor

    Only the motion sensor (gyro) can be calibrated

    Args:
        id(int):sensor id, 1-127

    Returns:
           Dict:
           e.g::
 
                {
                    "code": 0,
                    "data": {},
                    "msg": "Success"
                }

    """
    __set_sensors(operation="Calibrate",type = "gyro",id=id)

def __set_sensors(operation: str, id: int, type: str, value: int = 0):
    """Configure a sensor (calibrate it or change its address)

    Only the motion sensor (gyro) can be calibrated

    Args:
        operation(str):modify: change the I2C address of the sensor. Calibrate: gyro only.
        id(int):sensor id, 1-127
        type(str):sensor type. Default: gyro. One of: "gyro", "infrared", "ultrasonic", "touch", "pressure"
        value(int):optional, default 0: new I2C address (id) of the sensor. Not needed to calibrate the gyro.

    Note:
        Factory ranges of the sensors:

        Ultrasonic sensor 17~22;

        Infrared sensor 23~28;

        Touch sensor 29~34;

        Pressure Sensor 35~40;

    Returns:
           Dict:
           e.g::
 
                {
                    "code": 0,
                    "data": {},
                    "msg": "Success"
                }

    """
    sensors_url = basic_url+"sensors"
    param = {"operation": operation, "sensor":
             {"id": id, "type": type, "value": value}}
    json_data = json.dumps(param)
    response = requests.put(url=sensors_url, data=json_data, headers=headers)
    res = json.loads(str(response.content.decode("utf-8")))
    return res

def get_sensors_list_value():
    """Get the list of sensors (convenience method)

    Returns:
           List:
           e.g::

                [
                    type:string sensor name: gyro, infrared, ultrasonic, environment, touch, pressure
                ]

    """
    sensor_url = basic_url+"sensors/list"
    response = requests.get(url=sensor_url, headers=headers)
    res = json.loads(str(response.content.decode("utf-8")))
    if not __resIsSuccess(res):
        logging.error("error code = %d msg = %s",res.get("code",-1),res.get("msg",""))
        return []
    sensors = res["data"]["sensors"]
    sensorsName = []
    for sensor in sensors:
        sensorName = sensor.get("type")
        if sensorName:
            sensorsName.append(sensorName)
    return sensorsName


def get_sensors_list():
    """Get the list of sensors

    Returns:
           Dict:
           e.g::
 
                {
                    "code": 0,
                    "data": {
                            sensors:
                                [
                                    {
                                        id: integer (int32) minimum:1 maximum:127 sensor address
                                        slot:integer (int32) minimum:1 maximum:6 sensor slot
                                        type:string sensor name: gyro, infrared, ultrasonic, environment, touch, pressure
                                        version: integer (int32) sensor version
                                    }
                                ]
                            },
                    "msg": "Success"
                }

    """
    sensor_url = basic_url+"sensors/list"
    response = requests.get(url=sensor_url, headers=headers)
    res = json.loads(str(response.content.decode("utf-8")))
    return res

def get_sensors_environment_value():
    """Get the environment sensor values (convenience method)

    Returns:
        Dict:
        e.g::

             {
                id: integer (int32) minimum:1 maximum:127
                slot:integer (int32) minimum:1 maximum:6 sensor slot
                temperature:integer (int32) temperature
                humidity: integer (int32) humidity
                pressure: integer (int32) atmospheric pressure
            }
    """
    res = get_sensors_environment()
    if not __resIsSuccess(res):
         logging.error("error code = %d msg = %s",res.get("code",-1),res.get("msg",""))
         return "Failed to get environment sensor value."
    values = res["data"]["environment"]
    if len(values) == 0:
        return "not connected to sensor."
    return values[0]

def get_sensors_environment():
    """Get the environment sensor values

    Note:
    Call sensors/list first to check that the sensor is detected.

    Returns:
           Dict:
           e.g::
 
                {
                    code: integer (int32) return code, 0 = OK
                    data:
                                                {
                            environment:[
                                                                                        {
                                                id: integer (int32) minimum:1 maximum:127
                                                slot:integer (int32) minimum:1 maximum:6 sensor slot
                                                temperature:integer (int32) temperature
                                                humidity: integer (int32) humidity
                                                pressure: integer (int32) atmospheric pressure
                                            }
                                        ]
                        }
                    msg:string message
                }

    """
    sensor_url = basic_url+"sensors/environment"
    response = requests.get(url=sensor_url, headers=headers)
    res = json.loads(str(response.content.decode("utf-8")))
    return res


def get_sensors_gyro():
    """Get the values of the 9-axis motion sensor (gyro)

    Returns:
           Dict:
           e.g::
 
                {
                    code:integer (int32) return code, 0 = OK
                    data:
                                                {
                            gyro:[
                                                                        {
                                        id: integer (int32) minimum:1 maximum:127
                                        gyro-x:number (float)
                                        gyro-y:number (float)
                                        gyro-z:number (float)
                                        accel-x:number (float)
                                        accel-y:number (float)
                                        accel-z:number
                                        compass-x:number (float)
                                        compass-y:number (float)
                                        compass-z:number (float)
                                        euler-x:number (float)
                                        euler-y:number (float)
                                        euler-z:number (float)
                                    }
                                ]
                        }
                    msg:string message
                }

    """
    sensor_url = basic_url+"sensors/gyro"
    response = requests.get(url=sensor_url, headers=headers)
    res = json.loads(str(response.content.decode("utf-8")))
    return res

def get_sensors_infrared_value():
    """Get the infrared distance sensor values (convenience method)

    Returns:
        int: distance, mm
    """
    res = get_sensors_infrared()
    if not __resIsSuccess(res):
         logging.error("error code = %d msg = %s",res.get("code",-1),res.get("msg",""))
         return "Failed to get infrared distance sensor value."
    values = res["data"]["infrared"]
    if len(values) == 0:
        return "not connected to sensor."
    return values[0]["value"]

def get_sensors_infrared(id: List[int] = None, slot: List[int] = None):
    """Get the infrared distance sensor values

    Args:
        id(List[int]): sensor address, optional
        slot(List[int]): sensor slot, optional

    Returns:
           Dict:
           e.g::
 
                {
                    code:integer (int32) return code, 0 = OK
                    data:
                                                {
                            infrared:
                                    [
                                                                                {
                                            id: integer (int32) minimum:1 maximum:127 sensor address
                                            slot: integer (int32) minimum:1 maximum:6 sensor slot
                                            value: integer (int32) distance, mm
                                        }
                                    ]
                        }
                    msg:string message
                }

    """
    sensor_url = basic_url+"sensors/infrared"
    if (id != None) and (slot == None):
        params = {"id": id}
        response = requests.get(url=sensor_url, headers=headers, params=params)
    elif (id == None) and (slot != None):
        params = {"slot": slot}
        response = requests.get(url=sensor_url, headers=headers, params=params)
    elif (id != None) and (slot != None):
        params = {"id": id, "slot": slot}
        response = requests.get(url=sensor_url, headers=headers, params=params)
    else:
        response = requests.get(url=sensor_url, headers=headers)
    res = json.loads(str(response.content.decode("utf-8")))
    return res

def get_sensors_pressure_value():
    """Get the pressure sensor values (convenience method)

    Returns:
        int:pressure sensor value
    """
    res = get_sensors_pressure()
    if not __resIsSuccess(res):
         logging.error("error code = %d msg = %s",res.get("code",-1),res.get("msg",""))
         return "Failed to get pressure sensor value."
    values = res["data"]["pressure"]
    if len(values) == 0:
        return "not connected to sensor."
    return values[0]["value"]

def get_sensors_pressure(id: List[int] = None, slot: List[int] = None):
    """Get the values of the pressure sensors on the robot

    Args:
        id(List[int]): sensor address, optional
        slot(List[int]): sensor slot, optional

    Returns:
           Dict:
           e.g::
 
                {
                    code:integer (int32) return code, 0 = OK
                    data:
                                                {
                            pressure:
                                    [ 
                                        {
                                            id: integer (int32) minimum:1 maximum:127 sensor address
                                            slot: integer (int32) minimum:1 maximum:6 sensor slot
                                            value: integer (int32) pressure, N
                                        }
                                    ]
                        }
                    msg:string message
                }

    """
    sensor_url = basic_url+"sensors/pressure"
    if (id != None) and (slot == None):
        params = {"id": id}
        response = requests.get(url=sensor_url, headers=headers, params=params)
    elif (id == None) and (slot != None):
        params = {"slot": slot}
        response = requests.get(url=sensor_url, headers=headers, params=params)
    elif (id != None) and (slot != None):
        params = {"id": id, "slot": slot}
        response = requests.get(url=sensor_url, headers=headers, params=params)
    else:
        response = requests.get(url=sensor_url, headers=headers)
    res = json.loads(str(response.content.decode("utf-8")))
    return res

def get_sensors_touch_value():
    """Get the touch sensor values (convenience method)

    Returns:
        int:touch sensor value 0 (not touched), 1 (btn1), 2 (btn2), 3 (both)
    """
    res = get_sensors_touch()
    if not __resIsSuccess(res):
         logging.error("error code = %d msg = %s",res.get("code",-1),res.get("msg",""))
         return "Failed to get touch sensor value."
    values = res["data"]["touch"]
    if len(values) == 0:
        return "not connected to sensor."
    return values[0]["value"]

def get_sensors_touch(id: int = None, slot: List[int] = None):
    """Get the touch sensor values

    Args:
        id(array[Integer]): (int32)  sensor address, optional
        slot(array[Integer]): (int32)  sensor slot, optional

    Returns:
           Dict:
           e.g::
 
                {
                    code:integer (int32) return code, 0 = OK
                    data:
                                                {
                            touch:
                                [ 
                                    {
                                        id: integer (int32) minimum:1 maximum:127 sensor address
                                        slot: integer (int32) minimum:1 maximum:6 sensor slot
                                        value: integer (int32) 0 (not touched), 1 (btn1), 2 (btn2), 3 (both)
                                    }
                                ]
                        }
                    msg:string message
                }

    """
    sensor_url = basic_url+"sensors/touch"
    if (id != None) and (slot == None):
        params = {"id": id}
        response = requests.get(url=sensor_url, headers=headers, params=params)
    elif (id == None) and (slot != None):
        params = {"slot": slot}
        response = requests.get(url=sensor_url, headers=headers, params=params)
    elif (id != None) and (slot != None):
        params = {"id": id, "slot": slot}
        response = requests.get(url=sensor_url, headers=headers, params=params)
    else:
        response = requests.get(url=sensor_url, headers=headers)
    res = json.loads(str(response.content.decode("utf-8")))
    return res

def get_sensors_ultrasonic_value():
    """Get the ultrasonic sensor values (convenience method)

    Returns:
        int:ultrasonic sensor reading
    """
    res = get_sensors_ultrasonic()
    if not __resIsSuccess(res):
         logging.error("error code = %d msg = %s",res.get("code",-1),res.get("msg",""))
         return "Failed to get ultrasonic sensor value."
    values = res["data"]["ultrasonic"]
    if len(values) == 0:
        return "not connected to sensor."
    return values[0]["value"]

def get_sensors_ultrasonic(id=None, slot=None):
    """Get the ultrasonic sensor values

    Args:
        id(array[Integer]): (int32)  sensor address, optional
        slot(array[Integer]): (int32)  sensor slot, optional

    Returns:
           Dict:
           e.g::
 
                {
                    code: integer (int32) return code, 0 = OK
                    data:
                                                {
                            ultrasonic:
                                      [
                                        {
                                            id: integer (int32) minimum:1 maximum:127 sensor address
                                            slot:integer (int32) minimum:1 maximum:6 sensor slot
                                            value: integer (int32) distance, mm
                                        }
                                      ]
                        }
                    msg:string message
                }

    """
    sensor_url = basic_url+"sensors/ultrasonic"
    if (id != None) and (slot == None):
        params = {"id": id}
        response = requests.get(url=sensor_url, headers=headers, params=params)
    elif (id == None) and (slot != None):
        params = {"slot": slot}
        response = requests.get(url=sensor_url, headers=headers, params=params)
    elif (id != None) and (slot != None):
        params = {"id": id, "slot": slot}
        response = requests.get(url=sensor_url, headers=headers, params=params)
    else:
        response = requests.get(url=sensor_url, headers=headers)
    res = json.loads(str(response.content.decode("utf-8")))
    return res

####Voice####


def stop_voice_asr():
    """Stop the speech recognition service

    Returns:
           Dict:
           e.g::
 
                {
                    "code": 0,
                    "data": {},
                    "msg": "Success"
                }

    """
    voice_url = basic_url+"voice/asr"
    response = requests.delete(url=voice_url, headers=headers)
    res = json.loads(str(response.content.decode("utf-8")))
    return res


def get_voice_asr_state():
    """Get the state of the speech understanding

    Returns:
           Dict:
           e.g::
 
                {
                    code: 0,
                    status:string  idle = not running, run = running
                    timestamp:integer (int32) timestamp, Unix time
                    data:
                                                {
                            Data returned by the speech service
                        }
                    msg: string message
                }

    """
    voice_url = basic_url+"voice/asr"
    response = requests.get(url=voice_url, headers=headers)
    res = json.loads(str(response.content.decode("utf-8")))
    ret=get_robot_language()
    if ret["data"]["language"]=="ko" :
        return res
    dataStr = res["data"].strip(b'\x00'.decode())
    res["data"] = json.loads(dataStr)
    return res


def start_voice_asr(continues=False, timestamp=0):
    """Start the speech understanding

    If it is already running (single or continuous) it has to be stopped first.

    Args:
        continues:boolean whether to recognise continuously, default false
        timestamp:integer (int32) timestamp, Unix time

    Returns:
           Dict:
           e.g::
 
                {
                    "code": 0,
                    "data": {},
                    "msg": "Success"
                }

    """
    voice_url = basic_url+"voice/asr"
    param = {"continues": continues, "timestamp": timestamp}
    json_data = json.dumps(param)
    response = requests.put(url=voice_url, data=json_data, headers=headers)
    res = json.loads(str(response.content.decode("utf-8")))
    return res

def sync_do_voice_asr_value():
    """Run the speech understanding once and return the result (convenience method)

    Returns:
          Dict:
          e.g::

            {
                question:""# recognised text
                answer:""  # answer
            }

    """
    timestamp = int(time.time())
    start_voice_asr(timestamp=timestamp)
    coroutine = __wait_result(timestamp,get_voice_asr_state)
    loop = asyncio.get_event_loop()
    tasks = loop.create_task(coroutine)
    loop.run_until_complete(tasks)
    res = tasks.result()
    if  not __resIsSuccess(res):
        logging.error("error code = %d msg = %s",res.get("code",-1),res.get("msg",""))
        return None
    ret=get_robot_language()
    if ret["data"]["language"]=="ko" :
        return res["data"]
    return RobotAsrResult(res["data"]).retDict


def sync_do_voice_asr():
    """Run the speech understanding once and return the result

    Returns:
           Dict:
           e.g::
 
                {
                    code: integer (int32) return code, 0 = OK
                    status:string idle = not running, run = running
                    timestamp:integer (int32) timestamp, Unix time
                    data:
                        {
                            Data returned by the speech understanding
                        }
                    msg: string message
                }

    """
    timestamp = int(time.time())
    start_voice_asr(timestamp=timestamp)
    coroutine = __wait_result(timestamp, get_voice_asr_state)
    # result = asyncio.run(coroutine)

    loop = asyncio.get_event_loop()
    tasks = loop.create_task(coroutine)
    loop.run_until_complete(tasks)
    return tasks.result()


def delete_voice_asr_offline_syntax(grammar: str):
    """Delete the whole configuration of an offline grammar

    The names of the offline grammars can be listed first. The system's default one is called "defaut" and cannot be added, deleted or changed through the API

    Args:
        grammar: name of the grammar to delete.

    Returns:
           Dict:
           e.g::
 
                {
                    code: integer (int32) return code, 0 = OK
                    msg: string message
                }

    """
    voice_url = basic_url+"voice/asr/offlinesyntax"
    param = {"grammar": grammar}
    json_data = json.dumps(param)
    response = requests.delete(url=voice_url, data=json_data, headers=headers)
    res = json.loads(str(response.content.decode("utf-8")))
    return res


def get_voice_asr_offline_syntax(grammar: str):
    """Get the whole configuration of a grammar

    Args:
        grammar(str):name of the grammar.

    Returns:
           Dict:
           e.g::
 
                {
                    grammar:string grammar name, letters only
                    slot:
                        [
                            Slot declaration, letters or digits. Operators and keywords must be half-width characters; full-width ones are not supported.
                                                        {
                                name:string slot name
                            }
                        ]
                    start:string     start rule, letters or digits. Operators and keywords must be half-width characters; full-width ones are not supported.
                    startinfo:string details of the start rule
                    rule:
                        [
                            All the rules of the offline grammar
                                                        {
                                name: string rule name
                                value:string rule content
                            }
                        ]
                }
    Examples:
        >>>  res = YanAPI.get_voice_asr_offline_syntax('LocalCmd')
             print(res)
            =======================================================
            {
                "grammar": "LocalCmd",
                "rule": [
                            {
                                "name": "ok",
                                "value": "I want|I need|please|help me|I would like|please help me"
                            }
                        ],
                "slot": [
                            {
                                "name": "ok"
                            }
                        ],
                "start": "LocalCmdStart",
                "startinfo": "<ok>"
            }

    """
    voice_url = basic_url+"voice/asr/offlinesyntax"
    params = {"body": grammar}
    response = requests.get(url=voice_url, headers=headers, params=params)
    res = json.loads(str(response.content.decode("utf-8")))
    return res


def create_voice_asr_offline_syntax(object: Dict):
    """Create the configuration of a new offline grammar

    Args:
        object:dict that follows the grammar rules.

    Examples:
        e.g:
    >>> {
            "grammar": "LocalCmd",
            "rule": [
                        {
                            "name": "ok",
                            "value": "I want|I need|please|help me|I would like|please help me"
                        }，
                        {
                            "name": "hello",
                            "value": "are you there|welcome"
                        }
                    ],
            "slot": [
                        {
                            "name": "ok"
                        }，
                        {
                            "name": "hello"
                        }
                    ],
            "start": "LocalCmdStart",
            "startinfo": "<ok>|<hello>"
        }

    Returns:
           Dict:
           e.g::
 
                {
                    "code": 0,
                    "data": {},
                    "msg": "Success"
                }

    """
    voice_url = basic_url+"voice/asr/offlinesyntax"
    param = object
    json_data = json.dumps(param)
    response = requests.post(url=voice_url, data=json_data, headers=headers)
    res = json.loads(str(response.content.decode("utf-8")))
    return res


def update_voice_asr_offline_syntax(object: Dict):
    """Change the command words of a grammar and their return values

    Can be used to configure or add offline command words

    Args:
        object(Dict):dict that follows the grammar rules (its grammar name is the existing one to change)

    Examples:

        >>>  {
                "grammar": "LocalCmd",
                "rule": [
                            {
                                "name": "ok",
                                "value": "I want|I need|please|help me|I would like|please help me"
                            }，
                            {
                                "name": "hello",
                                "value": "are you there|welcome"
                            }
                        ],
                "slot": [
                            {
                                "name": "ok"
                            }，
                            {
                                "name": "hello"
                            }
                        ],
                "start": "LocalCmdStart",
                "startinfo": "<ok>|<hello>"
            }

    Returns:
           Dict:
           e.g::
 
                {
                    "code": 0,
                    "data": {},
                    "msg": "Success"
                }

    """
    voice_url = basic_url+"voice/asr/offlinesyntax"
    param = object
    json_data = json.dumps(param)
    response = requests.put(url=voice_url, data=json_data, headers=headers)
    res = json.loads(str(response.content.decode("utf-8")))
    return res


def get_voice_asr_offline_syntax_grammars():
    """Get the names of all the offline grammars

    Note:
        The system's default one is called "defaut" and cannot be added, deleted or changed through the API.

    Returns:
           Dict:
           e.g::
 
                {
                    "grammar": [
                                    {
                                        "name": "default"
                                    },
                                    {
                                        "name": String offline grammar name
                                    }
                                ]
                }

    """
    voice_url = basic_url+"voice/asr/offlinesyntax/grammars"
    response = requests.get(url=voice_url, headers=headers)
    res = json.loads(str(response.content.decode("utf-8")))
    return res


def stop_voice_iat():
    """Stop the dictation

    Returns:
           Dict:
           e.g::
 
                {
                    code: integer (int32) return code, 0 = OK
                    msg: string message
                }

    """
    voice_url = basic_url+"voice/iat"
    response = requests.delete(url=voice_url, headers=headers)
    res = json.loads(str(response.content.decode("utf-8")))
    return res


def get_voice_iat():
    """Get the result of the dictation

    Returns:
           Dict:
           e.g::
 
               {
                    code: integer (int32) return code, 0 = OK
                    status: string  idle = not running, run = running
                    timestamp: integer (int32) timestamp, Unix time
                    data:
                                                {
                            Data returned by the dictation
                        }
                    msg:string message
                }

    """
    res=get_robot_language()
    voice_url = basic_url+"voice/iat"
    response = requests.get(url=voice_url, headers=headers)
    res = json.loads(str(response.content.decode("utf-8")))
    ret=get_robot_language()
    if ret["data"]["language"]=="ko" :
        return res
    res["data"] = json.loads(res["data"].strip(
        b'\x00'.decode()))
    return res


def start_voice_iat(timestamp: int = 0):
    """Start the dictation

    If it is already running it has to be stopped first.

    Args:
        timestamp: integer (int32) timestamp, Unix time

    Returns:
           Dict:
           e.g::
 
                {
                    "code": 0,
                    "data": {},
                    "msg": "Success"
                }

    """
    voice_url = basic_url+"voice/iat"
    param = {"timestamp": timestamp}
    json_data = json.dumps(param)
    response = requests.put(url=voice_url, data=json_data, headers=headers)
    res = json.loads(str(response.content.decode("utf-8")))
    return res

def sync_do_voice_iat_value():
    """Run the dictation once and return the result (convenience method).

    Returns:
        str:recognised text

    """
    timestamp = int(time.time())
    successed = start_voice_iat(timestamp=timestamp)
    if not successed:
        return ""
    coroutine = __wait_result(timestamp,get_voice_iat)
    loop = asyncio.get_event_loop()
    task = loop.create_task(coroutine)
    loop.run_until_complete(task)
    res = task.result()
    if not __resIsSuccess(res):
        logging.error("error code = %d msg = %s",res.get("code",-1),res.get("msg",""))
        return ""
    ret=get_robot_language()
    if ret["data"]["language"]=="ko" :
        return res["data"].strip()
    words = res["data"].get("text")
    if not words:
        return ""
    words = words.get("ws")
    if not words:
        return ""
    result = ""
    for word in words:
        result += word['cw'][0]['w']
    result = result.strip().lower()
    return result

def sync_do_voice_iat():
    """Run the dictation once and return the result.

    Returns:
           Dict:
           e.g::
 
                {
                    code: integer (int32) return code, 0 = OK
                    status:string idle = not running, run = running
                    timestamp:integer (int32) timestamp, Unix time
                    data:
                       {
                            Data returned by the speech understanding
                        }
                    msg: string message
            }

    """
    timestamp = int(time.time())
    res = start_voice_iat(timestamp=timestamp)
    if res['code'] != 0:
        logging.error("do voice iat failed error code = %d msg = %s",res.get("code",-1),res.get("msg","unknow error"))
        return res
    coroutine = __wait_result(timestamp, get_voice_iat)
    loop = asyncio.get_event_loop()
    task = loop.create_task(coroutine)
    loop.run_until_complete(task)
    #result = asyncio.run(coroutine)
    return task.result()


def stop_voice_tts():
    """Stop the speech synthesis

    Returns:
           Dict:
           e.g::
 
                {
                    "code": 0,
                    "data": {},
                    "msg": "Success"
                }

    """
    voice_url = basic_url+"voice/tts"
    response = requests.delete(url=voice_url, headers=headers)
    res = json.loads(str(response.content.decode("utf-8")))
    return res


def get_voice_tts_state(timestamp: int = None):
    """Get the state of a given task or of the current one

    With a timestamp, the state of that task; without it, the current one.

    Args:
        timestamp(int64): timestamp

    Returns:
           Dict:
           e.g::
 
                {
                    code: integer (int32) return code, 0 = OK
                    status: string
                    For speech synthesis: idle = no such task, run = playing, build = being synthesised, wait = queued
                    timestamp: integer (int32) timestamp, Unix time
                    data:
                         {
                            Data returned by the speech service
                        }
                    msg:string message
                }

    """
    voice_url = basic_url+"voice/tts"
    response = requests.get(url=voice_url, headers=headers)
    if timestamp != None:
        params = {'timestamp': timestamp}
        response = requests.get(url=voice_url, headers=headers, params=params)
    res = json.loads(str(response.content.decode("utf-8")))
    res["data"] = json.loads(
        str(res["data"].strip(b'\x00'.decode())))
    return res


def start_voice_tts(tts: str = "", interrupt: bool = True, timestamp: int = 0):
    """Start a speech synthesis task

    Synthesises the text and plays it. New tasks are accepted while another one is running.

    Args:
        tts(str):text to synthesise
        interrupt(bool):whether it can be interrupted, default True
        timestamp(int): timestamp, Unix time

    Returns:
           Dict:
           e.g::
 
                {
                    "code": 0,
                    "data": {},
                    "msg": "Success"
                }

    """
    voice_url = basic_url+"voice/tts"
    param = {"tts": tts, "interrupt": interrupt, "timestamp": timestamp}
    json_data = json.dumps(param)
    response = requests.put(url=voice_url, data=json_data, headers=headers)
    res = json.loads(str(response.content.decode("utf-8")))
    return res


def sync_do_tts(tts: str = "", interrupt: bool = True):
    """Run a speech synthesis task and return when it finishes

    Args:
        tts(str):text to synthesise
        interrupt(bool):whether it can be interrupted, default True

    Returns:
           Dict:
           e.g::
 
                {
                    code: integer (int32) return code, 0 = OK
                    status: string
                    For speech synthesis: idle = no such task, run = playing, build = being synthesised, wait = queued
                    timestamp: integer (int32) timestamp, Unix time
                    data:
                        {
                            Data returned by the speech service
                        }
                    msg:string message
                }

    """
    t = int(time.time())
    res = start_voice_tts(tts = tts, interrupt = interrupt, timestamp = t)
    if res['code'] != 0:
        logging.error("do tts failed error code = %d msg = %s",res.get("code",-1),res.get("msg","unknow error"))
        return res
    coroutine = __wait_result_common(timestamp=t, getFuc=get_voice_tts_state, args=(t,))
    loop = asyncio.get_event_loop()
    tasks = loop.create_task(coroutine)
    loop.run_until_complete(tasks)
    # Success Example
    return tasks.result()

####Visions####


def get_visual_task_result(option: str, type: str):
    """Get the result of a vision task

    Args:
        option(str):model name: face, object, color, hand
        type(str):task name: face(age,gender,age_group,quantity,expression,recognition,tracking,mask,glass) object(recognition)  color(color_detect)  hand(gesture)

    Returns:
           Dict:
           e.g::
 
                {
                    code: integer return code, 0 = OK
                    type:string message type. Only one type of data is returned at a time. Allowed values: recognition,tracking,gender,age_group,quantity,color_detect,age,expression
                    data:
                                                {
                            analysis: {
                                        age: integer
                                        group: string
                                        gender: string
                                        expression: string
                                    }
                            recognition:
                                                                                {
                                            name:string
                                        }
                            quantity: integer count
                            color:
                                [
                                    list of colours, among none, black, gray, white, red, orange, yellow, green, cyan, blue, purple
                                                                        {
                                        name:string
                                    }
                                ]
                        }
                    timestamp:integer (int64) task timestamp
                    status: string state
                    msg: string message
                }

    """
    visions_url = basic_url+"visions"
    params = {'option': option, 'type': type}
    response = requests.get(url=visions_url, headers=headers, params=params)
    res = json.loads(str(response.content.decode("utf-8")))
    return res


def __control_visual_task(option: str, type: str, operation: str = "start", timestamp: int = 0):
    """Start or stop a vision task

    Args:
        option(str):task name. Allowed values: (face,color,object)
        type(str):task type. Allowed values: tracking, recognition, gender, age_group, quantity, color_detect, age, expression, mask, glass
        operation(str):command: start or stop
        timestamp(int): task timestamp

    Note:
        Allowed combinations. If option is face, type is one of:

        tracking

        recognition

        quantity

        age_group

        gender

        age

        expression

        If option is color, type is one of:

        color_detect

        If option is object, type is one of:

        recognition

    Returns:
           Dict:
           e.g::
 
                {
                    "code": 0,
                    "data": {},
                    "msg": "Success"
                }

    """
    visions_url = basic_url+"visions"
    param = {"option": option, "type": type,
             "operation": operation, "timestamp": timestamp}
    json_data = json.dumps(param)
    response = requests.put(url=visions_url, data=json_data, headers=headers)
    res = json.loads(str(response.content.decode("utf-8")))
    return res

def start_face_recognition(type: str, timestamp: int = 0):
    """Start the face recognition

    Args:
        type(str):task type, one of: tracking | recognition | quantity | age_group | gender | age | expression | mask | glass
        timestamp(int): task timestamp

    Returns:
           Dict:
           e.g::
 
                {
                    "code": 0,
                    "data": {},
                    "msg": "Success"
                }
    """
    return __control_visual_task(option = 'face',type=type,operation='start',timestamp = timestamp)

def stop_face_recognition(type: str, timestamp: int = 0):
    """Stop the face recognition

    Args:
        type(str):task type, one of: tracking | recognition | quantity | age_group | gender | age | expression | mask | glass
        timestamp(int): task timestamp

    Returns:
           Dict:
           e.g::
 
                {
                    "code": 0,
                    "data": {},
                    "msg": "Success"
                }
    """
    return __control_visual_task(option = 'face',type=type,operation='stop',timestamp = timestamp)

def sync_do_face_recognition_value(type:str):
    """Run the face recognition and return when it finishes

    Args:
        type(str):task type, one of: recognition | quantity | age_group | gender | age | expression | mask | glass

    Note:
        recognition returns name:str (the pictures have to be tagged first with set_vision_tag)

        quantity returns the number of faces:int

        age_group returns the age group:str (baby, children, juvenile, youth, middle_age, old_age, none)

        gender returns the gender:str (male, female, none)

        age returns the age:int

        expression returns the expression:str (anger, disgust, fear, happy, sad, surprised, normal, none)

        mask returns whether a mask is worn:str (masked, unmasked, not masked well)

        glass returns whether glasses are worn:str (grayglass, normalglass, noglass)

    """
    timestamp = int(time.time())
    startSuccess = start_face_recognition(type,timestamp)
    if not startSuccess:
        return None
    coroutine = __wait_result_common(timestamp=timestamp, getFuc=get_visual_task_result, args=("face", type))
    loop = asyncio.get_event_loop()
    tasks = loop.create_task(coroutine)
    loop.run_until_complete(tasks)
    ret = tasks.result()
    if not __resIsSuccess(ret):
        logging.error("error code = %d msg = %s",ret.get("code",-1),ret.get("msg",""))
        return None
    faceRes = RobotVisualTaskResult(ret["data"])
    ret = getattr(faceRes,type)
    return ret

def sync_do_face_recognition(type: str):
    """Run the face recognition and return when it finishes

    Args:
        type(str):task type, one of: recognition | quantity | age_group | gender | age | expression | mask | glass

    Returns:
           Dict:
           e.g::
 
                {
                    code: integer return code, 0 = OK
                    type:string message type. Only one type of data is returned at a time. Allowed values: recognition,tracking,gender,age_group,quantity,color_detect,age,expression,mask,glass
                    data:
                          {
                            analysis: {
                                        age: integer
                                        group: string
                                        gender: string
                                        expression: string
                                        mask: string  mask result (masked, unmasked, not masked well)
                                        glass: string glasses result (grayglass, normalglass, noglass)
                                    }
                            quantity: integer count
                        }
                    timestamp:integer (int64) task timestamp
                    status: string state
                    msg: string message
                }
    """
    timestamp = int(time.time())
    res = start_face_recognition(type,timestamp)
    if res['code'] != 0:
        logging.error("do face recognition failed error code = %d msg = %s",res.get("code",-1),res.get("msg","unknow error"))
        return res
    coroutine = __wait_result_common(timestamp=timestamp, getFuc=get_visual_task_result, args=("face", type))
    loop = asyncio.get_event_loop()
    tasks = loop.create_task(coroutine)
    loop.run_until_complete(tasks)
    return tasks.result()

def start_gesture_recognition(timestamp: int = 0):
    """Start the gesture recognition

    Args:
        timestamp(int): task timestamp

    Returns:
           Dict:
           e.g::
 
                {
                    "code": 0,
                    "data": {},
                    "msg": "Success"
                }
    """
    return __control_visual_task(option = 'hand',type='gesture',operation='start',timestamp = timestamp)

def stop_gesture_recognition(timestamp: int = 0):
    """Stop the gesture recognition

    Args:
        timestamp(int): task timestamp

    Returns:
           Dict:
           e.g::
 
                {
                    "code": 0,
                    "data": {},
                    "msg": "Success"
                }
    """
    return __control_visual_task(option = 'hand',type='gesture',operation='stop',timestamp = timestamp)

def sync_do_gesture_recognition():
    """Run the gesture recognition and return when it finishes

    Note:
        Possible return values and their meaning:
        ok	    OK
        good	thumbs up
        bad	    thumbs down
        victory	victory
        heart_hand_sign	finger heart
        digital_6_gesture   sign of the number 6
        none    (nothing recognised)

    Returns:
           Dict:
           e.g::
 
                {
                    "code": 0,
                    "data": {
                                "gesture": "ok"
                            },
                    "msg": "Success",
                    "status": "idle",
                    "timestamp": 1551838515,
                    "type": "gesture"
                }
    """
    timestamp = int(time.time())
    res = start_gesture_recognition(timestamp)
    if res['code'] != 0:
        logging.error("do gesture recognition failed error code = %d msg = %s",res.get("code",-1),res.get("msg","unknow error"))
        return res
    coroutine = __wait_result_common(timestamp=timestamp, getFuc=get_visual_task_result, args=("hand",'gesture'))
    loop = asyncio.get_event_loop()
    tasks = loop.create_task(coroutine)
    loop.run_until_complete(tasks)
    return tasks.result()

def start_color_recognition(timestamp: int = 0):
    """Start the colour recognition

    Args:
        timestamp(int): task timestamp

    Returns:
           Dict:
           e.g::
 
                {
                    "code": 0,
                    "data": {},
                    "msg": "Success"
                }
    """
    return __control_visual_task(option = 'color',type="color_detect",operation='start',timestamp = timestamp)

def stop_color_recognition(timestamp: int = 0):
    """Stop the colour recognition

    Args:
        timestamp(int): task timestamp

    Returns:
           Dict:
           e.g::
 
                {
                    "code": 0,
                    "data": {},
                    "msg": "Success"
                }
    """
    return __control_visual_task(option = 'color',type="color_detect",operation='stop',timestamp = timestamp)

def sync_do_color_recognition():
    """Run the colour recognition and return when it finishes

    Returns:
           Dict:
           e.g::
 
                {
                    code: integer return code, 0 = OK
                    type:string message type. Only one type of data is returned at a time. Allowed values: recognition,tracking,gender,age_group,quantity,color_detect,age,expression
                    data:
                          {
                            color:
                                [
                                    list of colours, among none, black, gray, white, red, orange, yellow, green, cyan, blue, purple
                                    {
                                        name:string
                                    }
                                ]
                        }
                    timestamp:integer (int64) task timestamp
                    status: string state
                    msg: string message
                }
    """
    timestamp = int(time.time())
    res = start_color_recognition(timestamp)
    if res['code'] != 0:
        logging.error("do color recognition failed error code = %d msg = %s",res.get("code",-1),res.get("msg","unknow error"))
        return res
    coroutine = __wait_result_common(timestamp=timestamp, getFuc=get_visual_task_result, args=("color", "color_detect"))
    loop = asyncio.get_event_loop()
    tasks = loop.create_task(coroutine)
    loop.run_until_complete(tasks)
    return tasks.result()

def start_object_recognition(timestamp: int = 0):
    """Start the object recognition

    Args:
        timestamp(int): task timestamp

    Returns:
           Dict:
           e.g::
 
                {
                    "code": 0,
                    "data": {},
                    "msg": "Success"
                }
    """
    return __control_visual_task(option = 'object',type="recognition",operation='start',timestamp = timestamp)

def stop_object_recognition(timestamp: int = 0):
    """Stop the object recognition

    Args:
        timestamp(int): task timestamp

    Returns:
           Dict:
           e.g::
 
                {
                    "code": 0,
                    "data": {},
                    "msg": "Success"
                }
    """
    return __control_visual_task(option = 'object',type="recognition",operation='stop',timestamp = timestamp)

def sync_do_object_recognition():
    """Run the object recognition and return when it finishes

    Returns:
           Dict:
           e.g::
 
                {
                    code: integer return code, 0 = OK
                    type:string message type. Only one type of data is returned at a time. Allowed values: recognition,tracking,gender,age_group,quantity,color_detect,age,expression
                    data:
                          {
                            recognition:
                                        {
                                            name:string
                                        }
                            quantity: integer count
                        }
                    timestamp:integer (int64) task timestamp
                    status: string state
                    msg: string message
                }
    """
    timestamp = int(time.time())
    res = start_object_recognition(timestamp)
    if res['code'] != 0:
        logging.error("do object recognition failed error code = %d msg = %s",res.get("code",-1),res.get("msg","unknow error"))
        return res
    coroutine = __wait_result_common(timestamp=timestamp, getFuc=get_visual_task_result, args=("object", "recognition"))
    loop = asyncio.get_event_loop()
    tasks = loop.create_task(coroutine)
    loop.run_until_complete(tasks)
    return tasks.result()

def do_face_entry(name:str):
    """Register a face

    Args:
        name(str):name of the person

    Returns:
        bool: (True = success, False = failure)

    """
    res = take_vision_photo()
    if not __resIsSuccess(res):
        logging.error("do face entry failed error code = %d msg = %s",res.get("code",-1),res.get("msg","unknow error"))
        return False
    path = os.path.expanduser("~")+"/"
    get_vision_photo(res["data"]["name"], path)
    photo = path + res["data"]["name"]
    photo_name = res["data"]["name"]
    # upload the face sample to the database
    res = upload_vision_photo_sample(photo)
    if os.path.exists(photo) and os.path.isfile(photo):  # if the file exists
        os.remove(photo)
    if not __resIsSuccess(res):
        logging.error("do face entry failed error code = %d msg = %s",res.get("code",-1),res.get("msg","unknow error"))
        return False
    # tag the picture
    res = set_vision_tag([photo_name],name)
    if not __resIsSuccess(res):
        logging.error("do face entry failed error code = %d msg = %s",res.get("code",-1),res.get("msg","unknow error"))
        return False
    return True


def delete_vision_photo(name: str):
    """Delete a picture

    Default folder of the pictures: /tmp/photo

    Returns:
           Dict:
           e.g::
 
                {
                    "code": 0,
                    "data": {},
                    "msg": "Success"
                }

    """
    visions_url = basic_url+"visions/photos"
    param = {"name": name}
    json_data = json.dumps(param)
    response = requests.delete(
        url=visions_url, data=json_data, headers=headers)
    res = json.loads(str(response.content.decode("utf-8")))
    return res


def get_vision_photo(name: str, savePath: str = "./"):
    """Get a picture and save it to the given path

    Args:
        name(str):picture name
        path(str):local path where it is saved.

    Returns:
           data:picture content

    """
    visions_url = basic_url+"visions/photos"
    params = {'body': name}
    response = requests.get(url=visions_url, headers=headers, params=params)
    res = response.content
    with open(savePath+name, "wb") as fp:
        fp.write(res)
    return res


def take_vision_photo(resolution: str = "640x480"):
    """Take a picture

    Saved in /tmp/photo by default

    Args:
        resolution(str):picture resolution. Default "640x480", maximum 1920x1080

    Returns:
           Dict:
           e.g::
 
                {
                    "code": 0,
                    "data": {name:string  name of the picture taken},
                    "msg": "Success"
                }

    """
    visions_url = basic_url+"visions/photos"
    param = {"resolution": resolution}
    json_data = json.dumps(param)
    response = requests.post(url=visions_url, data=json_data, headers=headers)
    res = json.loads(str(response.content.decode("utf-8")))
    return res


def get_vision_photo_list():
    """Get the list of pictures

    Returns:
           Dict:
           e.g::
 
                {
                    "code": 0,
                    "data": [
                                {
                                    "name": "name"
                                },
                                {
                                     "name": "name"
                                 }
                            ],
                    msg: string message
                }

    """
    visions_url = basic_url+"visions/photos/list"
    response = requests.get(url=visions_url, headers=headers)
    res = json.loads(str(response.content.decode("utf-8")))
    return res


def delete_vision_photo_sample(name: str):
    """Delete a sample picture

    Args:
        name(str):name of the sample picture to delete

    Returns:
           Dict:
           e.g::
 
                {
                    "code": 0,
                    "data": {},
                    "msg": "Success"
                }

    """
    visions_url = basic_url+"visions/photosamples"
    param = {"name": name}
    json_data = json.dumps(param)
    response = requests.delete(
        url=visions_url, data=json_data, headers=headers)
    res = json.loads(str(response.content.decode("utf-8")))
    return res


def get_vision_photo_samples():
    """Get the list of sample pictures

    Returns:
           Dict:
           e.g::
 
                {
                    "code": 0,
                    "data": [
                                {
                                    "name": "name"
                                },
                                {
                                     "name": "name"
                                 }
                            ],
                    msg: string message
                }

    """
    visions_url = basic_url+"visions/photosamples"
    response = requests.get(url=visions_url, headers=headers)
    res = json.loads(str(response.content.decode("utf-8")))
    return res


def upload_vision_photo_sample(filePath: str):
    """Upload a sample picture

    To the Sample folder by default

    Parameters
    ----------
    filePath:str
        path of the file to upload

    Returns
    -------
    Dict
        e.g::

            {
                "code": 0,
                "data": {},
                "msg": "Success"
            }

    """
    visions_url = basic_url+"visions/photosamples"
    headers = {'Authorization': 'multipart/form-data'}
    files = {'file': open(filePath, 'rb')}
    response = requests.post(url=visions_url, files=files, headers=headers)
    res = json.loads(str(response.content.decode("utf-8")))
    return res


def open_vision_stream(resolution: str = "640x480"):
    """Open the camera's network video stream

    The video can be watched in a browser; it is published over HTTP as mjpg at http://<robot IP>:8000.

    Args:
        resolution(str):video resolution, default 640x480

    Returns:
           Dict:
           e.g::
 
                {
                    "code": 0,
                    "data": {},
                    "msg": "Success"
                }

    """
    visions_url = basic_url+"visions/streams"
    param = {"resolution": resolution}
    json_data = json.dumps(param)
    response = requests.post(url=visions_url, data=json_data, headers=headers)
    res = json.loads(str(response.content.decode("utf-8")))
    return res


def close_vision_stream():
    """Close the camera's network video stream

    Returns:
           Dict:
           e.g::
 
                {
                    "code": 0,
                    "data": {},
                    "msg": "Success"
                }

    """
    visions_url = basic_url+"visions/streams"
    response = requests.delete(url=visions_url, headers=headers)
    res = json.loads(str(response.content.decode("utf-8")))
    return res


def delete_vision_tag(tag: str,mode:str = "all"):
    """Delete a tag

    Args:
        tag(str):tag name.
        mode(str):tags = remove only the tag and keep the samples; all (default) = delete the samples and the tag
    Returns:
           Dict:
           e.g::
 
                {
                    "code": 0,
                    "data": {},
                    "msg": "Success"
                }

    """
    visions_url = basic_url+"visions/tags"
    param = {"tags": tag,"mode":mode}
    json_data = json.dumps(param)
    response = requests.delete(
        url=visions_url, data=json_data, headers=headers)
    res = json.loads(str(response.content.decode("utf-8")))
    return res


def get_vision_tags():
    """Get the list of sample tags

    Returns:
           Dict:
           e.g::
 
                {
                    code (integer): Return code, 0 means success ,
                    data (list[VisionsPutTags], optional),
                    msg (string): Return message
                }
                VisionsPutTags {
                                    resources (list[string]): Vision sample's name list. ,
                                    tags (string): Vision tags.
                                }
    Examples:
           >>>  res = YanAPI.get_vision_tags()
                print(res)
                ===================
                {
                    "code": 0,
                    "data": [
                                {
                                    "resources": [
                                             "img_20191205_114745_7283.jpg",
                                             "img_20191206_023443_7058.jpg"
                                            ],
                                    "tags": "ok"
                                },
                                {
                                    "resources": [
                                                "img_20191205_114745_7283.jpg"
                                                ],
                                    "tags": "lee"
                                }
                            ],
                     "msg": "Success"
                 }
    """
    visions_url = basic_url+"visions/tags"
    response = requests.get(url=visions_url, headers=headers)
    res = json.loads(str(response.content.decode("utf-8")))
    return res


def set_vision_tag(resources: List[str], tag: str):
    """Tag existing sample pictures

    The sample pictures have to be uploaded first

    Args:
        resources(List[str]):names of the sample pictures to tag.
        tag(str):tag name

    Returns:
           Dict:
           e.g::
 
                {
                    "code": 0,
                    "data": {},
                    "msg": "Success"
                }

    """
    visions_url = basic_url+"visions/tags"
    param = {"resources": resources, "tags": tag}
    json_data = json.dumps(param)
    response = requests.put(url=visions_url, data=json_data, headers=headers)
    res = json.loads(str(response.content.decode("utf-8")))
    return res

def do_visions_visible(operation, task):
    """
	Open or close the video stream of a vision task
	Parameters
	operation (str) - operation: start or stop
	task (str) - stream of the vision task: face_recognition_remote (face recognition) / face_attribute_remote (face analysis) / color_detect_remote (colour detection) / object_recognition_remote (object recognition) / gesture_recognition_remote (gesture recognition) /apriltag_recognition_remote (AprilTag recognition)
	Return type: dict
	Returns
	{
    	code:integer  return code: 0 = OK
    	data:
        {
            url:str URL of the video stream
        }
    	msg:string  message
	}
    """
    vision_visible_url = basic_url + "visions_visible"
    param = {"operation":operation, "type":task}
    json_data = json.dumps(param)
    response = requests.put(url = vision_visible_url, data = json_data, headers=headers)
    res = json.loads(str(response.content.decode("utf-8")))
    print(res)
    if operation == 'start':
        try:
            print("url --> %s"%res['data']['url'])
        except:
            pass
    return res

def show_visions_result(operation):
    """
	Show the video stream of a vision task
	Parameters
	task (str) - stream of the vision task: face_recognition_remote (face recognition) / face_attribute_remote (face analysis) / color_detect_remote (colour detection) / object_recognition_remote (object recognition) / gesture_recognition_remote (gesture recognition) / apriltag_recognition_remote (AprilTag recognition)
	Return type: stream(mjpeg)
	Returns: a window with the video stream
    """
    global ip
    counter = 0
    #camera_list = [None, None, None]
    try:
        res = do_visions_visible('start',operation)
        if res['code'] == 20003:
            if ip != "127.0.0.1":
                port = res['data']['url'][7:][res['data']['url'][7:].find(':') + 1:]
                print("port --> %s"%port)
                url = "http://" + ip + ":" + port
                print("new url:%s"%url)
            else:
                url = res['data']['url']
        elif res['code'] == 0:
            url = res['data']['url']
        else:
            print(res['msg'])
            return
    except:
        print("Something wrong I can not open...")
        cv2.destroyAllWindows()
        cv2.waitKey(1)
        do_visions_visible('stop',operation)
        return
    camera = cv2.VideoCapture(url)
    ret = camera.isOpened()
    if not ret:
        print('Unable to accquire data')
        cv2.destroyAllWindows()
        cv2.waitKey(1)
        do_visions_visible('stop',operation)
        return
    try:
        while ret:
            ret, frame = camera.read()
            if not ret:
                print('fail to read data, ip may not correct')
                if counter > 2:
                    print('maximum 2 retry occur, exit...')
                    cv2.destroyAllWindows()
                    cv2.waitKey(1)
                    camera.release()
                    exit(0)
                else:
                    cv2.destroyAllWindows()
                    cv2.waitKey(1)
                    camera.release()
                    counter += 1
                    try:
                        res = do_visions_visible('start',operation)
                        url = res['data']['url']
                        ret = 1 # give it a try...
                    except:
                         exit(0)
                    print('new url --> %s' % url)
                    camera = cv2.VideoCapture(url)
                    continue
            else:
                counter = 0
            cv2.imshow(operation, frame)
            cv2.waitKey(1)
            if cv2.getWindowProperty(operation, cv2.WND_PROP_VISIBLE) <= 0:
                break
        cv2.destroyAllWindows()
        cv2.waitKey(1)
        do_visions_visible('stop',operation)
    except:
        print('program crash')
        cv2.destroyAllWindows()
        cv2.waitKey(1)
        do_visions_visible('stop',operation)
####Subscriptions####


def stop_subscribe_motion(url: str):
    """Unsubscribe from the motion state

    Args:
        url(str):receiving address of the subscription to stop

    Returns:
           Dict:
           e.g::
 
                {
                    "code": 0,
                    "data": {},
                    "msg": "Success"
                }

    """
    subscriptions_url = basic_url+"subscriptions/motions"
    param = {"url": url}
    json_data = json.dumps(param)
    response = requests.delete(
        url=subscriptions_url, data=json_data, headers=headers)
    res = json.loads(str(response.content.decode("utf-8")))
    return res


def start_subscribe_motion(url: str, timeout: int = 10):
    """Subscribe to the motion state

    Args:
        url(str):receiving address of the subscription
        timeout(int):subscription timeout, s. Default: 10  minimum:1 maximum:60

    Returns:
           Dict:
           e.g::
 
                {
                    "code": 0,
                    "data": {},
                    "msg": "Success"
                }

    """
    subscriptions_url = basic_url+"subscriptions/motions"
    param = {"url": url, "timeout": timeout}
    json_data = json.dumps(param)
    response = requests.post(url=subscriptions_url,
                             data=json_data, headers=headers)
    res = json.loads(str(response.content.decode("utf-8")))
    return res


def stop_subscribe_motion_gait(url: str):
    """Unsubscribe from the gait state

    Args:
        url(str):receiving address of the subscription to stop

    Returns:
           Dict:
           e.g::
 
                {
                    "code": 0,
                    "data": {},
                    "msg": "Success"
                }

    """
    subscriptions_url = basic_url+"subscriptions/motions/gait"
    param = {"url": url}
    json_data = json.dumps(param)
    response = requests.delete(
        url=subscriptions_url, data=json_data, headers=headers)
    res = json.loads(str(response.content.decode("utf-8")))
    return res


def start_subscribe_motion_gait(url: str, timeout: int = 10):
    """Subscribe to the gait state

    Args:
        url(str):receiving address of the subscription
        timeout(int):subscription timeout, s. Default: 10  minimum:1 maximum:60

    Returns:
           Dict:
           e.g::
 
                {
                    "code": 0,
                    "data": {},
                    "msg": "Success"
                }

    """
    subscriptions_url = basic_url+"subscriptions/motions/gait"
    param = {"url": url, "timeout": timeout}
    json_data = json.dumps(param)
    response = requests.post(url=subscriptions_url,
                             data=json_data, headers=headers)
    res = json.loads(str(response.content.decode("utf-8")))
    return res


def stop_subscribe_sensor(url, type, id=0, slot=0):
    """Unsubscribe from a sensor.

    Args:
        url(str):receiving address of the subscription
        type(str):sensor type (gyro, ultrasonic, environment, infrared, touch, pressure)
        id(int):minimum:1 maximum:126 sensor address, optional
        slot(int):maximum:6 sensor slot

    Returns:
           Dict:
           e.g::
 
                {
                    "code": 0,
                    "data": {},
                    "msg": "Success"
                }

    """
    subscriptions_url = basic_url+"subscriptions/sensors"
    param = {"url": url, "type": type}
    if (id != 0):
        param["id"] = id
    if (slot != 0):
        param["slot"] = slot
    json_data = json.dumps(param)
    response = requests.delete(
        url=subscriptions_url, data=json_data, headers=headers)
    res = json.loads(str(response.content.decode("utf-8")))
    return res


def start_subscribe_sensor(url: str, type: str, id=0, slot=0, timeval=100, timeout=10):
    """Subscribe to a sensor

    Args:
        url(str):receiving address of the subscription
        type(str): sensor type, one of: gyro, ultrasonic, environment, infrared, touch, pressure
        id(int): sensor address, optional minimum:1 maximum:126
        slot(int): sensor slot maximum:6
        timeval(int):minimum reporting interval, ms. minimum:100 maximum:5000
        timeout(int): maximum retry time, s. Default 10 minimum:1 maximum:60

    Returns:
           Dict:
           e.g::
 
                {
                    "code": 0,
                    "data": {},
                    "msg": "Success"
                }

    """
    subscriptions_url = basic_url+"subscriptions/sensors"
    param = {"url": url, "type": type, "timeval": timeval, "timeout": timeout}
    if (id != 0):
        param["id"] = id
    if (slot != 0):
        param["slot"] = slot
    json_data = json.dumps(param)
    response = requests.post(url=subscriptions_url,
                             data=json_data, headers=headers)
    res = json.loads(str(response.content.decode("utf-8")))
    return res


def stop_subscribe_vision(url: str, type: str):
    """Unsubscribe from a vision task

    Args:
        type(str):message type. Allowed values: face_recognition, object_recognition, gender, age, age_group, face_quantity, expression, color_detect
        url(str):receiving address of the subscription

    Returns:
           Dict:
           e.g::
 
                {
                    "code": 0,
                    "data": {},
                    "msg": "Success"
                }

    """
    subscriptions_url = basic_url+"subscriptions/visions"
    param = {"url": url, "type": type}
    json_data = json.dumps(param)
    response = requests.delete(
        url=subscriptions_url, data=json_data, headers=headers)
    res = json.loads(str(response.content.decode("utf-8")))
    return res


def start_subscribe_vision(url: str, type: str, timeout:int=10):
    """Subscribe to a vision task

    Args:
        type(str):message type. Allowed values:
        face_recognition, object_recognition, gender, age, age_group, face_quantity, expression, color_detect
        url(str): receiving address of the subscription
        timeout(int):minimum:1 maximum:60 maximum retry time, s. Default 10

    Returns:
           Dict:
           e.g::
 
                {
                    "code": 0,
                    "data": {},
                    "msg": "Success"
                }

    """
    subscriptions_url = basic_url+"subscriptions/visions"
    param = {"url": url, "type": type, "timeout": timeout}
    json_data = json.dumps(param)
    response = requests.post(url=subscriptions_url,
                             data=json_data, headers=headers)
    res = json.loads(str(response.content.decode("utf-8")))
    return res


def stop_subscribe_voice_asr(url: str):
    """Unsubscribe from the speech understanding

    Args:
        url(str):receiving address of the subscription to stop

    Returns:
           Dict:
           e.g::
 
                {
                    "code": 0,
                    "data": {},
                    "msg": "Success"
                }

    """
    subscriptions_url = basic_url+"subscriptions/voice/asr"
    param = {"url": url}
    json_data = json.dumps(param)
    response = requests.delete(
        url=subscriptions_url, data=json_data, headers=headers)
    res = json.loads(str(response.content.decode("utf-8")))
    return res


def start_subscribe_voice_asr(url: str, timeout: int = 10):
    """Subscribe to the speech understanding

    Args:
        url(str):receiving address of the subscription to stop
        timeout(int):subscription timeout, s. Default: 10 minimum:1 maximum:60

    Returns:
           Dict:
           e.g::
 
                {
                    "code": 0,
                    "data": {},
                    "msg": "Success"
                }

    """
    subscriptions_url = basic_url+"subscriptions/voice/asr"
    param = {"url": url, "timeout": timeout}
    json_data = json.dumps(param)
    response = requests.post(url=subscriptions_url,
                             data=json_data, headers=headers)
    res = json.loads(str(response.content.decode("utf-8")))
    return res


def stop_subscribe_voice_iat(url: str):
    """Unsubscribe from the dictation

    Args:
        url(str):receiving address of the subscription to stop

    Returns:
           Dict:
           e.g::
 
                {
                    "code": 0,
                    "data": {},
                    "msg": "Success"
                }

    """
    subscriptions_url = basic_url+"subscriptions/voice/iat"
    param = {"url": url}
    json_data = json.dumps(param)
    response = requests.delete(
        url=subscriptions_url, data=json_data, headers=headers)
    res = json.loads(str(response.content.decode("utf-8")))
    return res


def start_subscribe_voice_iat(url: str, timeout=10):
    """Subscribe to the dictation

    Args:
        url(str):receiving address of the subscription to stop
        timeout(int):subscription timeout, s. Default: 10 minimum:1 maximum:60

    Returns:
           Dict:
           e.g::
 
                {
                    "code": 0,
                    "data": {},
                    "msg": "Success"
                }

    """
    subscriptions_url = basic_url+"subscriptions/voice/iat"
    param = {"url": url, "timeout": timeout}
    json_data = json.dumps(param)
    response = requests.post(url=subscriptions_url,
                             data=json_data, headers=headers)
    res = json.loads(str(response.content.decode("utf-8")))
    return res


def stop_subscribe_voice_tts(url: str):
    """Unsubscribe from the speech synthesis

    Args:
        url(str):receiving address of the subscription to stop

    Returns:
           Dict:
           e.g::
 
                {
                    "code": 0,
                    "data": {},
                    "msg": "Success"
                }

    """
    subscriptions_url = basic_url+"subscriptions/voice/tts"
    param = {"url": url}
    json_data = json.dumps(param)
    response = requests.delete(
        url=subscriptions_url, data=json_data, headers=headers)
    res = json.loads(str(response.content.decode("utf-8")))
    return res


def start_subscribe_voice_tts(url: str, timeout: int = 10):
    """Subscribe to the speech synthesis

    Returns:
           Dict:
           e.g::
 
                {
                    "code": 0,
                    "data": {},
                    "msg": "Success"
                }

    """
    subscriptions_url = basic_url+"subscriptions/voice/tts"
    param = {"url": url, "timeout": timeout}
    json_data = json.dumps(param)
    response = requests.post(url=subscriptions_url,
                             data=json_data, headers=headers)
    res = json.loads(str(response.content.decode("utf-8")))
    return res


@unique
class GamepadKey(Enum):
    """Buttons of the Bluetooth gamepad

    :meta private:
    """
    L1 = "key_L1"
    L2 = "key_L2"
    R1 = "key_R1"
    R2 = "key_R2"
    A = "key_A"
    B = "key_B"
    X = "key_X"
    Y = "key_Y"
    DPAD_UP = "key_DPAD_UP"
    DPAD_DOWN = "key_DPAD_DOWN"
    DPAD_LEFT = "key_DPAD_LEFT"
    DPAD_RIGHT = "key_DPAD_RIGHT"
    DPAD_UP_LEFT = "key_DPAD_UP_LEFT"
    DPAD_UP_RIGHT = "key_DPAD_UP_RIGHT"
    DPAD_DOWN_LEFT = "key_DPAD_DOWN_LEFT"
    DPAD_DOWN_RIGHT = "key_DPAD_DOWN_RIGHT"
    L_STICK = "key_L_STICK"
    R_STICK = "key_R_STICK"
    L_STICK_UP = "key_L_STICK_UP"
    L_STICK_DOWN = "key_L_STICK_DOWN"
    L_STICK_LEFT = "key_L_STICK_LEFT"
    L_STICK_RIGHT = "key_L_STICK_RIGHT"
    R_STICK_UP = "key_R_STICK_UP"
    R_STICK_DOWN = "key_R_STICK_DOWN"
    R_STICK_LEFT = "key_R_STICK_LEFT"
    R_STICK_RIGHT = "key_R_STICK_RIGHT"
    BT = "key_BT"
    START = "key_START"
    POWER = "key_POWER"
    RESERVE = "key_RESERVE"

class GamepadKeymap():
    """Mapping between a gamepad button and a motion file

    :meta private:

    Note:
    {
      "htsName": "Stop2",
      "keyName": "key_L2",
      "longPress": false
    }
    """
    def __init__(self, keyName: GamepadKey=None, htsName=None, longPress=False):
        self.keyName = keyName.value
        self.htsName = htsName
        self.longPress = longPress

    @property
    def key_name(self):
        return self.keyName

    @property
    def hts_name(self):
        return self.htsName

    @property
    def long_press(self):
        return self.longPress


def get_gamepad_keymap():
    """Get the mapping between the gamepad buttons and the motion files
    Args:

    Returns:
           Dict:
           e.g::
 
               {
                  "code": 0,
                  "data": [
                    {
                      "htsName": "OneStepTurnLeft",
                      "keyName": "key_L1",
                      "longPress": true
                    },
                    ...
                  ],
                  "msg": "Success"
                }
    """
    voice_url = basic_url+"gamepad/keymap/get"
    response = requests.get(url=voice_url, headers=headers)
    res = json.loads(str(response.content.decode("utf-8")))
    return res


def set_gamepad_keymap(key_name: GamepadKey, hts_name: str, long_press: bool = False):
    """Set the motion of one button

      Args:
          key_name(GamepadKey): button name
          hts_name(str): motion file name
          long_press(bool): whether a long press is needed
      Returns:
             json: 
             e.g::
                  {
                      code: integer (int32) return code, 0 = OK
                      msg: string message
                   }

    """
    return set_gamepad_keymaps([GamepadKeymap(key_name, hts_name, long_press)])


def set_gamepad_keymaps(keymaps: List[GamepadKeymap]):
    """Set the motions of several buttons

      Args:
          keymaps(List[GamepadKeymap]): list of button mappings

      Returns:
             json: 
             e.g::
                  {
                      code: integer (int32) return code, 0 = OK
                      msg: string message
                   }

    """
    servos_url = basic_url + "gamepad/keymap/set"

    param = {
        "keymaps": keymaps
    }

    def default(obj):
        if isinstance(obj, GamepadKeymap):
            return obj.__dict__
        return obj

    json_data = json.dumps(param, default=default)
    # print(json_data)
    response = requests.put(url=servos_url, data=json_data, headers=headers)
    res = json.loads(str(response.content.decode("utf-8")))
    return res


def reset_gamepad_keymap(key_name: GamepadKey):
    """Reset one button to its default

      Args:
          key_name(GamepadKey): button name

      Returns:
             json: 
             e.g::
                  {
                      code: integer (int32) return code, 0 = OK
                      msg: string message
                   }

    """
    return reset_gamepad_keymaps([key_name])


def reset_gamepad_keymaps(key_name_list: List[GamepadKey] = None, reset_all: bool = False):
    """Reset several buttons, or all of them, to their defaults

      Args:
          key_name_list(List[GamepadKey]): list of button names
          reset_all(bool): whether to reset all the buttons, default False
      Returns:
             json: 
             e.g::
                  {
                      code: integer (int32) return code, 0 = OK
                      msg: string message
                   }

    """
    servos_url = basic_url + "gamepad/keymap/reset"

    if key_name_list is None:
        key_name_list = []

    param = {
        "keynames": key_name_list,
        "resetall": reset_all
    }

    def default(obj):
        if isinstance(obj, GamepadKey):
            return obj.value
        return obj

    json_data = json.dumps(param, default=default)
    # print(json_data)
    response = requests.put(url=servos_url, data=json_data, headers=headers)
    res = json.loads(str(response.content.decode("utf-8")))
    return res


async def __wait_result(timestamp, getFuc):
    while True:
        res = getFuc()
        if(timestamp == res["timestamp"]):
            status = res["status"]
            if status == "idle":
                return res
            else:
                await asyncio.sleep(1)

async def __wait_result_QR(getFuc,timeOut,checkStream = False):
    timeCount = 0
    beginTime = time.time()
    global PqrStream
    while True:
        res = getFuc()
        if checkStream and not (PqrStream is None) and not PqrStream.is_alive():
            stop_QR_code_recognition()
            return res
        nowTime = time.time()
        if timeOut > 0 and int(nowTime - beginTime)>timeOut:
            stop_QR_code_recognition()
            return res
        if("idle" == res["status"]) or len(res["data"]["contents"]) !=0:
            if not (PqrStream is None):
                PqrStream.terminate()
                PqrStream = None
            return res
        else:
            timeCount += 1
            await asyncio.sleep(1)

async def __wait_result_common(timestamp, getFuc, args=()):
    while True:
        res = getFuc(*args)
        # print(res)
        if(timestamp == res["timestamp"]):
            status = res["status"]
            if status == "idle":
                return res
            else:
                await asyncio.sleep(1)

# async def __wait_result_common2(name, start_time, getFuc):
#     while True:
#         res = getFuc()
#         print(res)
#         if res['data']['name'] == "":
#             return res
#         if res['data']['status'] == 'run' and res['data']['name'] == name:
#             if start_time is None: # music
#                 await asyncio.sleep(1)
#             else:
#                 if start_time == res['data']['timestamp']: # motion
#                     await asyncio.sleep(1)
#                 else:
#                     return res
#         else:
#             return res

async def __wait_result_music(name, start_time, getFuc):
    while True:
        res = getFuc()
        # print(res)
        if res['data']['name'] == "":
            return res
        if res['data']['status'] == 'run' and res['data']['name'] == name:
            await asyncio.sleep(1)
        else:
            return res

async def __wait_result_motion(name, start_time, getFuc):
    while True:
        res = getFuc()
        # print(res)
        if res['data']['name'] == "":
            return res
        if res['data']['status'] == 'run' and start_time == res['data']['timestamp']:
            await asyncio.sleep(1)
        else:
            return res

async def __wait_result_layer_motion(name, start_time, getFuc):
    while True:
        res = getFuc()
        # print(res)
        find = False
        for i in range(len(res["data"])):
            if res['data'][i]['name'] == str(name + ".layers"):
                if res['data'][i]['status'] == 'run' and start_time == res['data'][i]['timestamp']:
                    await asyncio.sleep(1)
                else:
                    return res
        if find == False:
            return res

async def __wait_result_by_time(time):
    await asyncio.sleep(time)

async def __wait_result_color(type, color, mode, getFuc):

    while True:
        res = getFuc()
        for item in res['data']:
            if item['type'] == type and item['color'] == color and item['mode'] == mode:
                return res
        await asyncio.sleep(1)

async def __wait_result_gait(start_time, type, getFuc):
    while True:
        res = getFuc()
        # print(res)
        if res['data']['timestamp'] == start_time:
            if type == "start": # walking
                if 0 <= res['data']['status'] <= 2:
                    await asyncio.sleep(1)
                else:
                    return res
            #else: # up
            #    if 0 <= res['status'] <= 2:
            #        await asyncio.sleep(1)
            #    else:
            #        return
        elif res['data']['timestamp'] > start_time:
            return res

def __resIsSuccess(res):
    if not isinstance(res,Dict):
        return False
    if not "code" in res:
        return False
    return (res["code"]==0)


@unique
class ChargingState(Enum):
    """Charging state of the robot

    :meta private:
    """
    Uncharged = 0
    Charging = 1


@unique
class RobotLanguage(Enum):
    """Language of the robot

    :meta private:
    """
    zh = "zh"
    en = "en"
    ko = "ko"


@unique
class RobotButtonLedColor(Enum):
    """colour of the chest button LED

    :meta private:
    """
    white = "white"
    red = "red"
    green = "green"
    blue = "blue"
    yellow = "yellow"
    purple = "purple"
    cyan = "cyan"

@unique
class RobotButtonLedMode(Enum):
    """Mode of the chest button LED (on, off, breath, blink)

    :meta private:
    """
    on = "on"
    off = "off"
    blink = "blink"
    breath = "breath"

@unique
class RobotEyeLedColor(Enum):
    """Colour of the camera LED

    :meta private:
    """
    red = "red"
    green = "green"
    blue = "blue"

@unique
class RobotEyeLedMode(Enum):
    """Mode of the camera LED (on, off, blink)

    :meta private:
    """
    on = "on"
    off = "off"
    blink = "blink"


#raise | crouch | stretch | come on | wave | bend | walk | turn around | head | bow
@unique
class RobotBuiltInMotion(Enum):
    """Built-in motions

    :meta private:
    """
    # reset
    reset = "reset"
    # raise a hand
    handsUp = "raise"
    # crouch
    crouch = "crouch"
    # provoke ("come on")
    comeOn = "come on"
    # stretch the arms
    stretch = "stretch"
    # wave
    wave = "wave"
    # bend the leg
    bend = "bend"
    # walk
    walk = "walk"
    # turn
    turnAround = "turn around"
    # turn the head
    head = "head"
    # bow
    bow = "bow"

@unique
class RobotMotionDirection(Enum):
    """Direction of the built-in motions

    :meta private:

    Note:
        For arms and legs, left or right limb; for the head or walking, direction of the movement
    """
    none = ""
    left = "left"
    right = "right"
    both = "both"
    forward = "forward"
    backward = "backward"

@unique
class RobotMotionSpeed(Enum):
    """Speed of the motions

    :meta private:
    """
    verySlow = "very slow"
    slow = "slow"
    normal = "normal"
    fast = "fast"
    veryFast = "very fast"

@unique
class RobotFaceRecognitionType(Enum):
    """Types of face recognition

    :meta private:
    """
    # the head tracks the face
    tracking = "tracking"
    # who it is
    recognition = "recognition"
    # how many
    quantity = "quantity"
    # age group
    age_group = "age_group"
    # gender
    gender = "gender"
    # age
    age = "age"
    # expression
    expression = "expression"
    # mask
    mask = "mask"
    # glasses
    glass = "glass"


@unique
class RobotJointType(Enum):
    """Joints of the robot
    
    :meta private:
    """
    # right shoulder roll joint
    No1 = "RightShoulderRoll"
    # right shoulder flex joint
    No2 = "RightShoulderFlex"
    # right elbow flex joint
    No3 = "RightElbowFlex"
    # left shoulder roll joint
    No4 = "LeftShoulderRoll"
    # left shoulder flex joint
    No5 = "LeftShoulderFlex"
    # left elbow flex joint
    No6 = "LeftElbowFlex"
    # right hip left/right joint
    No7 = "RightHipLR"
    # right hip forwards/backwards joint
    No8 = "RightHipFB"
    # right knee joint
    No9 = "RightKneeFlex"
    # right ankle forwards/backwards joint
    No10 = "RightAnkleFB"
    # right ankle left/right joint
    No11 = "RightAnkleUD"
    # left hip left/right joint
    No12 = "LeftHipLR"
    # left hip forwards/backwards joint
    No13 = "LeftHipFB"
    # left knee joint
    No14 = "LeftKneeFlex"
    # left ankle forwards/backwards joint
    No15 = "LeftAnkleFB"
    # left ankle left/right joint
    No16 = "LeftAnkleUD"
    # neck joint
    No17 = "NeckLR"


class RobotJointInfo():
    """Joint information

    :meta private:

    Note:
        ID1/2/3/4/5/6/9/10/14/15: the range of the servo is 0-180; moving beyond it is risky.
        ID7: the range of the servo is 0-120; moving beyond it is risky.
        ID8: the range of the servo is 10-180; moving beyond it is risky.
        ID11: the range of the servo is 65-180; moving beyond it is risky.
        ID12: the range of the servo is 60-180; moving beyond it is risky.
        ID13: the range of the servo is 0-170; moving beyond it is risky.
        ID16: the range of the servo is 0-115; moving beyond it is risky.
        ID17: the range of the servo is 15-165; moving beyond it is risky.
    """
    def __init__(self,jointType,angel:int):
        if isinstance(jointType,str):
            strlist = jointType.split('_')	# split the string at _ into a list
            newStrList = []
            newStr = ""
            if len(strlist)==1:
                newStr = strlist[0]
            else:
                for strItem in strlist:
                    newStrList.append(strItem.title())
                for strItem in newStrList:
                    newStr = newStr+strItem
            self.jointType = RobotJointType(newStr)
        elif isinstance(jointType,RobotJointType):
            self.jointType = jointType
        else:
            raise ValueError("jointType value error")
        self.angel = angel


# motion frame
class RobotActionFrame():
    def __init__(self,actionFrame:Dict):
        self._actionFrame = {}
        for key,value in actionFrame.items():
            jointInfo = RobotJointInfo(key,value)
            self._actionFrame[jointInfo.jointType.value] = jointInfo

    @property
    def interfaceDict(self):
        ret = {}
        for key,value in self._actionFrame.items():
            ret[key] = value.angel
        return ret

    def __getitem__(self, key):
        if not isinstance(key, str):
            return -1
        jointInfo = self._actionFrame.get(key)
        if not jointInfo:
            return -1
        return jointInfo.angel

    def addOrUpdateJointInfo(self,jointInfo:RobotJointInfo):
        self._actionFrame[jointInfo.jointType.value] = jointInfo

    def delJointInfo(self,jointType:RobotJointType):
         self._actionFrame.pop(jointType.value)

class RobotBatteryInfo():
    """Battery information

    :meta private:
    """
    def __init__(self, data=None):
        self._batteryPercentage = 0
        self._chargingState = 0
        self._voltage = 0
        if data:
            self.__dict__ = data
            self._batteryPercentage = data["percent"]
            self._chargingState = data["charging"]
            self._voltage = data["voltage"]

    @property
    def batteryPercentage(self):
        return self._batteryPercentage

    @property
    def chargingState(self):
        return self._chargingState

    @property
    def voltage(self):
        return self._voltage


class RobotVersionInfo():
    """Version information

    :meta private:
    """
    def __init__(self, data=None):
        self._coreVersion = ""
        self._servoVersion = ""
        self._sn = ""
        if data:
            self.updateWithData(data)

    def updateWithData(self,data:dict):
        if "core" in data:
            self._coreVersion = data["core"]
        if "servo" in data:
            self._servoVersion = data["servo"]
        if "sn" in data:
            self._sn = data["sn"]

    @property
    def core(self):
        return self._coreVersion

    @property
    def servo(self):
        return self._servoVersion

    @property
    def sn(self):
        return self._sn


class RobotLedInfo():
    """LED information

    :meta private:
    """
    def __init__(self, data=None):
        self._buttonLedColor = ""
        self._buttonLedMode = ""
        self._eyeLedColor = ""
        self._eyeLedMode = ""
        if not data:
            return
        for item in data:
            if item["type"] == "button":
                self._buttonLedColor = item["color"]
                self._buttonLedMode = item["mode"]
            if item["type"] == "camera":
                self._eyeLedColor = item["color"]
                self._eyeLedMode = item["mode"]
    @property
    def buttonLedColor(self):
        return self._buttonLedColor

    @property
    def buttonLedMode(self):
        return self._buttonLedMode

    @property
    def eyeLedColor(self):
        return self._eyeLedColor

    @property
    def eyeLedMode(self):
        return self._eyeLedMode

class RobotAsrResult():
    """Result of the ASR (speech recognition)

    :meta private:
    """
    def __init__(self, data=None):
        self._question = ""
        self._answer = ""
        if data:
            self._question = data["intent"]["text"]
            if 'answer' in data["intent"]:
                self._answer = data["intent"]["answer"]["text"]
            else:
                self._answer = "empty"
    @property
    def retDict(self):
        return {"question":self._question,"answer":self._answer}

    @property
    def question(self):
        return self._question

    @property
    def answer(self):
        return self._answer

class RobotVisualTaskResult():
    """Result of the vision recognition

    :meta private:
    """
    def __init__(self, data=None):
        self._name = ""
        self._color = ""
        self._age = 0
        self._age_group = ""
        self._gender = ""
        self._expression = ""
        self._quantity = 0
        self._mask = ""
        self._glass = ""
        self._gesture = ""
        if not data:
            return
        colorList = data.get("color")
        if colorList!=None and (len(colorList)>0):
            self._color = colorList[0]["name"]
        self._quantity = data.get("quantity",0)
        self._gesture = data.get("gesture","")
        recognitionItem = data.get("recognition")
        if recognitionItem:
            self._name = recognitionItem.get("name","")
        analysisItem = data.get("analysis")
        if not analysisItem:
            return
        self._age = analysisItem.get("age",0)
        self._gender = analysisItem.get("gender","")
        self._age_group = analysisItem.get("group","")
        self._expression = analysisItem.get("expression","")
        self._mask = analysisItem.get("mask","")
        self._glass = analysisItem.get("glass","")

    @property
    def color(self):
        return self._color

    @property
    def recognition(self):
        return self._name

    @property
    def name(self):
        return self._name

    @property
    def age(self):
        return self._age

    @property
    def age_group(self):
        return self._age_group

    @property
    def gender(self):
        return self._gender

    @property
    def expression(self):
        return self._expression

    @property
    def quantity(self):
        return self._quantity

    @property
    def mask(self):
        return self._mask

    @property
    def glass(self):
        return self._glass

    @property
    def gesture(self):
        return self._gesture

######## Yanshee Voice Class ##################################

class Voice(object):
    """Interface to Yanshee's speech recognition, natural language processing and TTS

    """
    def __init__(self):
        pass
    def get_robot_language(self):
        languages_url = basic_url+"devices/languages"
        response = requests.get(url=languages_url, headers=headers)
        res = json.loads(str(response.content.decode("utf-8")))
        return res
    ################ ASR #############
    def stop_voice_asr(self):
        """Stop the dictation

        Returns:
            Dict:
            e.g::
     
                    {
                        code: integer (int32) return code, 0 = OK
                        msg: string message
                    }

        """
        voice_url = basic_url+"voice/iat"
        response = requests.delete(url=voice_url, headers=headers)
        res = json.loads(str(response.content.decode("utf-8")))
        return res

    def get_voice_asr(self):
        """Get the result of the dictation

        Returns:
            Dict:
            e.g::
     
                {
                        code: integer (int32) return code, 0 = OK
                        status: string  idle = not running, run = running
                        timestamp: integer (int32) timestamp, Unix time
                        data:
                                                    {
                                Data returned by the dictation
                            }
                        msg:string message
                    }

        """
        voice_url = basic_url+"voice/iat"
        response = requests.get(url=voice_url, headers=headers)
        res = json.loads(str(response.content.decode("utf-8")))
        ret=self.get_robot_language()
        if ret["data"]["language"]=="ko" :
            return res
        res["data"] = json.loads(res["data"].strip(
            b'\x00'.decode()))
        return res

    def start_voice_asr(self,timestamp: int = 0):
        """Start the dictation

        If it is already running it has to be stopped first.

        Args:
            timestamp: integer (int32) timestamp, Unix time

        Returns:
            Dict:
            e.g::
     
                    {
                        "code": 0,
                        "data": {},
                        "msg": "Success"
                    }

        """
        voice_url = basic_url+"voice/iat"
        param = {"timestamp": timestamp}
        json_data = json.dumps(param)
        response = requests.put(url=voice_url, data=json_data, headers=headers)
        res = json.loads(str(response.content.decode("utf-8")))
        return res

    def sync_do_voice_asr_value(self):
        """Run the dictation once and return the result (convenience method).

        Returns:
            str:recognised text

        """
        timestamp = int(time.time())
        successed = self.start_voice_asr(timestamp=timestamp)
        if not successed:
            return ""
        coroutine = self.__wait_result(timestamp,self.get_voice_asr)
        loop = asyncio.get_event_loop()
        task = loop.create_task(coroutine)
        loop.run_until_complete(task)
        res = task.result()
        if not self.__resIsSuccess(res):
            logging.error("error code = %d msg = %s",res.get("code",-1),res.get("msg",""))
            return ""
        ret=self.get_robot_language()
        if ret["data"]["language"]=="ko" :
            return res["data"].strip()
        words = res["data"].get("text")
        if not words:
            return ""
        words = words.get("ws")
        if not words:
            return ""
        result = ""
        for word in words:
            result += word['cw'][0]['w']
        return result

    def sync_do_voice_asr(self):
        """Run the dictation once and return the result.

        Returns:
            Dict:
            e.g::
     
                    {
                        code: integer (int32) return code, 0 = OK
                        status:string idle = not running, run = running
                        timestamp:integer (int32) timestamp, Unix time
                        data:
                           {
                                Data returned by the dictation
                            }
                        msg: string message
                }

        """
        timestamp = int(time.time())
        res = self.start_voice_asr(timestamp=timestamp)
        if res['code'] != 0:
            logging.error("do voice iat failed error code = %d msg = %s",res.get("code",-1),res.get("msg","unknow error"))
            return res
        coroutine = self.__wait_result(timestamp, self.get_voice_asr)
        loop = asyncio.get_event_loop()
        task = loop.create_task(coroutine)
        loop.run_until_complete(task)
        #result = asyncio.run(coroutine)
        return task.result()

    ################ ASR Offline #############
    def delete_voice_asr_offline_syntax(self,grammar: str):
        """Delete the whole configuration of an offline grammar

        The names of the offline grammars can be listed first. The system's default one is called "defaut" and cannot be added, deleted or changed through the API

        Args:
            grammar: name of the grammar to delete.

        Returns:
            Dict:
            e.g::
     
                    {
                        code: integer (int32) return code, 0 = OK
                        msg: string message
                    }

        """
        voice_url = basic_url+"voice/asr/offlinesyntax"
        param = {"grammar": grammar}
        json_data = json.dumps(param)
        response = requests.delete(url=voice_url, data=json_data, headers=headers)
        res = json.loads(str(response.content.decode("utf-8")))
        return res

    def get_voice_asr_offline_syntax(self,grammar: str):
        """Get the whole configuration of a grammar

        Args:
            grammar(str):name of the grammar.

        Returns:
            Dict:
            e.g::
     
                    {
                        grammar:string grammar name, letters only
                        slot:
                            [
                                Slot declaration, letters or digits. Operators and keywords must be half-width characters; full-width ones are not supported.
                                                            {
                                    name:string slot name
                                }
                            ]
                        start:string     start rule, letters or digits. Operators and keywords must be half-width characters; full-width ones are not supported.
                        startinfo:string details of the start rule
                        rule:
                            [
                                All the rules of the offline grammar
                                                            {
                                    name: string rule name
                                    value:string rule content
                                }
                            ]
                    }
        Examples:
            >>>  res = YanAPI.get_voice_asr_offline_syntax('LocalCmd')
                print(res)
                =======================================================
                {
                    "grammar": "LocalCmd",
                    "rule": [
                                {
                                    "name": "ok",
                                    "value": "I want|I need|please|help me|I would like|please help me"
                                }
                            ],
                    "slot": [
                                {
                                    "name": "ok"
                                }
                            ],
                    "start": "LocalCmdStart",
                    "startinfo": "<ok>"
                }

        """
        voice_url = basic_url+"voice/asr/offlinesyntax"
        params = {"body": grammar}
        response = requests.get(url=voice_url, headers=headers, params=params)
        res = json.loads(str(response.content.decode("utf-8")))
        return res

    def create_voice_asr_offline_syntax(self,object: Dict):
        """Create the configuration of a new offline grammar

        Args:
            object:dict that follows the grammar rules.

        Examples:
            e.g:
        >>> {
                "grammar": "LocalCmd",
                "rule": [
                            {
                                "name": "ok",
                                "value": "I want|I need|please|help me|I would like|please help me"
                            }，
                            {
                                "name": "hello",
                                "value": "are you there|welcome"
                            }
                        ],
                "slot": [
                            {
                                "name": "ok"
                            }，
                            {
                                "name": "hello"
                            }
                        ],
                "start": "LocalCmdStart",
                "startinfo": "<ok>|<hello>"
            }

        Returns:
            Dict:
            e.g::
     
                    {
                        "code": 0,
                        "data": {},
                        "msg": "Success"
                    }

        """
        voice_url = basic_url+"voice/asr/offlinesyntax"
        param = object
        json_data = json.dumps(param)
        response = requests.post(url=voice_url, data=json_data, headers=headers)
        res = json.loads(str(response.content.decode("utf-8")))
        return res

    def update_voice_asr_offline_syntax(self,object: Dict):
        """Change the command words of a grammar and their return values

        Can be used to configure or add offline command words

        Args:
            object(Dict):dict that follows the grammar rules (its grammar name is the existing one to change)

        Examples:

            >>>  {
                    "grammar": "LocalCmd",
                    "rule": [
                                {
                                    "name": "ok",
                                    "value": "I want|I need|please|help me|I would like|please help me"
                                }，
                                {
                                    "name": "hello",
                                    "value": "are you there|welcome"
                                }
                            ],
                    "slot": [
                                {
                                    "name": "ok"
                                }，
                                {
                                    "name": "hello"
                                }
                            ],
                    "start": "LocalCmdStart",
                    "startinfo": "<ok>|<hello>"
                }

        Returns:
            Dict:
            e.g::
     
                    {
                        "code": 0,
                        "data": {},
                        "msg": "Success"
                    }

        """
        voice_url = basic_url+"voice/asr/offlinesyntax"
        param = object
        json_data = json.dumps(param)
        response = requests.put(url=voice_url, data=json_data, headers=headers)
        res = json.loads(str(response.content.decode("utf-8")))
        return res

    def get_voice_asr_offline_syntax_grammars(self):
        """Get the names of all the offline grammars

        Note:
            The system's default one is called "defaut" and cannot be added, deleted or changed through the API.

        Returns:
            Dict:
            e.g::
     
                    {
                        "grammar": [
                                        {
                                            "name": "default"
                                        },
                                        {
                                            "name": String offline grammar name
                                        }
                                    ]
                    }

        """
        voice_url = basic_url+"voice/asr/offlinesyntax/grammars"
        response = requests.get(url=voice_url, headers=headers)
        res = json.loads(str(response.content.decode("utf-8")))
        return res

    ################ NLP #############
    def stop_voice_nlp(self):
        """Stop the speech recognition service

        Returns:
            Dict:
            e.g::
     
                    {
                        "code": 0,
                        "data": {},
                        "msg": "Success"
                    }

        """
        voice_url = basic_url+"voice/asr"
        response = requests.delete(url=voice_url, headers=headers)
        res = json.loads(str(response.content.decode("utf-8")))
        return res

    def get_voice_nlp_state(self):
        """Get the state of the speech understanding

        Returns:
            Dict:
            e.g::
     
                    {
                        code: 0,
                        status:string  idle = not running, run = running
                        timestamp:integer (int32) timestamp, Unix time
                        data:
                                                    {
                                Data returned by the speech service
                            }
                        msg: string message
                    }

        """
        voice_url = basic_url+"voice/asr"
        response = requests.get(url=voice_url, headers=headers)
        res = json.loads(str(response.content.decode("utf-8")))
        ret=self.get_robot_language()
        if ret["data"]["language"]=="ko" :
            return res
        dataStr = res["data"].strip(b'\x00'.decode())
        res["data"] = json.loads(dataStr)
        return res

    def start_voice_nlp(self,continues=False, timestamp=0):
        """Start the speech understanding

        If it is already running (single or continuous) it has to be stopped first.

        Args:
            continues:boolean whether to recognise continuously, default false
            timestamp:integer (int32) timestamp, Unix time

        Returns:
            Dict:
            e.g::
     
                    {
                        "code": 0,
                        "data": {},
                        "msg": "Success"
                    }

        """
        voice_url = basic_url+"voice/asr"
        param = {"continues": continues, "timestamp": timestamp}
        json_data = json.dumps(param)
        response = requests.put(url=voice_url, data=json_data, headers=headers)
        res = json.loads(str(response.content.decode("utf-8")))
        return res

    def sync_do_voice_nlp_value(self):
        """Run the speech understanding once and return the result (convenience method)

        Returns:
            Dict:
            e.g::

                {
                    question:""# recognised text
                    answer:""  # answer
                }

        """
        timestamp = int(time.time())
        self.start_voice_nlp(timestamp=timestamp)
        coroutine = self.__wait_result(timestamp,self.get_voice_nlp_state)
        loop = asyncio.get_event_loop()
        tasks = loop.create_task(coroutine)
        loop.run_until_complete(tasks)
        res = tasks.result()
        if  not self.__resIsSuccess(res):
            logging.error("error code = %d msg = %s",res.get("code",-1),res.get("msg",""))
            return None
        ret=self.get_robot_language()
        if ret["data"]["language"]=="ko" :
            return res["data"]
        return RobotAsrResult(res["data"]).retDict

    def sync_do_voice_nlp(self):
        """Run the speech understanding once and return the result

        Returns:
            Dict:
            e.g::
     
                    {
                        code: integer (int32) return code, 0 = OK
                        status:string idle = not running, run = running
                        timestamp:integer (int32) timestamp, Unix time
                        data:
                            {
                                Data returned by the speech understanding
                            }
                        msg: string message
                    }

        """
        timestamp = int(time.time())
        self.start_voice_nlp(timestamp=timestamp)
        coroutine = self.__wait_result(timestamp, self.get_voice_nlp_state)
        # result = asyncio.run(coroutine)

        loop = asyncio.get_event_loop()
        tasks = loop.create_task(coroutine)
        loop.run_until_complete(tasks)
        return tasks.result()

    ################ TTS #############
    def stop_voice_tts(self):
        """Stop the speech synthesis

        Returns:
            Dict:
            e.g::
     
                    {
                        "code": 0,
                        "data": {},
                        "msg": "Success"
                    }

        """
        voice_url = basic_url+"voice/tts"
        response = requests.delete(url=voice_url, headers=headers)
        res = json.loads(str(response.content.decode("utf-8")))
        return res

    def get_voice_tts_state(self,timestamp: int = None):
        """Get the state of a given task or of the current one

        With a timestamp, the state of that task; without it, the current one.

        Args:
            timestamp(int64): timestamp

        Returns:
            Dict:
            e.g::
     
                    {
                        code: integer (int32) return code, 0 = OK
                        status: string
                        For speech synthesis: idle = no such task, run = playing, build = being synthesised, wait = queued
                        timestamp: integer (int32) timestamp, Unix time
                        data:
                             {
                                Data returned by the speech service
                            }
                        msg:string message
                    }

        """
        voice_url = basic_url+"voice/tts"
        response = requests.get(url=voice_url, headers=headers)
        if timestamp != None:
            params = {'timestamp': timestamp}
            response = requests.get(url=voice_url, headers=headers, params=params)
        res = json.loads(str(response.content.decode("utf-8")))
        res["data"] = json.loads(
            str(res["data"].strip(b'\x00'.decode())))
        return res

    def start_voice_tts(self,tts: str = "", interrupt: bool = True, timestamp: int = 0):
        """Start a speech synthesis task

        Synthesises the text and plays it. New tasks are accepted while another one is running.

        Args:
            tts(str):text to synthesise
            interrupt(bool):whether it can be interrupted, default True
            timestamp(int): timestamp, Unix time

        Returns:
            Dict:
            e.g::
     
                    {
                        "code": 0,
                        "data": {},
                        "msg": "Success"
                    }

        """
        voice_url = basic_url+"voice/tts"
        param = {"tts": tts, "interrupt": interrupt, "timestamp": timestamp}
        json_data = json.dumps(param)
        response = requests.put(url=voice_url, data=json_data, headers=headers)
        res = json.loads(str(response.content.decode("utf-8")))
        return res

    def sync_do_tts(self,tts: str = "", interrupt: bool = True):
        """Run a speech synthesis task and return when it finishes

        Args:
            tts(str):text to synthesise
            interrupt(bool):whether it can be interrupted, default True

        Returns:
            Dict:
            e.g::
     
                    {
                        code: integer (int32) return code, 0 = OK
                        status: string
                        For speech synthesis: idle = no such task, run = playing, build = being synthesised, wait = queued
                        timestamp: integer (int32) timestamp, Unix time
                        data:
                            {
                                Data returned by the speech service
                            }
                        msg:string message
                    }

        """
        t = int(time.time())
        res = self.start_voice_tts(tts = tts, interrupt = interrupt, timestamp = t)
        if res['code'] != 0:
            logging.error("do tts failed error code = %d msg = %s",res.get("code",-1),res.get("msg","unknow error"))
            return res
        coroutine = self.__wait_result_common(timestamp=t, getFuc=self.get_voice_tts_state, args=(t,))
        loop = asyncio.get_event_loop()
        tasks = loop.create_task(coroutine)
        loop.run_until_complete(tasks)
        # Success Example
        return tasks.result()

    async def __wait_result(self,timestamp, getFuc):
        while True:
            res = getFuc()
            if(timestamp == res["timestamp"]):
                status = res["status"]
                if status == "idle":
                    return res
                else:
                    await asyncio.sleep(1)

    async def __wait_result_common(self,timestamp, getFuc, args=()):
        while True:
            res = getFuc(*args)
            # print(res)
            if(timestamp == res["timestamp"]):
                status = res["status"]
                if status == "idle":
                    return res
                else:
                    await asyncio.sleep(1)

    def __resIsSuccess(self,res):
        if not isinstance(res,Dict):
            return False
        if not "code" in res:
            return False
        return (res["code"]==0)

######## Yanshee control uKit2.0 API ##################################

class ukit_controller:
    """Interface to control uKit 2.0 from Yanshee

    """

    send_ip = "255.255.255.255"
    recv_ip = "0.0.0.0"
    port = 25880
    buffsize = 1024
    udp_send_socket = socket(AF_INET, SOCK_DGRAM)
    udp_send_socket.setsockopt(SOL_SOCKET, SO_BROADCAST, 1)
    udp_recv_socket = socket(AF_INET, SOCK_DGRAM)
    udp_recv_socket.setsockopt(SOL_SOCKET, SO_BROADCAST, 1)

    def __init__(self):
        self.send_addr = (self.send_ip,self.port)
        self.recv_addr = (self.recv_ip,self.port)

    def __auto_find_broadcast_ip(self):
        ipstr = '([0-9]{1,3}\.){3}[0-9]{1,3}'
        ipconfig_process = subprocess.Popen("ifconfig", stdout=subprocess.PIPE)
        output = (ipconfig_process.stdout.read())
        broad_pattern = re.compile('(broadcast %s)' % ipstr)
        pattern = re.compile(ipstr)
        broadlist = []
        for broadaddr in broad_pattern.finditer(str(output)):
            broad = pattern.search(broadaddr.group())
            broadlist.append(broad.group())
        return broadlist

    def creat_channel_to_ukit(self,port = 0):
        """Set the uKit port of the UDP broadcast channel

        Args:
            port(int):broadcast listening port of the uKit 2.0, 0-100, default 0; they are the real ports 25880-25979

        """
        port = port + 25880
        if(port > 25979)or(port < 25880):
            print("PORT is out of rang for 0~100")
            return 0
        self.port = port
        ip_list = self.__auto_find_broadcast_ip()
        if len(ip_list) > 0:
            self.send_ip = ip_list[0]
        self.send_addr = (self.send_ip,self.port)
        self.recv_addr = (self.recv_ip,self.port)
        self.udp_recv_socket.bind(self.recv_addr)

    def set_broadcast_ip(self,ip):
        """Set the UDP broadcast address

        Args:
            ip(str):broadcast address of the robot

        """
        self.send_ip = ip

    def set_recv_ip(self,ip):
        """Set the UDP broadcast receiving address

        Args:
            ip(str):broadcast receiving address of the robot

        """
        self.recv_ip = ip

    def send_msg_to_ukit(self,msg):
        """Send a UDP broadcast message to the uKit 2.0

        Args:
            msg(str):content of the message for the uKit 2.0

        """
        print("send_msg_to_ukit: " + msg)
        ip_list = self.__auto_find_broadcast_ip()
        if len(ip_list) > 0:
            self.send_ip = ip_list[0]
        self.send_addr = (self.send_ip,self.port)
        data_msg = lib_send.lib_send_data_to_uKit(msg)
        print("send_data_to_ukit: " + data_msg)
        # send every hexadecimal value to the uKit as separate bytes
        self.udp_send_socket.sendto(bytes.fromhex(data_msg), self.send_addr)

    def get_msg_from_ukit(self):
        """Receive a UDP broadcast message

        Returns:
            recv_msg(str):content of the message received

        """
        data, addr = self.udp_recv_socket.recvfrom(self.buffsize)
        # parse the data frame received
        recv_msg = lib_send.lib_get_msg_from_uKit(data.hex())
        return recv_msg
    def close_channel_to_ukit(self):
        """Close the UDP broadcast channel

        """
        self.udp_send_socket.close()
        self.udp_recv_socket.close()


#if __name__ == '__main__':
    #color = "OrAnge"
    #detect_color = color.lower()
    #flag = False
    #try:
    #    res = do_control_vision_once(option="color", type="color_detect")
    #    print(res)
    #    for item in res['data']['color']:
    #        if item['name'] == detect_color:
    #            flag = True
    #            break
    #except:
    #    flag = False
    #return flag
    #print(flag)#if __name__ == '__main__':
    #color = "OrAnge"
    #detect_color = color.lower()
    #flag = False
    #try:
    #    res = do_control_vision_once(option="color", type="color_detect")
    #    print(res)
    #    for item in res['data']['color']:
    #        if item['name'] == detect_color:
    #            flag = True
    #            break
    #except:
    #    flag = False
    #return flag
    #print(flag)
    #touched = 0
    #try:
    #    res = get_sensors_touch(33)
    #    print(res)
    #    for item in res['data']['touch']:
            # We need our id to be identical
    #        if item['id'] == 33:
    #            touched = item['value']
    #            break
    #except:
    #    touched = 0
    #print(touched)
    #result = False
    #hear = ""
    #test = "hello"
    #try:
        # In Blockly we only grab first one, although our API support all slots
        #do_motion_gait_once(speed_v=3, speed_h=0, period=2, wave=False, steps=10)
        #print(res)
        #if res is not None:
        #    for ws in res['data']['text']['ws']:
        #        print(ws)
        #        for cw in ws['cw']:
        #            print(cw)
        #            hear = hear + cw['w']
        #    print(hear)
        #if hear == test:
        #    result = True
    #except:
        #result = False
        #print('bad program')
    #print(result)
    #print(res)
    #return result
    #touched = 0
    #try:
    #    res = get_sensors_touch(33)
    #    print(res)
    #    for item in res['data']['touch']:
            # We need our id to be identical
    #        if item['id'] == 33:
    #            touched = item['value']
    #            break
    #except:
    #    touched = 0
    #print(touched)
    #result = False
    #hear = ""
    #test = "hello"
    #try:
        # In Blockly we only grab first one, although our API support all slots
        #do_motion_gait_once(speed_v=3, speed_h=0, period=2, wave=False, steps=10)
        #print(res)
        #if res is not None:
        #    for ws in res['data']['text']['ws']:
        #        print(ws)
        #        for cw in ws['cw']:
        #            print(cw)
        #            hear = hear + cw['w']
        #    print(hear)
        #if hear == test:
        #    result = True
    #except:
        #result = False
        #print('bad program')
    #print(result)
    #print(res)
    #return result

