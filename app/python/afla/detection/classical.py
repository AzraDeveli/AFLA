"""Colour-threshold detector (no training needed).

fig          : white - dark frame (only the white LEDs' light, ambient leak
               removed). The tray is the largest bright region; figs are the
               compact dark blobs inside the tray's outline. This does not
               depend on colour, so it survives the yellow lens filter (which
               turns the light-grey tray saturated yellow).
fluorescence : ambient-subtracted UV frame, bright yellow-green pixels.

Real BGY fluorescence of aflatoxin-producing moulds peaks around 490-510 nm;
behind the yellow filter it shows up as bright green-yellow (OpenCV hue
~30-90 on the 0-180 scale).
"""
from __future__ import annotations

import cv2
import numpy as np

from ..imaging import CaptureSet, fluorescence_image
from .base import Detection, Detector


class ClassicalDetector(Detector):
    def __init__(self, ambient_subtraction: bool = True,
                 fig_min_area: int = 900, fluo_min_area: int = 12,
                 fluo_min_value: int = 70, fluo_hue: tuple[int, int] = (28, 95),
                 fluo_min_sat: int = 60) -> None:
        self.ambient_subtraction = ambient_subtraction
        self.fig_min_area = fig_min_area
        self.fluo_min_area = fluo_min_area
        self.fluo_min_value = fluo_min_value
        self.fluo_hue = fluo_hue
        self.fluo_min_sat = fluo_min_sat

    def detect(self, cs: CaptureSet) -> list[Detection]:
        lit = cv2.subtract(cs.white, cs.dark) if self.ambient_subtraction else cs.white
        return self.detect_figs(lit) + self.detect_fluorescence(
            fluorescence_image(cs, self.ambient_subtraction))

    def detect_figs(self, white: np.ndarray) -> list[Detection]:
        v = cv2.cvtColor(white, cv2.COLOR_BGR2HSV)[:, :, 2]
        v = cv2.GaussianBlur(v, (5, 5), 0)
        _, bright = cv2.threshold(v, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        n, labels, stats, _ = cv2.connectedComponentsWithStats(bright, connectivity=8)
        if n < 2:
            return []
        tray_id = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
        tray = (labels == tray_id).astype(np.uint8) * 255
        contours, _ = cv2.findContours(tray, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        hull = np.zeros_like(tray)
        cv2.fillPoly(hull, [cv2.convexHull(max(contours, key=cv2.contourArea))], 255)
        mask = cv2.bitwise_and(hull, cv2.bitwise_not(tray))
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
        # figs are compact: drop long thin strips (tray edges, gaps, rails)
        return [d for d in self._blobs(mask, "fig", self.fig_min_area)
                if max(d.box[2] - d.box[0], d.box[3] - d.box[1])
                <= 2.5 * min(d.box[2] - d.box[0], d.box[3] - d.box[1])]

    def detect_fluorescence(self, fluo: np.ndarray) -> list[Detection]:
        hsv = cv2.cvtColor(fluo, cv2.COLOR_BGR2HSV)
        h, s, v = hsv[:, :, 0], hsv[:, :, 1], hsv[:, :, 2]
        mask = ((h >= self.fluo_hue[0]) & (h <= self.fluo_hue[1]) &
                (s >= self.fluo_min_sat) & (v >= self.fluo_min_value))
        mask = mask.astype(np.uint8) * 255
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
        return self._blobs(mask, "fluorescence", self.fluo_min_area, intensity=v)

    @staticmethod
    def _blobs(mask: np.ndarray, label: str, min_area: int,
               intensity: np.ndarray | None = None) -> list[Detection]:
        n, _, stats, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
        out = []
        for i in range(1, n):
            x, y, w, h, area = stats[i]
            if area < min_area:
                continue
            if intensity is not None:
                conf = float(np.clip(intensity[y:y + h, x:x + w].max() / 255.0, 0, 1))
            else:
                conf = float(np.clip(area / (w * h), 0, 1))  # solidity proxy
            out.append(Detection(label, conf, (float(x), float(y), float(x + w), float(y + h))))
        return out
