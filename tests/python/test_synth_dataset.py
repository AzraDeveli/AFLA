"""sim/tools/synth_dataset.py: synthetic figs with YOLO labels for Roboflow."""
import csv
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "sim" / "tools"))
import synth_dataset as sd  # noqa: E402


def _generate(tmp_path, *extra):
    out = tmp_path / "ds"
    sd.main(["--figs", "6", "--views", "3", "--infected", "0.5", "--seed", "5", "--out", str(out), *extra])
    return out


def _detect(tmp_path):
    return _generate(tmp_path, "--task", "detect")


def _rows(out):
    with open(out / "manifest.csv") as fh:
        return list(csv.DictReader(fh))


def test_layout_labels_and_splits(tmp_path):
    out = _detect(tmp_path)
    rows = _rows(out)
    assert len(rows) == 18
    assert "names: [fig, fluorescence]" in (out / "data.yaml").read_text()
    split_of_fig = {}
    for r in rows:
        img = cv2.imread(str(out / r["image"]))
        assert img.shape == (sd.IMG_H, sd.IMG_W, 3)
        label = out / r["image"].replace("/images/", "/labels/").replace(".jpg", ".txt")
        lines = [ln.split() for ln in label.read_text().splitlines()]
        assert sum(ln[0] == "0" for ln in lines) == 1          # exactly one fig box
        assert sum(ln[0] == "1" for ln in lines) == int(r["bgy_boxes"])
        for ln in lines:
            assert all(0 <= float(v) <= 1 for v in ln[1:])
        # every view of one fig stays in one split
        assert split_of_fig.setdefault(r["fig"], r["split"]) == r["split"]


def test_only_infected_figs_get_bgy_boxes(tmp_path):
    rows = _rows(_detect(tmp_path))
    assert all(r["bgy_boxes"] == "0" for r in rows if r["infected"] == "0")
    assert any(int(r["bgy_boxes"]) > 0 for r in rows if r["infected"] == "1")


def test_bgy_box_is_bright_green_yellow_on_uv_frame():
    rng = np.random.default_rng(0)
    spec = sd.make_fig(1, rng, True, 0.0, 1)
    spec.strength = "strong"
    spec.spots = [(0.0, 0.0, True, 0.004)]                  # one spot, centre of the top face
    model = sd.FigModel(spec, 0)
    view = sd.View.make(False, rng)
    frames, mask, spot_vis = sd.render(model, view, 0.0, 0.0, 0.0, False, rng)
    uv = sd.camera(frames, rng)["uv"].astype(float)
    labels = sd.boxes(mask, spot_vis, 12)
    assert [b[0] for b in labels] == [0, 1]
    _, x0, y0, x1, y1 = labels[1]
    spot = uv[y0:y1, x0:x1].reshape(-1, 3).mean(0)          # BGR
    skin = uv[mask & ~spot_vis].reshape(-1, 3).mean(0)
    assert spot[1] > 2 * skin[1] and spot[1] > spot[0]       # green dominates and stands out


def test_spots_on_the_hidden_face_get_no_box():
    rng = np.random.default_rng(0)
    spec = sd.make_fig(1, rng, True, 0.0, 1)
    spec.strength = "strong"
    spec.spots = [(0.0, 0.0, False, 0.004)]                 # underside only
    model = sd.FigModel(spec, 0)
    frames, mask, spot_vis = sd.render(model, sd.View.make(False, rng), 0.0, 0.0, 0.0, False, rng)
    assert [b[0] for b in sd.boxes(mask, spot_vis, 12)] == [0]
    # ... but the camera under the mica sees it
    frames, mask, spot_vis = sd.render(model, sd.View.make(True, rng), 0.0, 0.0, 0.0, False, rng)
    assert [b[0] for b in sd.boxes(mask, spot_vis, 12)] == [0, 1]


def test_segment_task_writes_polygons_inside_the_image(tmp_path):
    out = _generate(tmp_path)
    rows = _rows(out)
    assert "polygons" in (out / "data.yaml").read_text()
    for r in rows:
        label = out / r["image"].replace("/images/", "/labels/").replace(".jpg", ".txt")
        lines = [ln.split() for ln in label.read_text().splitlines()]
        assert sum(ln[0] == "0" for ln in lines) == 1
        assert sum(ln[0] == "1" for ln in lines) == int(r["bgy_boxes"])
        for ln in lines:
            xy = [float(v) for v in ln[1:]]
            assert len(xy) % 2 == 0 and len(xy) >= 6           # at least a triangle
            assert all(0 <= v <= 1 for v in xy)
    assert any(int(r["bgy_boxes"]) > 0 for r in rows)


def test_fig_polygon_follows_the_silhouette():
    rng = np.random.default_rng(0)
    spec = sd.make_fig(1, rng, True, 0.0, 1)
    spec.strength = "strong"
    spec.spots = [(0.0, 0.0, True, 0.004)]
    model = sd.FigModel(spec, 0)
    frames, mask, spot_vis = sd.render(model, sd.View.make(False, rng), 0.0, 0.0, 0.0, False, rng)
    polys = sd.polygons(mask, spot_vis, 12)
    assert [c for c, _ in polys] == [0, 1]
    filled = np.zeros(mask.shape, np.uint8)
    cv2.fillPoly(filled, [polys[0][1].astype(np.int32)], 1)
    iou = (filled.astype(bool) & mask).sum() / (filled.astype(bool) | mask).sum()
    assert iou > 0.95                                           # far tighter than a box


def test_preview_stays_out_of_the_dataset(tmp_path):
    out = _generate(tmp_path, "--preview", "4")
    assert sd.preview_path(out).exists()
    assert not list(out.rglob("*preview*"))


def test_fused_input_is_built_like_the_app():
    rng = np.random.default_rng(1)
    cam = {k: rng.integers(0, 255, (sd.IMG_H, sd.IMG_W, 3), dtype=np.uint8) for k in ("dark", "white", "uv")}
    from afla.imaging import fused_image, subtract_ambient
    expected = fused_image(cam["white"], subtract_ambient(cam["uv"], cam["dark"]))
    assert np.array_equal(sd.model_input(cam, "fused"), expected)
