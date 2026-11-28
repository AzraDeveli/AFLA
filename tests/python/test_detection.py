from afla.decision import decide
from afla.detection.base import Detection
from afla.detection.classical import ClassicalDetector
from afla.protocol import Verdict
from synth import make_capture


def test_clean_fig():
    d = decide(ClassicalDetector().detect(make_capture()))
    assert d.verdict == Verdict.CLEAN
    assert d.figs == 1


def test_fluorescent_fig():
    d = decide(ClassicalDetector().detect(make_capture(fluorescent=True)))
    assert d.verdict == Verdict.SUSPICIOUS
    assert d.reason == "fluorescence_on_fig"


def test_sugar_spot_is_not_fluorescence():
    d = decide(ClassicalDetector().detect(make_capture(sugar_spot=True)))
    assert d.verdict == Verdict.CLEAN


def test_ambient_subtraction_removes_yellow_leak():
    # strong yellow-green ambient leak: without subtraction it looks like BGY
    cs = make_capture(ambient=(10, 160, 120))
    with_sub = decide(ClassicalDetector(ambient_subtraction=True).detect(cs))
    without = ClassicalDetector(ambient_subtraction=False).detect(cs)
    assert with_sub.verdict == Verdict.CLEAN
    assert any(x.label == "fluorescence" for x in without)


def test_no_fig_is_rejected():
    d = decide([], reject_if_no_fig=True)
    assert d.verdict == Verdict.SUSPICIOUS


def test_fluorescence_outside_fig_is_ignored():
    dets = [Detection("fig", 0.9, (0, 0, 50, 50)), Detection("fluorescence", 0.9, (100, 100, 110, 110))]
    assert decide(dets).verdict == Verdict.CLEAN
