"""Detectors return boxes for the classes ``fig`` and ``fluorescence``.

* YoloOnnxDetector - the trained edge model (Edge Impulse / Ultralytics,
  exported to ONNX). This is the production path.
* ClassicalDetector - colour-threshold fallback. Used when no model file is
  present yet (e.g. first runs in simulation) and as a sanity baseline.
"""
from __future__ import annotations

import logging
import os

from .base import Detection, Detector

log = logging.getLogger(__name__)


def make_detector(cfg) -> Detector:
    kind = cfg.detector
    if kind == "auto":
        kind = "yolo" if os.path.exists(cfg.model_path) else "classical"
    if kind == "yolo":
        from .yolo_onnx import YoloOnnxDetector

        log.info("detector: YOLO ONNX %s", cfg.model_path)
        return YoloOnnxDetector(cfg.model_path, cfg.model_size, cfg.model_input,
                                cfg.fig_conf, cfg.fluo_conf, cfg.ambient_subtraction)
    from .classical import ClassicalDetector

    log.info("detector: classical colour thresholds (no model at %s)", cfg.model_path)
    return ClassicalDetector(ambient_subtraction=cfg.ambient_subtraction)


__all__ = ["Detection", "Detector", "make_detector"]
