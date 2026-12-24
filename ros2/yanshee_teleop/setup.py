from glob import glob

from setuptools import setup

package_name = "yanshee_teleop"

setup(
    name=package_name,
    version="0.2.0",
    packages=[package_name],
    data_files=[
        ("share/ament_index/resource_index/packages", ["resource/" + package_name]),
        ("share/" + package_name, ["package.xml"]),
        ("share/" + package_name + "/config", glob("config/*.yaml")),
        ("share/" + package_name + "/launch", glob("launch/*.launch.py")),
    ],
    install_requires=["setuptools"],
    zip_safe=True,
    description="ROS 2 driver and teleoperation nodes for the UBTECH Yanshee",
    license="MIT",
    tests_require=["pytest"],
    entry_points={"console_scripts": [
        "driver = yanshee_teleop.driver:main",
        "gamepad_arms = yanshee_teleop.gamepad_arms:main",
        # arm_mirror needs MediaPipe: it is started with the project's venv, see mirror.launch.py
    ]},
)
