"""USB (UVC) camera on the UNO Q through the PD USB-C hub."""
from __future__ import annotations

import logging
import threading

import cv2

from .base import Camera

log = logging.getLogger(__name__)


class UsbCamera(Camera):
    def __init__(self, device: int = 0, width: int = 1280, height: int = 720,
                 exposure: float = -1.0) -> None:
        super().__init__()
        self._cap = cv2.VideoCapture(device, cv2.CAP_V4L2)
        self._cap.set(cv2.CAP_PROP_FRAME_WIDTH, width)
        self._cap.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
        self._cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)  # no stale frames in the driver
        if exposure >= 0:
            # Fixed exposure is required: auto-exposure would "fix" the dark
            # frame and break the UV - dark difference.
            self._cap.set(cv2.CAP_PROP_AUTO_EXPOSURE, 1)
            self._cap.set(cv2.CAP_PROP_EXPOSURE, exposure)
        if not self._cap.isOpened():
            raise RuntimeError(f"cannot open USB camera {device}")
        self._running = True
        threading.Thread(target=self._loop, name="usb-camera", daemon=True).start()

    def _loop(self) -> None:
        while self._running:
            ok, img = self._cap.read()
            if ok:
                self._publish(img)
            else:
                log.warning("camera read failed")

    def close(self) -> None:
        self._running = False
        self._cap.release()
