"""Platform adapters: the same AFLA code runs on the UNO Q and in Gazebo.

    detect_platform()  -> "unoq" when Arduino App Lab bricks are importable
    get_bridge(cfg)    -> object with call / notify / provide
"""
from __future__ import annotations

import logging

log = logging.getLogger(__name__)


def detect_platform(requested: str = "auto") -> str:
    if requested in ("unoq", "sim"):
        return requested
    try:
        import arduino.app_utils  # noqa: F401  (only present on the UNO Q)

        return "unoq"
    except ImportError:
        return "sim"


def get_bridge(cfg, platform: str):
    """Return a Bridge-compatible object for the platform."""
    if platform == "unoq":
        from arduino.app_utils import Bridge  # Arduino App Lab

        return Bridge
    from .sim_bridge import SimBridge

    return SimBridge(cfg.sim_bridge_host, cfg.sim_bridge_port)
