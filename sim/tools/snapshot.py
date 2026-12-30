#!/usr/bin/env python3
"""Save what the AFLA camera sees during one capture cycle.

Listens to the LED state topics published by the MCU simulator and stores
the camera frame of every phase of the next N figs, plus the overview
camera while the white LED is on:

    <out>/fig<k>_dark.png  fig<k>_white.png  fig<k>_uv.png  fig<k>_overview.png
    <out>/fig<k>_strip.png  (dark | white | uv | uv-dark, with the yellow filter)

Run it next to a running simulation:
    python3 sim/tools/snapshot.py --figs 3 --out sim/results/snapshots
"""
from __future__ import annotations

import argparse
import sys
import threading
import time
from pathlib import Path

import cv2
import numpy as np
from gz.msgs10.double_pb2 import Double
from gz.msgs10.image_pb2 import Image
from gz.transport13 import Node

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "app" / "python"))
from afla.imaging import subtract_ambient  # noqa: E402  (same linear subtraction as the app)

YELLOW_LONGPASS = np.array([0.12, 0.95, 1.0], dtype=np.float32)  # same as GzCamera


def to_bgr(msg) -> np.ndarray:
    return np.frombuffer(msg.data, np.uint8).reshape(msg.height, msg.width, 3)[:, :, ::-1].copy()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--figs", type=int, default=2)
    ap.add_argument("--out", default="sim/results/snapshots")
    # The camera delivers a frame exposed under the new light only ~2 frame
    # periods after a LED change - same rule as Config.light_settle_ms.
    ap.add_argument("--settle", type=float, default=0.075, help="s after a LED change")
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    lock = threading.Lock()
    state = {"cam": None, "ov": None, "white": 0.0, "uv": 0.0, "t_change": time.monotonic()}

    def on(key):
        def cb(msg):
            with lock:
                state[key] = to_bgr(msg)
        return cb

    def on_led(key):
        def cb(msg):
            with lock:
                if state[key] != msg.data:
                    state[key] = msg.data
                    state["t_change"] = time.monotonic()
        return cb

    node = Node()
    node.subscribe(Image, "/afla/camera", on("cam"))
    node.subscribe(Image, "/afla/sim/overview", on("ov"))
    node.subscribe(Double, "/afla/sim/white", on_led("white"))
    node.subscribe(Double, "/afla/sim/uv", on_led("uv"))

    def settled(pred):
        with lock:
            if pred(state) and time.monotonic() - state["t_change"] > args.settle and state["cam"] is not None:
                return state["cam"].copy(), (state["ov"].copy() if state["ov"] is not None else None)
        return None

    def is_dark(s):
        return s["white"] == 0 and s["uv"] == 0

    for k in range(1, args.figs + 1):
        # Phase order is dark -> white -> uv. The dark frame is the last
        # settled all-LEDs-off frame before the white LED switches on.
        dark = None
        while True:
            got = settled(is_dark)
            if got is not None:
                dark = got[0]
            got = settled(lambda s: s["white"] > 0)
            if got is not None and dark is not None:
                white, ov = got
                break
            time.sleep(0.004)
        while (got := settled(lambda s: s["uv"] > 0)) is None:
            time.sleep(0.004)
        uv = got[0]
        frames = {"dark": dark, "white": white, "uv": uv}
        filt = {n: (f.astype(np.float32) * YELLOW_LONGPASS).astype(np.uint8) for n, f in frames.items()}
        diff = cv2.convertScaleAbs(subtract_ambient(filt["uv"], filt["dark"]), alpha=2.5)
        for n, f in filt.items():
            cv2.imwrite(str(out / f"fig{k}_{n}.png"), f)
        if ov is not None:
            cv2.imwrite(str(out / f"fig{k}_overview.png"), ov)
        tiles = []
        for name, img in (("dark", filt["dark"]), ("white", filt["white"]), ("uv", filt["uv"]),
                          ("uv - dark (x2.5)", diff)):
            t = cv2.resize(img, (320, 240))
            cv2.putText(t, name, (8, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2, cv2.LINE_AA)
            tiles.append(t)
        cv2.imwrite(str(out / f"fig{k}_strip.png"), np.hstack(tiles))
        print(f"saved fig {k} -> {out}", flush=True)


if __name__ == "__main__":
    main()
