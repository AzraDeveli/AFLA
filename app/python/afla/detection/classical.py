"""Colour-threshold detector (no training needed).

fig          : white - dark frame (only the white LEDs' light, ambient leak
               removed), segmented by the green/red ratio. The tray is
               neutral grey, so behind the yellow lens filter G ~ R; dried
               figs are brown/orange, G ~ 0.5-0.7 R. A ratio does not change
               with shading, so the side of the fig facing the LED is not
               mistaken for tray (a brightness threshold fails there). Figs
               are searched only inside the tray's outline.
fluorescence : ambient-subtracted UV frame, bright yellow-green pixels.

Real BGY fluorescence of aflatoxin-producing moulds peaks around 490-510 nm;
behind the yellow filter it shows up as bright green-yellow (OpenCV hue
~30-90 on the 0-180 scale).
"""
from __future__ import annotations

import cv2
import numpy as np

from ..imaging import CaptureSet, fluorescence_image, white_light_image
from .base import Detection, Detector


class ClassicalDetector(Detector):
    def __init__(self, ambient_subtraction: bool = True,
                 fig_min_area: int = 900, fluo_min_area: int = 12,
                 tray_min_ratio: float = 0.92, tray_max_ratio: float = 1.10,
                 fig_max_ratio: float = 0.90, tray_margin: float = 0.08,
                 fig_min_value: int = 40, saturation: int = 235,
                 fluo_min_value: int = 70, fluo_hue: tuple[int, int] = (28, 95),
                 fluo_min_sat: int = 60) -> None:
        self.ambient_subtraction = ambient_subtraction
        self.fig_min_area = fig_min_area
        self.tray_min_ratio = tray_min_ratio
        self.tray_max_ratio = tray_max_ratio
        self.tray_margin = tray_margin
        self.fig_max_ratio = fig_max_ratio
        self.fig_min_value = fig_min_value
        self.saturation = saturation
        self.fluo_min_area = fluo_min_area
        self.fluo_min_value = fluo_min_value
        self.fluo_hue = fluo_hue
        self.fluo_min_sat = fluo_min_sat

    def detect(self, cs: CaptureSet) -> list[Detection]:
        lit = white_light_image(cs, self.ambient_subtraction)
        # Near-saturated pixels have no valid colour ratio: the camera's
        # response is compressed there, so white - dark is not the LED light
        # alone. Real setups should set exposure so the tray stays < 235.
        lit[cs.white.max(axis=2) >= self.saturation] = 0
        return self.detect_figs(lit) + self.detect_fluorescence(
            fluorescence_image(cs, self.ambient_subtraction))

    def detect_figs(self, lit: np.ndarray) -> list[Detection]:
        f = lit.astype(np.float32) + 1.0
        ratio = f[:, :, 1] / f[:, :, 2]                     # G / R
        value = lit.max(axis=2)
        valid = value > self.fig_min_value
        # neutral grey tray: G ~ R (green bins / belts fall outside this band)
        tray = (valid & (ratio > self.tray_min_ratio) & (ratio < self.tray_max_ratio)).astype(np.uint8) * 255
        tray = cv2.morphologyEx(tray, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
        n, labels, stats, _ = cv2.connectedComponentsWithStats(tray, connectivity=8)
        if n < 2:
            return []
        tray_id = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
        contours, _ = cv2.findContours((labels == tray_id).astype(np.uint8) * 255,
                                       cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        hull = np.zeros(lit.shape[:2], np.uint8)
        cv2.fillPoly(hull, [cv2.convexHull(max(contours, key=cv2.contourArea))], 255)
        # Figs pushed against the rim hang over the tray outline; search a
        # margin around it too (rims and belts are neutral or dark, not brown).
        m = max(3, int(self.tray_margin * lit.shape[1]))
        hull = cv2.dilate(hull, np.ones((2 * m + 1, 2 * m + 1), np.uint8))
        fig = (ratio < self.fig_max_ratio) & valid
        mask = cv2.bitwise_and(hull, fig.astype(np.uint8) * 255)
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
