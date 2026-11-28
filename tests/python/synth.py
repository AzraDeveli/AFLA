"""Synthetic capture sets for tests: a brown fig on a light tray."""
import cv2
import numpy as np

from afla.imaging import CaptureSet, to_linear, to_srgb
from afla.protocol import Phase


def make_capture(seq=1, fluorescent=False, ambient=(0, 40, 60), sugar_spot=False):
    h, w = 240, 320
    tray = np.full((h, w, 3), (205, 210, 215), np.uint8)
    white = tray.copy()
    cv2.ellipse(white, (160, 120), (55, 45), 0, 0, 360, (40, 70, 110), -1)  # brown fig (BGR)
    if sugar_spot:
        cv2.circle(white, (140, 110), 6, (235, 235, 235), -1)
    # ambient leak: warm, non-uniform (left half brighter)
    leak = np.zeros((h, w, 3), np.uint8)
    leak[:, : w // 2] = ambient
    def add(*imgs):  # light adds linearly, like in a real camera
        return to_srgb(sum(to_linear(i) for i in imgs))

    dark = leak.copy()
    white = add(white, leak)  # the leak is present in every frame
    uv_light = np.full_like(tray, (12, 4, 8))  # violet residue behind the filter
    if fluorescent:
        cv2.circle(uv_light, (175, 125), 8, (40, 255, 200), -1)  # BGY green-yellow
    uv = add(uv_light, leak)
    cs = CaptureSet(seq)
    cs.frames = {Phase.DARK: dark, Phase.WHITE: white, Phase.UV: uv}
    return cs
