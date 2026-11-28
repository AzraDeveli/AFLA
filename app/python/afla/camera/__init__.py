"""Camera sources returning BGR frames that were exposed *after* a request.

The MCU switches the LEDs, waits ``light_settle_ms`` (>= 2 frame periods) and
only then sends afla_capture, so any frame that *arrives* after the request
was exposed entirely under the new light. ``grab_fresh`` waits for exactly
such a frame and never returns a buffered old one.
"""
from __future__ import annotations

from .base import Camera, Frame


def open_camera(cfg, platform: str) -> Camera:
    kind = cfg.camera
    if kind == "auto":
        kind = "gz" if platform == "sim" else "usb"
    if kind == "gz":
        from .gz_camera import GzCamera

        return GzCamera(cfg.gz_image_topic)
    from .usb_camera import UsbCamera

    return UsbCamera(cfg.usb_device, cfg.usb_width, cfg.usb_height, cfg.usb_exposure)


__all__ = ["Camera", "Frame", "open_camera"]
