"""YOLO (v5 / v8 / v11 style) ONNX model through OpenCV DNN.

Expected model: 2 classes in this order -> 0: fig, 1: fluorescence.
Input: a square RGB image of ``size`` px built from the capture set
(``model_input``: "fused" white+fluorescence, "white" or "uv").

Supported output layouts (auto-detected):
  * v8/v11: (1, 4 + nc, N)      cx, cy, w, h, class scores
  * v5:     (1, N, 5 + nc)      cx, cy, w, h, objectness, class scores
See docs/model.md for how to export a model trained in Edge Impulse or
Ultralytics into this format.
"""
from __future__ import annotations

import cv2
import numpy as np

from ..imaging import CaptureSet, fluorescence_image, fused_image
from .base import LABELS, Detection, Detector


class YoloOnnxDetector(Detector):
    def __init__(self, path: str, size: int = 320, model_input: str = "fused",
                 fig_conf: float = 0.4, fluo_conf: float = 0.35,
                 ambient_subtraction: bool = True, nms_iou: float = 0.45) -> None:
        self.net = cv2.dnn.readNetFromONNX(path)
        self.size = size
        self.model_input = model_input
        self.thresholds = {"fig": fig_conf, "fluorescence": fluo_conf}
        self.ambient_subtraction = ambient_subtraction
        self.nms_iou = nms_iou

    def model_image(self, cs: CaptureSet) -> np.ndarray:
        if self.model_input == "white":
            return cs.white
        fluo = fluorescence_image(cs, self.ambient_subtraction)
        if self.model_input == "uv":
            return fluo
        return fused_image(cs.white, fluo)

    def detect(self, cs: CaptureSet) -> list[Detection]:
        img = self.model_image(cs)
        h, w = img.shape[:2]
        # letterbox to a square
        scale = self.size / max(h, w)
        nh, nw = int(round(h * scale)), int(round(w * scale))
        canvas = np.full((self.size, self.size, 3), 114, np.uint8)
        top, left = (self.size - nh) // 2, (self.size - nw) // 2
        canvas[top:top + nh, left:left + nw] = cv2.resize(img, (nw, nh))
        blob = cv2.dnn.blobFromImage(canvas, 1 / 255.0, swapRB=True)
        self.net.setInput(blob)
        out = self.net.forward()
        return self._decode(out, scale, left, top, w, h)

    def _decode(self, out: np.ndarray, scale, left, top, w, h) -> list[Detection]:
        out = np.squeeze(out)
        nc = len(LABELS)
        if out.shape[0] == 4 + nc:            # v8: (4+nc, N)
            out = out.T
            boxes, scores = out[:, :4], out[:, 4:4 + nc]
        elif out.shape[1] == 5 + nc:          # v5: (N, 5+nc)
            boxes, scores = out[:, :4], out[:, 5:5 + nc] * out[:, 4:5]
        elif out.shape[1] == 4 + nc:          # v8 already transposed
            boxes, scores = out[:, :4], out[:, 4:4 + nc]
        else:
            raise ValueError(f"unsupported YOLO output shape {out.shape}")

        results: list[Detection] = []
        for cls, label in enumerate(LABELS):
            conf = scores[:, cls]
            keep = conf >= self.thresholds[label]
            if not keep.any():
                continue
            b, c = boxes[keep], conf[keep]
            x1 = (b[:, 0] - b[:, 2] / 2 - left) / scale
            y1 = (b[:, 1] - b[:, 3] / 2 - top) / scale
            bw, bh = b[:, 2] / scale, b[:, 3] / scale
            rects = [[float(a), float(bb), float(cc), float(d)] for a, bb, cc, d in zip(x1, y1, bw, bh)]
            idx = cv2.dnn.NMSBoxes(rects, c.astype(float).tolist(), self.thresholds[label], self.nms_iou)
            for i in np.array(idx).flatten():
                x, y, ww, hh = rects[i]
                results.append(Detection(label, float(c[i]), (
                    max(0.0, x), max(0.0, y), min(float(w), x + ww), min(float(h), y + hh))))
        return results
