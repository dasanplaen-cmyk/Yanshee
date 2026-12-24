"""Access to the modules of the project that are not a ROS package (src/, YanAPI.py)."""
import importlib
import os
import sys


def default_root():
    return os.environ.get("YANSHEE_ROOT", os.path.expanduser("~/Yanshee"))


def import_from_src(root, module):
    """Import `module` from <root>/src, e.g. the servo calibration in config.py."""
    src = os.path.join(os.path.expanduser(root), "src")
    if not os.path.isfile(os.path.join(src, module + ".py")):
        raise FileNotFoundError(f"{module}.py not found in {src}: set the yanshee_root parameter or $YANSHEE_ROOT")
    if src not in sys.path:
        sys.path.insert(0, src)
    return importlib.import_module(module)
