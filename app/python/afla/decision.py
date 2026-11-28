"""Turn detections into a sort decision.

Exactly one fig is on the tray at a time (the MCU feeds them one by one) and
the camera is centred over the tray, so only the fig closest to the image
centre is judged. Figs already lying in the bins at the edge of the picture
are ignored. That fig is suspicious when at least one fluorescent region
lies (mostly) inside its box. When no fig is found at all although the MCU saw one on the tray,
the fig is rejected (fail-safe) - a missed detection must never become a
"clean" fig.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .detection.base import Detection
from .protocol import Verdict


@dataclass
class Decision:
    verdict: Verdict
    reason: str
    figs: int = 0
    fluo_regions: int = 0
    max_fluo_conf: float = 0.0
    detections: list = field(default_factory=list)


def _inside_ratio(inner: Detection, outer: Detection) -> float:
    ix1, iy1, ix2, iy2 = inner.box
    ox1, oy1, ox2, oy2 = outer.box
    w = max(0.0, min(ix2, ox2) - max(ix1, ox1))
    h = max(0.0, min(iy2, oy2) - max(iy1, oy1))
    return (w * h) / inner.area if inner.area > 0 else 0.0


def _center(d: Detection) -> tuple[float, float]:
    x1, y1, x2, y2 = d.box
    return (x1 + x2) / 2, (y1 + y2) / 2


def decide(detections: list[Detection], inside_ratio: float = 0.5,
           reject_if_no_fig: bool = True,
           image_center: tuple[float, float] | None = None) -> Decision:
    figs = [d for d in detections if d.label == "fig"]
    if len(figs) > 1 and image_center is not None:
        cx, cy = image_center
        figs = [min(figs, key=lambda d: (_center(d)[0] - cx) ** 2 + (_center(d)[1] - cy) ** 2)]
    fluo = [d for d in detections if d.label == "fluorescence"]
    if not figs:
        if reject_if_no_fig:
            return Decision(Verdict.SUSPICIOUS, "no_fig_detected", 0, len(fluo), 0.0, detections)
        return Decision(Verdict.CLEAN, "no_fig_detected", 0, len(fluo), 0.0, detections)
    hits = [f for f in fluo if any(_inside_ratio(f, g) >= inside_ratio for g in figs)]
    if hits:
        return Decision(Verdict.SUSPICIOUS, "fluorescence_on_fig", len(figs), len(hits),
                        max(h.conf for h in hits), detections)
    return Decision(Verdict.CLEAN, "no_fluorescence", len(figs), 0, 0.0, detections)
