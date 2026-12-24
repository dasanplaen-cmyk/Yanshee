"""ROS 2 driver of the Yanshee.

Subscribed topics:
  cmd_vel      geometry_msgs/Twist     walking gait (YanAPI.control_motion_gait)
  joy          sensor_msgs/Joy         buttons: built-in motions, emergency stop, rest pose
  arm_command  sensor_msgs/JointState  arm servos by name (YanAPI names), rad, 0 = servo at 90 deg
Published topics:
  joint_states   sensor_msgs/JointState   measured arm angles, same convention
  battery_state  sensor_msgs/BatteryState
Services (std_srvs/Trigger):
  ~/emergency_stop   gait off, motions stopped, rest pose; everything stays blocked until ~/rest
  ~/rest             unblock and go to the rest pose

The gait API takes integer speeds in [-5, 5] forwards/backwards (speed_v) and sideways (speed_h). It
has no turn rate, so angular.z is mapped to a sidestep and turning is done with the built-in "turn
around" motion on the D-pad.
"""
import math

import rclpy
from geometry_msgs.msg import Twist
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from sensor_msgs.msg import BatteryState, JointState, Joy
from std_srvs.srv import Trigger

from yanshee_teleop.gamepad import BTN_A, BTN_B, BTN_BACK, BTN_START, BTN_Y, ButtonEdges, DpadEdge
from yanshee_teleop.project import default_root, import_from_src
from yanshee_teleop.robot_worker import ARM_SERVOS, DryRunApi, RobotWorker

HOME_DEG = 90.0  # servo angle of the T-pose, 0 rad in the ROS topics
MOTION_BUTTONS = {BTN_A: ("wave", "both"), BTN_B: ("bow", ""), BTN_Y: ("raise", "both")}


def quantise(value, full_scale, max_speed, invert=False):
    """Velocity -> integer gait speed in [-max_speed, max_speed]."""
    if not math.isfinite(value) or full_scale <= 0:
        return 0
    speed = round(max(-1.0, min(1.0, value / full_scale)) * max_speed)
    return -speed if invert else speed


class YansheeDriver(Node):
    def __init__(self):
        super().__init__("yanshee_driver")

        def param(name, default):
            return self.declare_parameter(name, default).value
        robot_ip = param("robot_ip", "192.168.1.62")
        dry_run = param("dry_run", False)
        root = param("yanshee_root", "") or default_root()
        http_timeout = param("http_timeout", 2.0)
        self.linear_full_scale = param("linear_full_scale", 1.5)    # linear.x that means full speed
        self.angular_full_scale = param("angular_full_scale", 1.0)  # angular.z that means full sidestep
        self.max_speed = max(0, min(5, param("max_speed", 5)))      # cap on the gait speeds (API: 5)
        self.invert_v = param("invert_v", False)
        self.invert_h = param("invert_h", False)

        calib = import_from_src(root, "config").CALIB
        log = self.get_logger()
        api = DryRunApi(log) if dry_run else \
            import_from_src(root, "yanapi_loader").load_yanapi(robot_ip, http_timeout)

        self.state_pub = self.create_publisher(JointState, "joint_states", 10)
        self.battery_pub = self.create_publisher(BatteryState, "battery_state", 10)
        self.worker = RobotWorker(
            api, log,
            arm_limits={n: (calib[n]["min"], calib[n]["max"]) for n in ARM_SERVOS},
            rate_hz=param("rate_hz", 5.0),               # max command cycles per second
            cmd_timeout=param("cmd_timeout", 0.5),       # no cmd_vel for this long -> stop walking
            gait_period=param("gait_period", 1),         # control_motion_gait `period` (1-5)
            gait_steps=param("gait_steps", 0),           # 0 = no limit
            gait_refresh=param("gait_refresh", 1.0),     # with gait_steps: repeat the command this often
            motion_speed=param("motion_speed", "normal"),
            arm_speed=param("arm_speed", 120.0),         # deg/s
            state_period=param("state_period", 1.0),     # joint_states period, s (0 = off)
            battery_period=param("battery_period", 30.0),
            on_state=self.publish_state, on_battery=self.publish_battery)

        self.buttons, self.dpad = ButtonEdges(), DpadEdge()
        self.create_subscription(Twist, "cmd_vel", self.on_cmd_vel, 10)
        self.create_subscription(Joy, "joy", self.on_joy, 10)
        self.create_subscription(JointState, "arm_command", self.on_arm_command, 10)
        self.create_service(Trigger, "~/emergency_stop", self.on_stop_service)
        self.create_service(Trigger, "~/rest", self.on_rest_service)
        self.worker.start()
        log.info(f"Yanshee at {robot_ip}{' (dry-run)' if dry_run else ''}")

    # ---------- commands ----------

    def on_cmd_vel(self, msg):
        v = quantise(msg.linear.x, self.linear_full_scale, self.max_speed, self.invert_v)
        # The gait API has no turn rate: yaw from the stick (and linear.y, if any) becomes a sidestep
        h = quantise(msg.angular.z + msg.linear.y, self.angular_full_scale, self.max_speed, self.invert_h)
        self.worker.set_velocity(v, h)

    def on_arm_command(self, msg):
        self.worker.command_arms({n: math.degrees(p) + HOME_DEG for n, p in zip(msg.name, msg.position)})

    def on_joy(self, msg):
        pressed = self.buttons.update(msg.buttons)
        turn = self.dpad.update(msg.axes)
        if BTN_BACK in pressed:
            self.emergency_stop()
            return
        if BTN_START in pressed:
            self.rest()
        for button, motion in MOTION_BUTTONS.items():
            if button in pressed:
                self.worker.play_motion(*motion)
        if turn:
            self.worker.play_motion("turn around", turn)

    def emergency_stop(self):
        self.get_logger().warning("EMERGENCY STOP: blocked until Start (or ~/rest)")
        self.worker.emergency_stop()

    def rest(self):
        if self.worker.clear_stop():
            self.get_logger().info("emergency stop cleared")
        self.worker.play_motion("reset")

    def on_stop_service(self, request, response):
        self.emergency_stop()
        response.success, response.message = True, "stop requested"
        return response

    def on_rest_service(self, request, response):
        self.rest()
        response.success, response.message = True, "rest pose requested"
        return response

    # ---------- readings (called from the worker thread) ----------

    def publish_state(self, angles):
        msg = JointState(name=list(angles), position=[math.radians(a - HOME_DEG) for a in angles.values()])
        msg.header.stamp = self.get_clock().now().to_msg()
        self.state_pub.publish(msg)

    def publish_battery(self, data):
        msg = BatteryState(voltage=data.get("voltage", 0) / 1000.0, percentage=data["percent"] / 100.0, present=True)
        msg.header.stamp = self.get_clock().now().to_msg()
        msg.power_supply_status = (BatteryState.POWER_SUPPLY_STATUS_CHARGING if data.get("charging")
                                   else BatteryState.POWER_SUPPLY_STATUS_DISCHARGING)
        self.battery_pub.publish(msg)


def main():
    rclpy.init()
    node = YansheeDriver()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        node.worker.shutdown()
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == "__main__":
    main()
