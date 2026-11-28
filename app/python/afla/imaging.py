"""Frame set of one fig and ambient-light subtraction.

UV frame  = fluorescence + reflected UV leak + ambient light
Dark frame =                                  ambient light
UV - Dark ~= fluorescence (+ the little violet the yellow filter lets through)

All frames come from a static fig on a static tray, so the three frames are
pixel-aligned and a plain per-pixel difference is enough.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import cv2
import numpy as np

from .protocol import Phase


@dataclass
class CaptureSet:
    seq: int
    frames: dict = field(default_factory=dict)  # Phase -> BGR image

    def complete(self) -> bool:
        return all(p in self.frames for p in Phase)

    @property
    def dark(self) -> np.ndarray:
        return self.frames[Phase.DARK]

    @property
    def white(self) -> np.ndarray:
        return self.frames[Phase.WHITE]

    @property
    def uv(self) -> np.ndarray:
        return self.frames[Phase.UV]


def subtract_ambient(uv: np.ndarray, dark: np.ndarray) -> np.ndarray:
    """Saturating per-pixel UV - dark (uint8)."""
    return cv2.subtract(uv, dark)


def fluorescence_image(cs: CaptureSet, ambient_subtraction: bool = True) -> np.ndarray:
    return subtract_ambient(cs.uv, cs.dark) if ambient_subtraction else cs.uv.copy()


def fused_image(white: np.ndarray, fluo: np.ndarray, gain: float = 2.5) -> np.ndarray:
    """Model input: white-light image with the (amplified) fluorescence on top.

    Keeps fig shape / colour from the white frame and makes fluorescent spots
    stand out, so one 3-channel YOLO model can find both classes.
    """
    boosted = cv2.convertScaleAbs(fluo, alpha=gain)
    return cv2.addWeighted(white, 0.6, boosted, 1.0, 0)


def annotate(img: np.ndarray, detections, verdict_text: str | None = None) -> np.ndarray:
    out = img.copy()
    for d in detections:
        x1, y1, x2, y2 = (int(v) for v in d.box)
        color = (60, 220, 60) if d.label == "fig" else (0, 255, 255)
        cv2.rectangle(out, (x1, y1), (x2, y2), color, 2)
        cv2.putText(out, f"{d.label} {d.conf:.2f}", (x1, max(12, y1 - 4)),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.45, color, 1, cv2.LINE_AA)
    if verdict_text:
        cv2.putText(out, verdict_text, (8, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.7,
                    (255, 255, 255), 2, cv2.LINE_AA)
    return out
