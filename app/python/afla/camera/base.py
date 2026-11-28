from __future__ import annotations

import threading
import time
from dataclasses import dataclass

import numpy as np


@dataclass
class Frame:
    image: np.ndarray   # HxWx3 uint8, BGR
    t_arrival: float    # time.monotonic() when the frame was received
    index: int          # running frame counter


class Camera:
    """Keeps the newest frame from a background producer."""

    def __init__(self) -> None:
        self._cond = threading.Condition()
        self._latest: Frame | None = None
        self._count = 0

    # producers call this from their thread
    def _publish(self, image: np.ndarray) -> None:
        with self._cond:
            self._count += 1
            self._latest = Frame(image, time.monotonic(), self._count)
            self._cond.notify_all()

    def latest(self) -> Frame | None:
        with self._cond:
            return self._latest

    def grab_fresh(self, requested_at: float, guard_s: float = 0.005,
                   timeout_s: float = 0.35) -> Frame | None:
        """Return the first frame that arrived >= requested_at + guard_s."""
        deadline = time.monotonic() + timeout_s
        threshold = requested_at + guard_s
        with self._cond:
            while self._latest is None or self._latest.t_arrival < threshold:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    return None
                self._cond.wait(remaining)
            return self._latest

    def close(self) -> None:  # pragma: no cover - overridden
        pass
