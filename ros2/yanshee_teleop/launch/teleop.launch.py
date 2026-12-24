"""Xbox controller -> Yanshee: joy_node + teleop_twist_joy + gamepad_arms + yanshee_driver.

  ros2 launch yanshee_teleop teleop.launch.py [robot_ip:=192.168.1.62] [dry_run:=true]
"""
import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import EnvironmentVariable, LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


def generate_launch_description():
    params = os.path.join(get_package_share_directory("yanshee_teleop"), "config", "xbox.yaml")
    root = {"yanshee_root": ParameterValue(LaunchConfiguration("yanshee_root"), value_type=str)}
    return LaunchDescription([
        DeclareLaunchArgument("robot_ip", default_value="192.168.1.62"),
        DeclareLaunchArgument("dry_run", default_value="false", description="log the commands, do not move the robot"),
        DeclareLaunchArgument("joy_dev", default_value="0", description="joystick index (/dev/input/jsN)"),
        DeclareLaunchArgument("yanshee_root", description="path of the cloned repository",
                              default_value=EnvironmentVariable("YANSHEE_ROOT", default_value="~/Yanshee")),
        Node(package="joy", executable="joy_node", name="joy_node",
             parameters=[params, {"device_id": LaunchConfiguration("joy_dev")}]),
        Node(package="teleop_twist_joy", executable="teleop_node", name="teleop_twist_joy_node",
             parameters=[params]),
        Node(package="yanshee_teleop", executable="gamepad_arms", name="gamepad_arms", output="screen",
             parameters=[params, root]),
        Node(package="yanshee_teleop", executable="driver", name="yanshee_driver", output="screen",
             parameters=[params, root, {
                 "robot_ip": ParameterValue(LaunchConfiguration("robot_ip"), value_type=str),
                 "dry_run": ParameterValue(LaunchConfiguration("dry_run"), value_type=bool)}]),
    ])
