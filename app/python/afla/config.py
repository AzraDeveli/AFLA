"""Runtime configuration.

Defaults work on the real UNO Q. Every field can be overridden with an
environment variable AFLA_<FIELD_NAME_UPPER> (e.g. AFLA_PLATFORM=sim) or a
YAML file given in AFLA_CONFIG.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field, fields
from pathlib import Path

APP_DIR = Path(__file__).resolve().parents[2]  # .../app


@dataclass
class Config:
    # "unoq" (Arduino App Lab bricks), "sim" (Gazebo) or "auto"
    platform: str = "auto"

    # --- camera -------------------------------------------------------------
    camera: str = "auto"            # "usb", "gz" or "auto" (by platform)
    usb_device: int = 0
    usb_width: int = 1280   # G-Tek X52 is a 720p camera
    usb_height: int = 720
    usb_exposure: float = -1.0      # <0: leave the driver default
    gz_image_topic: str = "/afla/camera"
    # Fresh-frame guard: a frame counts as taken under the requested light
    # only if its capture started at least this long after afla_capture.
    frame_guard_ms: float = 5.0
    frame_timeout_ms: float = 350.0

    # --- sim bridge ---------------------------------------------------------
    sim_bridge_host: str = "127.0.0.1"
    sim_bridge_port: int = 5555

    # --- detection ----------------------------------------------------------
    detector: str = "auto"          # "yolo", "classical" or "auto"
    model_path: str = str(APP_DIR / "models" / "afla_yolo.onnx")
    model_input: str = "fused"      # "fused", "white" or "uv"
    model_size: int = 320
    fig_conf: float = 0.40
    fluo_conf: float = 0.35
    ambient_subtraction: bool = True
    # A fluorescent box belongs to a fig if this share of it lies in the fig.
    fluo_inside_ratio: float = 0.5
    # No fig found although the IR sensor saw one -> reject (fail-safe).
    reject_if_no_fig: bool = True

    # --- storage / panel ----------------------------------------------------
    data_dir: str = str(APP_DIR / "data")
    media_dir: str = str(APP_DIR / "assets" / "media")
    keep_images: int = 2000         # newest N fig images are kept on disk
    batch_name: str = ""            # if set, a new batch with this name is opened at start
    # Save the raw dark / white / uv frames of every fig (PNG, lossless) to
    # <media_dir>/raw/ - for building a training set and offline tuning.
    save_raw: bool = False
    web_port: int = 7000
    heartbeat_s: float = 0.5

    extra: dict = field(default_factory=dict)

    @classmethod
    def load(cls) -> "Config":
        cfg = cls()
        path = os.environ.get("AFLA_CONFIG")
        if path:
            import yaml  # optional dependency, only needed for files

            with open(path, encoding="utf-8") as fh:
                for key, value in (yaml.safe_load(fh) or {}).items():
                    cfg._set(key, value)
        for f in fields(cls):
            env = os.environ.get(f"AFLA_{f.name.upper()}")
            if env is not None:
                cfg._set(f.name, env)
        return cfg

    def _set(self, key: str, value) -> None:
        if not hasattr(self, key):
            self.extra[key] = value
            return
        current = getattr(self, key)
        if isinstance(current, bool) and isinstance(value, str):
            value = value.strip().lower() in ("1", "true", "yes", "on")
        elif isinstance(current, (int, float)) and not isinstance(current, bool):
            value = type(current)(value)
        setattr(self, key, value)
