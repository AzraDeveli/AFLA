"""Frame set of one fig and ambient-light subtraction.

UV frame  = fluorescence + reflected UV leak + ambient light
Dark frame =                                  ambient light
UV - Dark ~= fluorescence (+ the little violet the yellow filter lets through)

All frames come from a static fig on a static tray, so the three frames are
pixel-aligned and a per-pixel difference is enough - but it must be taken on
*linear* light. Cameras (and Gazebo) output sRGB gamma-encoded values; light
adds linearly, encoded values do not. Subtracting encoded values leaves a
dark "hole" wherever the ambient light is strong. ``subtract_ambient`` decodes
to linear, subtracts, and re-encodes.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import cv2
import numpy as np

from .protocol import Phase, View


@dataclass
class CaptureSet:
    seq: int
    frames: dict = field(default_factory=dict)  # Phase -> BGR image
    view: View = View.TOP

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


def _srgb_to_linear_lut() -> np.ndarray:
    c = np.arange(256, dtype=np.float64) / 255.0
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4).astype(np.float32)


_TO_LINEAR = _srgb_to_linear_lut()


def to_linear(img: np.ndarray) -> np.ndarray:
    """uint8 sRGB -> float32 linear light in [0, 1]."""
    return _TO_LINEAR[img]


_LIN_STEPS = 4096  # 12-bit linear -> 8-bit sRGB is lossless in practice


def _linear_to_srgb_lut() -> np.ndarray:
    lin = np.arange(_LIN_STEPS, dtype=np.float64) / (_LIN_STEPS - 1)
    c = np.where(lin <= 0.0031308, lin * 12.92, 1.055 * np.power(lin, 1 / 2.4) - 0.055)
    return (c * 255.0 + 0.5).astype(np.uint8)


_TO_SRGB = _linear_to_srgb_lut()


def to_srgb(lin: np.ndarray) -> np.ndarray:
    """float32 linear light -> uint8 sRGB (table lookup: no pow() per pixel)."""
    idx = np.clip(lin * (_LIN_STEPS - 1) + 0.5, 0, _LIN_STEPS - 1).astype(np.uint16)
    return _TO_SRGB[idx]


def subtract_ambient(frame: np.ndarray, dark: np.ndarray, linear: bool = True) -> np.ndarray:
    """frame - dark on linear light (uint8 sRGB in and out).

    ``linear=False`` subtracts the encoded values directly (only correct for
    cameras that output linear data).
    """
    if not linear:
        return cv2.subtract(frame, dark)
    return to_srgb(to_linear(frame) - to_linear(dark))


def fluorescence_image(cs: CaptureSet, ambient_subtraction: bool = True) -> np.ndarray:
    return subtract_ambient(cs.uv, cs.dark) if ambient_subtraction else cs.uv.copy()


def white_light_image(cs: CaptureSet, ambient_subtraction: bool = True) -> np.ndarray:
    """Only the white LEDs' light: white - dark (ambient removed)."""
    return subtract_ambient(cs.white, cs.dark) if ambient_subtraction else cs.white.copy()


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
