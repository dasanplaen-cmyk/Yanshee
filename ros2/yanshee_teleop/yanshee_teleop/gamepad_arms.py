"""Xbox controller -> arms: while LB is held, the sticks and triggers pose the arms (see ArmMapper).

  joy (sensor_msgs/Joy) -> arm_command (sensor_msgs/JointState, rad from the T-pose)

Releasing LB leaves the arms where they are. The driver ignores arm commands while walking and after
an emergency stop.
"""
import math

import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from sensor_msgs.msg import JointState, Joy

from yanshee_teleop.gamepad import BTN_LB, ArmMapper
from yanshee_teleop.project import default_root, import_from_src


class GamepadArms(Node):
    def __init__(self):
        super().__init__("gamepad_arms")
        root = self.declare_parameter("yanshee_root", "").value or default_root()
        self.enable_button = self.declare_parameter("enable_button", BTN_LB).value
        self.mapper = ArmMapper(import_from_src(root, "config").CALIB,
                                self.declare_parameter("shoulder_range", 80.0).value,
                                self.declare_parameter("elbow_range", 90.0).value)
        self.pub = self.create_publisher(JointState, "arm_command", 10)
        self.create_subscription(Joy, "joy", self.on_joy, 10)

    def on_joy(self, msg):
        offsets = self.mapper.update(msg.axes)  # always, to know whether the triggers were touched
        if len(msg.buttons) <= self.enable_button or not msg.buttons[self.enable_button]:
            return
        out = JointState(name=list(offsets), position=[math.radians(d) for d in offsets.values()])
        out.header.stamp = self.get_clock().now().to_msg()
        self.pub.publish(out)


def main():
    rclpy.init()
    node = GamepadArms()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == "__main__":
    main()
