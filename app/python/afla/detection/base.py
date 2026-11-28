from __future__ import annotations

from dataclasses import dataclass

from ..imaging import CaptureSet

LABELS = ("fig", "fluorescence")


@dataclass
class Detection:
    label: str                                # "fig" or "fluorescence"
    conf: float
    box: tuple[float, float, float, float]    # x1, y1, x2, y2 in pixels

    @property
    def area(self) -> float:
        x1, y1, x2, y2 = self.box
        return max(0.0, x2 - x1) * max(0.0, y2 - y1)


class Detector:
    def detect(self, cs: CaptureSet) -> list[Detection]:
        raise NotImplementedError
