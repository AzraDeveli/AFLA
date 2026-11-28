"""End-to-end Linux pipeline with a fake bridge (no MCU, no camera)."""
import time

import numpy as np

from afla import protocol as P
from afla.camera.base import Camera
from afla.config import Config
from afla.detection.classical import ClassicalDetector
from afla.sorter import Sorter
from afla.storage import RecordStore
from synth import make_capture


class FakeBridge:
    def __init__(self):
        self.handlers, self.sent = {}, []

    def provide(self, name, fn):
        self.handlers[name] = fn

    def notify(self, name, *params):
        self.sent.append((name, params))

    def call(self, name, *params, timeout=None):
        return "0,0,0,0,0,0,0"


class ScriptedCamera(Camera):
    """Publishes the frame that matches the light the 'MCU' just set."""

    def __init__(self, cs):
        super().__init__()
        self.cs = cs

    def show(self, phase):
        time.sleep(0.01)
        self._publish(self.cs.frames[phase])


def run_cycle(tmp_path, fluorescent):
    cfg = Config(data_dir=str(tmp_path / "d"), media_dir=str(tmp_path / "m"), heartbeat_s=10)
    bridge = FakeBridge()
    cs = make_capture(seq=7, fluorescent=fluorescent)
    cam = ScriptedCamera(cs)
    store = RecordStore(cfg.data_dir)
    sorter = Sorter(cfg, bridge, cam, ClassicalDetector(), store)
    sorter.attach()
    for phase in P.Phase:
        bridge.handlers[P.RPC_CAPTURE](7, int(phase))
        cam.show(phase)
        deadline = time.time() + 2
        while time.time() < deadline and (P.RPC_FRAME_DONE, (7, int(phase))) not in bridge.sent:
            time.sleep(0.005)
        assert (P.RPC_FRAME_DONE, (7, int(phase))) in bridge.sent
    deadline = time.time() + 3
    while time.time() < deadline and not any(n == P.RPC_VERDICT for n, _ in bridge.sent):
        time.sleep(0.005)
    verdict = next(p for n, p in bridge.sent if n == P.RPC_VERDICT)
    bridge.handlers[P.RPC_SORTED](7, verdict[1], 0)
    deadline = time.time() + 2
    while time.time() < deadline and store.summary()["total"] == 0:
        time.sleep(0.005)
    return verdict, store, cfg


def test_clean_cycle(tmp_path):
    verdict, store, cfg = run_cycle(tmp_path, fluorescent=False)
    assert verdict == (7, int(P.Verdict.CLEAN))
    rec = store.figs()[0]
    assert rec["verdict"] == "CLEAN" and rec["image"]
    assert (tmp_path / "m" / rec["image"]).exists()
    assert (tmp_path / "m" / ("thumb_" + rec["image"])).exists()
    assert (tmp_path / "m" / "live.jpg").exists()


def test_suspicious_cycle(tmp_path):
    verdict, store, _ = run_cycle(tmp_path, fluorescent=True)
    assert verdict == (7, int(P.Verdict.SUSPICIOUS))
    assert store.summary()["suspicious"] == 1
