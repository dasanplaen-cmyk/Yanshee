"""Camera mirror (src/mirror.py) as a ROS 2 node: the arm commands go to the driver, not to YanAPI.

  joint_states (from the driver) -> starting angles; arm_command -> driver; ~/rest of the driver on exit

It takes the same options as mirror.py. MediaPipe is not in the system Python, so it runs with the
project's virtual environment (mirror.launch.py takes care of it):
  venv/bin/python -m yanshee_teleop.arm_mirror --source 0 --vis
"""
import math
import sys
import threading

import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.utilities import remove_ros_args
from sensor_msgs.msg import JointState
from std_srvs.srv import Trigger

from yanshee_teleop.project import default_root, import_from_src

HOME_DEG = 90.0


class RosRobot(Node):
    """Same interface as robot.DryRunRobot, on top of the driver's topics."""

    def __init__(self, stream=None):
        """stream: a robot.YanAPIRobot used ONLY to open and close the robot's camera."""
        super().__init__("arm_mirror")
        self.stream = stream
        self.angles = {}
        self.pub = self.create_publisher(JointState, "arm_command", 10)
        self.create_subscription(JointState, "joint_states", self.on_state, 10)
        self.rest_client = self.create_client(Trigger, "yanshee_driver/rest")

    def on_state(self, msg):
        self.angles = {n: math.degrees(p) + HOME_DEG for n, p in zip(msg.name, msg.position)}

    def open_stream(self, resolution):
        self.stream.open_stream(resolution)

    def close_stream(self):
        self.stream.close_stream()

    def get_angles(self, names):
        return {n: self.angles[n] for n in names if n in self.angles}

    def set_angles(self, angles, runtime_ms):
        """runtime_ms is not used: the driver limits the speed (arm_speed)."""
        if self.pub.get_subscription_count() == 0:
            return {"code": "no_driver", "msg": "nobody is listening to arm_command: is the driver running?"}
        msg = JointState(name=list(angles), position=[math.radians(a - HOME_DEG) for a in angles.values()])
        msg.header.stamp = self.get_clock().now().to_msg()
        self.pub.publish(msg)
        return {"code": 0, "data": {}, "msg": "published"}

    def rest(self):
        if not self.rest_client.service_is_ready():
            raise RuntimeError("the driver is not running")
        done = threading.Event()
        self.rest_client.call_async(Trigger.Request()).add_done_callback(lambda _: done.set())
        if not done.wait(3.0):
            raise TimeoutError("no answer from the driver. If it is closing too (Ctrl+C), it does it itself")


def spin(node):
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass


def main():
    mirror = import_from_src(default_root(), "mirror")
    args = mirror.parse_args(remove_ros_args(sys.argv)[1:])
    if args.dry_run or args.music:
        sys.exit("--dry-run and --music are not available here: use the driver's dry_run, or src/mirror.py")
    # Without rclpy's signal handlers: Ctrl+C must reach mirror.run, which needs ROS to say goodbye
    rclpy.init(signal_handler_options=rclpy.SignalHandlerOptions.NO)
    robot = RosRobot(stream=mirror.YanAPIRobot(args.ip) if args.source is None else None)
    spinner = threading.Thread(target=spin, args=(robot,), daemon=True)
    spinner.start()
    try:
        mirror.run(args, robot)
    finally:
        rclpy.try_shutdown()
        spinner.join(timeout=2.0)


if __name__ == "__main__":
    main()
