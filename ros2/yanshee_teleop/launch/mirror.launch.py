"""Camera -> Yanshee arms: arm_mirror (MediaPipe, in the project's venv) + yanshee_driver.

  ros2 launch yanshee_teleop mirror.launch.py source:=0 [robot_ip:=192.168.1.62] [dry_run:=true]

With driver:=false only the camera node is started, to use it together with teleop.launch.py.
"""
import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, ExecuteProcess, Shutdown
from launch.conditions import IfCondition
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


def generate_launch_description():
    params = os.path.join(get_package_share_directory("yanshee_teleop"), "config", "xbox.yaml")
    root = os.path.expanduser(os.environ.get("YANSHEE_ROOT", "~/Yanshee"))
    return LaunchDescription([
        DeclareLaunchArgument("robot_ip", default_value="192.168.1.62"),
        DeclareLaunchArgument("dry_run", default_value="false", description="log the commands, do not move the robot"),
        DeclareLaunchArgument("driver", default_value="true", description="also start yanshee_driver"),
        DeclareLaunchArgument("source", default_value="0", description="camera index, video file or URL"),
        DeclareLaunchArgument("python", default_value=os.path.join(root, "venv", "bin", "python"),
                              description="Python that has MediaPipe installed"),
        Node(package="yanshee_teleop", executable="driver", name="yanshee_driver", output="screen",
             condition=IfCondition(LaunchConfiguration("driver")),
             parameters=[params, {
                 "yanshee_root": root,
                 "robot_ip": ParameterValue(LaunchConfiguration("robot_ip"), value_type=str),
                 "dry_run": ParameterValue(LaunchConfiguration("dry_run"), value_type=bool)}]),
        # Quitting from the video window (q) stops the driver as well
        ExecuteProcess(cmd=[LaunchConfiguration("python"), "-m", "yanshee_teleop.arm_mirror",
                            "--source", LaunchConfiguration("source"), "--vis"],
                       output="screen", on_exit=Shutdown()),
    ])
