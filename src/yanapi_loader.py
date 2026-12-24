"""Loads UBTECH's YanAPI.py (project root) in a way that is safe to use from a PC over Wi-Fi.

YanAPI calls `requests` without a timeout, so if the robot drops off the network the calling thread
hangs forever, and with it the watchdog or the emergency stop. Instead of patching the ~100 calls in
the vendor file, the module's `requests` is replaced by a proxy that adds a default timeout.
"""
import importlib.util
import os
import sys
import types

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HTTP_METHODS = ("get", "put", "post", "delete")


class RequestsWithTimeout:
    """Same interface as the `requests` module, with a default timeout (seconds) on every call."""

    def __init__(self, requests, timeout):
        self._requests, self.timeout = requests, timeout

    def __getattr__(self, name):
        attr = getattr(self._requests, name)
        if name not in HTTP_METHODS:
            return attr

        def call(*args, **kwargs):
            kwargs.setdefault("timeout", self.timeout)
            return attr(*args, **kwargs)
        return call


def load_yanapi(ip, timeout=3.0, root=ROOT):
    """Import YanAPI from `root`, point it at the robot and return the module."""
    # lib_ukit was generated with an old protoc: with protobuf >= 4 (the one ROS 2 Jazzy ships) it
    # only loads with the pure-Python implementation. It has to be set before importing protobuf.
    os.environ.setdefault("PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION", "python")
    if importlib.util.find_spec("nest_asyncio") is None:
        # Only YanAPI's sync_* functions need it, and none is used here. The system Python that
        # ROS 2 runs on does not have it.
        stub = types.ModuleType("nest_asyncio")
        stub.apply = lambda *args: None
        sys.modules["nest_asyncio"] = stub
    if root not in sys.path:
        sys.path.insert(0, root)
    import YanAPI
    if not isinstance(YanAPI.requests, RequestsWithTimeout):
        YanAPI.requests = RequestsWithTimeout(YanAPI.requests, timeout)
    YanAPI.requests.timeout = timeout
    YanAPI.yan_api_init(ip)
    return YanAPI
