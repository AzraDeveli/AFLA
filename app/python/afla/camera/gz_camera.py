"""Gazebo camera sensor (simulation) through gz-transport.

The real cabin has a yellow long-pass filter in front of the lens that blocks
reflected UV / violet light. ``optical_filter`` emulates it on the simulated
image so that the Linux pipeline sees what the real camera would.
"""
from __future__ import annotations

import logging

import numpy as np

from .base import Camera

log = logging.getLogger(__name__)

# Per-channel transmission (B, G, R) of a yellow long-pass (~>480 nm) filter.
YELLOW_LONGPASS = np.array([0.12, 0.95, 1.0], dtype=np.float32)


class GzCamera(Camera):
    def __init__(self, topic: str = "/afla/camera", optical_filter: bool = True) -> None:
        super().__init__()
        from gz.msgs10.image_pb2 import Image
        from gz.transport13 import Node

        self._filter = YELLOW_LONGPASS if optical_filter else None
        self._node = Node()
        if not self._node.subscribe(Image, topic, self._on_image):
            raise RuntimeError(f"cannot subscribe to {topic}")
        log.info("subscribed to Gazebo camera %s", topic)

    def _on_image(self, msg) -> None:
        img = np.frombuffer(msg.data, dtype=np.uint8)
        try:
            img = img.reshape(msg.height, msg.width, 3)[:, :, ::-1]  # RGB -> BGR
        except ValueError:
            log.warning("unexpected image format %s", msg.pixel_format_type)
            return
        if self._filter is not None:
            img = (img.astype(np.float32) * self._filter).astype(np.uint8)
        else:
            img = np.ascontiguousarray(img)
        self._publish(img)
