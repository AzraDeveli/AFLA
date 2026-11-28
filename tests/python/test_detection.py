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


def test_fig_found_on_yellow_filtered_tray():
    # The yellow long-pass filter turns the grey tray saturated yellow; the
    # fig must still be a single, fig-sized box (not the whole tray).
    import numpy as np
    cs = make_capture()
    filt = np.array([0.12, 0.95, 1.0], dtype=np.float32)
    for k in cs.frames:
        cs.frames[k] = (cs.frames[k].astype(np.float32) * filt).astype(np.uint8)
    figs = [d for d in ClassicalDetector().detect(cs) if d.label == "fig"]
    assert len(figs) == 1
    x1, y1, x2, y2 = figs[0].box
    assert (x2 - x1) < 140 and (y2 - y1) < 120  # synthetic fig is 110 x 90 px


def test_fig_box_not_split_by_ambient_leak():
    # A strong leak lights half of the fig; the fig box must still cover it.
    cs = make_capture(ambient=(10, 80, 80), fluorescent=True)
    figs = [d for d in ClassicalDetector().detect(cs) if d.label == "fig"]
    assert len(figs) == 1
    x1, _, x2, _ = figs[0].box
    assert x1 < 110 and x2 > 210  # synthetic fig spans x 105..215
    assert decide(ClassicalDetector().detect(cs)).verdict == Verdict.SUSPICIOUS


def test_ambient_subtraction_is_linear():
    # 0.25 + 0.31 linear light encodes to ~197; removing the 137 (0.25)
    # ambient must give back ~151 (0.31), not 197 - 137 = 60.
    import numpy as np
    from afla.imaging import subtract_ambient
    total = np.full((1, 1, 3), 197, np.uint8)
    ambient = np.full((1, 1, 3), 137, np.uint8)
    out = int(subtract_ambient(total, ambient)[0, 0, 0])
    assert 145 <= out <= 156


def test_fig_hanging_over_tray_edge_keeps_its_spot():
    # Fig pushed against the rim: half of it lies outside the tray outline,
    # and so does its fluorescent spot. It must still count as suspicious.
    import cv2
    import numpy as np
    from afla.imaging import CaptureSet
    from afla.protocol import Phase
    h, w = 240, 320
    white = np.zeros((h, w, 3), np.uint8)
    white[20:200, 40:280] = (180, 185, 190)                     # tray, ends at y=200
    white[200:215, 40:280] = (90, 92, 95)                       # grey rim
    cv2.ellipse(white, (160, 200), (45, 35), 0, 0, 360, (40, 70, 110), -1)  # fig over the edge
    dark = np.zeros_like(white)
    uv = np.zeros_like(white)
    cv2.circle(uv, (165, 222), 5, (40, 255, 200), -1)            # spot outside the tray outline
    cs = CaptureSet(1)
    cs.frames = {Phase.DARK: dark, Phase.WHITE: white, Phase.UV: uv}
    assert decide(ClassicalDetector().detect(cs)).verdict == Verdict.SUSPICIOUS


def test_only_the_fig_on_the_tray_is_judged():
    # A fig already in the bin at the image edge has a fluorescent spot; the
    # clean fig in the centre (on the tray) must still be CLEAN.
    tray_fig = Detection("fig", 0.9, (130, 90, 190, 150))
    bin_fig = Detection("fig", 0.9, (0, 80, 40, 140))
    bin_spot = Detection("fluorescence", 0.9, (10, 100, 18, 108))
    d = decide([tray_fig, bin_fig, bin_spot], image_center=(160, 120))
    assert d.verdict == Verdict.CLEAN and d.figs == 1
    # ...and the spot counts when it is on the centre fig
    centre_spot = Detection("fluorescence", 0.9, (150, 110, 158, 118))
    assert decide([tray_fig, bin_fig, centre_spot], image_center=(160, 120)).verdict == Verdict.SUSPICIOUS
