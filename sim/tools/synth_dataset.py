#!/usr/bin/env python3
"""Synthetic fig dataset for Roboflow / YOLO - no Gazebo needed.

Renders the same procedural dried figs as the simulation (fig_mesh.py) on
the cabin tray, under the three lights of a capture cycle (dark, white,
365 nm UV) as the AFLA camera sees them behind its yellow long-pass filter.
Infected figs carry BGY (bright greenish-yellow) fluorescent spots.

Unlike the app's panel images in sim/results/<run>/media, the frames have
nothing drawn on them, and every image comes with exact YOLO labels: the
renderer knows which pixels are fig and which are a *visible* BGY spot, so
nobody has to draw boxes by hand.

    python3 sim/tools/synth_dataset.py --figs 60 --views 8 --zip    # 480 images
    python3 sim/tools/synth_dataset.py --figs 5 --views 2 --preview --out /tmp/look   # quick look

Defaults match the app: polygon labels (YOLO-seg; an Ultralytics *detect*
model trains on them too, using each polygon's box), classes 0 = fig,
1 = fluorescence, and images fused exactly like the app's model input.

Output (Roboflow uploads this folder as a YOLO dataset and keeps the splits):

    <out>/data.yaml
    <out>/{train,valid,test}/images/synth_f0001_v1.jpg
    <out>/{train,valid,test}/labels/synth_f0001_v1.txt   class x1 y1 x2 y2 ... (0..1),
                                                         or class cx cy w h with --task detect
    <out>/manifest.csv     ground truth of every image (infected, strength, ...)
    <out>-preview.jpg      with --preview: contact sheet with the labels drawn,
                           written next to the dataset so it is never uploaded

Splits are made per fig, never per image: all views of one fig land in the
same split, so the test set only holds figs the model has never seen.
"""
from __future__ import annotations

import argparse
import csv
import math
import shutil
import sys
from dataclasses import dataclass, field
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "app" / "python"))
from fig_mesh import FigMesh, _noise, _smooth  # noqa: E402
from afla.imaging import CaptureSet, fluorescence_image, fused_image, to_srgb  # noqa: E402
from afla.protocol import Phase  # noqa: E402

# --- cabin geometry (metres, as in sim/worlds/afla_cabin.sdf) ---------------
TRAY_Z = 0.22                       # tray top; figs rest on the mica
CAM_DIST = 0.10                     # camera above (top view) / below (bottom view) the tray
LED_DX = 0.028                      # white LED at +x, UV LED at -x of the camera
IMG_W, IMG_H, HFOV = 640, 480, 1.1  # the long image side runs along the belt (x)
RIM = (-0.0165, 0.040, -0.040, 0.040)      # printed tray frame: x0, x1, y0, y1
WINDOW = (-0.0135, 0.0285, -0.032, 0.032)  # visible mica window
BELT_X1, BELT_HALF_W = -0.018, 0.034

# --- optics -----------------------------------------------------------------
YELLOW_LONGPASS = np.array([0.12, 0.95, 1.0], np.float32)  # B, G, R - same as GzCamera
UV_VIOLET = np.array([0.85, 0.05, 0.35], np.float32)       # visible tail of a 365 nm LED (BGR)
BGY = np.array([0.25, 1.0, 0.45], np.float32)              # aflatoxin BGY emission (BGR)
SKIN_AUTOFLUO = np.array([0.06, 0.22, 0.45], np.float32)   # dull brown glow of the skin (BGR)
SUGAR_FLUO = np.array([1.0, 0.75, 0.6], np.float32)        # bluish white, mostly filtered out
STRENGTHS = {"weak": 0.35, "medium": 0.65, "strong": 1.0}

SPLITS = ("train", "valid", "test")


@dataclass
class FigSpec:
    idx: int
    infected: bool
    strength: str = ""
    spots: list = field(default_factory=list)   # (x, y, top, r) in fig coordinates
    sugar: list = field(default_factory=list)
    radii: tuple = (0.018, 0.016, 0.007)
    base: tuple = (0.5, 0.3, 0.13)


def make_fig(idx: int, rng: np.random.Generator, infected: bool, sugar_share: float,
             max_spots: int) -> FigSpec:
    """Same size / colour ranges as world_manager.fig_sdf, spots on either face."""
    rx, ry, rz = rng.uniform(0.016, 0.020), rng.uniform(0.014, 0.018), rng.uniform(0.006, 0.0075)
    base = (rng.uniform(0.42, 0.58), rng.uniform(0.26, 0.36), rng.uniform(0.10, 0.16))
    base = (base[0], min(base[1], 0.66 * base[0]), base[2])
    fig = FigSpec(idx, infected, radii=(rx, ry, rz), base=base)

    def surface_point(scale):
        a, d = rng.uniform(0, 2 * math.pi), math.sqrt(rng.uniform(0, 1)) * scale
        return d * rx * math.cos(a), d * ry * math.sin(a)

    if infected:
        fig.strength = str(rng.choice(list(STRENGTHS), p=[0.25, 0.4, 0.35]))
        top = bool(rng.random() < 0.65)   # spots of one fig mostly sit on one face
        for _ in range(int(rng.integers(1, max_spots + 1))):
            face = top if rng.random() < 0.8 else not top
            fig.spots.append((*surface_point(0.7), face, rng.uniform(0.0015, 0.0045)))
    if rng.random() < sugar_share:
        fig.sugar = [(*surface_point(0.7), bool(rng.random() < 0.5), rng.uniform(0.0025, 0.0040))
                     for _ in range(int(rng.integers(1, 3)))]
    return fig


class FigModel:
    """Fig surface as a dense point cloud: position, normal and per-point
    reflectance / fluorescence, ready to be splatted into a camera."""

    def __init__(self, spec: FigSpec, seed: int) -> None:
        rng = np.random.default_rng([seed, spec.idx])
        mesh = FigMesh(spec.radii, spec.base, spec.sugar, rng)
        p, n = mesh.p, self._normals(mesh.p)
        tex = mesh.rgb.astype(np.float32)                       # sRGB, RGB order
        albedo = (tex ** 2.2)[..., ::-1]                         # linear, BGR
        whiteness = np.clip((tex.min(-1) - 0.40) / 0.35, 0, 1)   # sugar bloom / crust
        spot = np.zeros(p.shape[:2], np.float32)
        for x, y, top, r in spec.spots:
            d = mesh._dist(x, y, top) / r + 0.15 * _noise(rng, 5, 5)
            spot = np.maximum(spot, 1 - _smooth(d, 0.7, 1.05))
        # BGY is grainy: brighter specks inside the spot
        speck = np.clip(0.75 + 0.35 * _noise(rng, 2.5, 2.5), 0.3, 1.3)
        mottling = np.clip(1 + 0.25 * _noise(rng, 6, 6), 0.5, 1.5)

        # 2x denser grid so the splats leave no holes at 640x480
        def up(a):
            return cv2.resize(a.astype(np.float32), (a.shape[1] * 2, a.shape[0] * 2),
                              interpolation=cv2.INTER_LINEAR)
        self.p = up(p).reshape(-1, 3)
        n = up(n).reshape(-1, 3)
        self.n = n / (np.linalg.norm(n, axis=1, keepdims=True) + 1e-9)
        self.albedo = up(albedo).reshape(-1, 3)
        self.white = up(whiteness).reshape(-1)
        self.spot = up(spot).reshape(-1)
        self.bgy = (up(spot * speck)).reshape(-1)
        self.autofluo = up(mottling).reshape(-1)
        self.rz = spec.radii[2]
        k = STRENGTHS.get(spec.strength, 0.0)
        self.k = k

    @staticmethod
    def _normals(p):
        dt = np.gradient(p, axis=0)
        dp = np.roll(p, -1, 1) - np.roll(p, 1, 1)
        n = np.cross(dt, dp)
        n /= np.linalg.norm(n, axis=-1, keepdims=True) + 1e-12
        n[0], n[-1] = (1, 0, 0), (-1, 0, 0)
        return n

    def place(self, x, y, yaw, flipped):
        """World points / normals of the fig resting on the mica."""
        p, n = self.p.copy(), self.n.copy()
        if flipped:              # 180 deg about the fig's long axis
            p[:, 1:] *= -1
            n[:, 1:] *= -1
        c, s = math.cos(yaw), math.sin(yaw)
        R = np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]], np.float32)
        lift = -p[:, 2].min()    # lowest point touches the tray
        return p @ R.T + np.array([x, y, TRAY_Z + lift], np.float32), n @ R.T


@dataclass
class View:
    bottom: bool                 # camera under the tray, looking up through the mica
    cam: np.ndarray              # camera position
    f: float

    @classmethod
    def make(cls, bottom: bool, rng: np.random.Generator) -> "View":
        d = CAM_DIST * rng.uniform(0.95, 1.05)
        cam = np.array([rng.normal(0, 0.0015), rng.normal(0, 0.0015),
                        TRAY_Z - d if bottom else TRAY_Z + d], np.float32)
        return cls(bottom, cam, (IMG_W / 2) / math.tan(HFOV / 2))

    def depth(self, pts):
        return (pts[:, 2] - self.cam[2]) if self.bottom else (self.cam[2] - pts[:, 2])

    def project(self, pts):
        z = self.depth(pts)
        u = IMG_W / 2 + self.f * (pts[:, 0] - self.cam[0]) / z
        v = IMG_H / 2 + self.f * (pts[:, 1] - self.cam[1]) / z * (-1 if self.bottom else 1)
        return u, v, z

    def ray_plane(self, z_plane):
        """World x, y where each pixel's ray meets the plane z = z_plane."""
        u, v = np.meshgrid(np.arange(IMG_W) + 0.5, np.arange(IMG_H) + 0.5)
        z = abs(z_plane - self.cam[2])
        x = self.cam[0] + (u - IMG_W / 2) * z / self.f
        y = self.cam[1] + (v - IMG_H / 2) * z / self.f * (-1 if self.bottom else 1)
        return x.astype(np.float32), y.astype(np.float32)

    def leds(self):
        """Positions and aim points of the white and UV LEDs on the camera head."""
        off = 0.003 if self.bottom else -0.003
        white = self.cam + np.array([LED_DX, 0, off], np.float32)
        uv = self.cam + np.array([-LED_DX, 0, off], np.float32)
        return white, uv


def irradiance(pts, normals, led, view: View, cone=(0.6, 1.1)):
    """Spot LED aimed at the tray centre: cos law, cone falloff, 1/d^2."""
    aim = np.array([0.0, 0.0, TRAY_Z], np.float32) - led
    aim /= np.linalg.norm(aim)
    to_led = led - pts
    d = np.linalg.norm(to_led, axis=1, keepdims=True)
    l = to_led / d
    cos_i = np.clip((normals * l).sum(1), 0, 1)
    ang = np.arccos(np.clip(-(l @ aim), -1, 1))
    cone_k = 1 - _smooth(ang, cone[0] / 2, cone[1] / 2)
    return cos_i * cone_k * (CAM_DIST / d[:, 0]) ** 2


def splat(u, v, z, values: list[np.ndarray]):
    """Nearest point wins per pixel (z-buffer); small holes are filled from
    their neighbours. Returns (mask, [buffers])."""
    ui, vi = np.floor(u).astype(np.int64), np.floor(v).astype(np.int64)
    ok = (ui >= 0) & (ui < IMG_W) & (vi >= 0) & (vi < IMG_H) & (z > 0)
    idx = vi[ok] * IMG_W + ui[ok]
    order = np.lexsort((z[ok], idx))
    first = np.unique(idx[order], return_index=True)[1]
    win, pix = np.flatnonzero(ok)[order[first]], idx[order][first]
    mask = np.zeros(IMG_H * IMG_W, np.float32)
    mask[pix] = 1
    mask = mask.reshape(IMG_H, IMG_W)
    filled = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
    weight = cv2.blur(mask, (3, 3))
    out = []
    for val in values:
        ch = 1 if val.ndim == 1 else val.shape[1]
        buf = np.zeros((IMG_H * IMG_W, ch), np.float32)
        buf[pix] = val[win].reshape(-1, ch)
        buf = buf.reshape(IMG_H, IMG_W, ch)
        avg = cv2.blur(buf, (3, 3)).reshape(IMG_H, IMG_W, ch) / np.maximum(weight, 1e-6)[..., None]
        buf = np.where((mask == 0)[..., None] & (filled > 0)[..., None], avg, buf)
        out.append(buf if ch > 1 else buf[..., 0])
    return filled > 0, out


def background(view: View, rng: np.random.Generator, leak_dir: np.ndarray):
    """Albedo of everything around the fig, on the tray plane, plus a mask of
    the mica window (seen through by the bottom camera)."""
    x, y = view.ray_plane(TRAY_Z)
    in_rim = (x > RIM[0]) & (x < RIM[1]) & (y > RIM[2]) & (y < RIM[3])
    in_win = (x > WINDOW[0]) & (x < WINDOW[1]) & (y > WINDOW[2]) & (y < WINDOW[3])
    on_belt = (x < BELT_X1) & (np.abs(y) < BELT_HALF_W)
    alb = np.full((IMG_H, IMG_W, 3), 0.015, np.float32)               # cabin, far away
    belt = 0.07 + 0.015 * cv2.GaussianBlur(rng.standard_normal((IMG_H, IMG_W)).astype(np.float32), (0, 0), 2)
    alb[on_belt & ~in_rim] = np.stack([belt] * 3, -1)[on_belt & ~in_rim]
    petg = np.array([0.66, 0.64, 0.62], np.float32) * rng.uniform(0.85, 1.05)
    alb[in_rim & ~in_win] = petg
    # under (or above) the mica: dark rails / lid with a soft gradient
    grad = 0.03 + 0.03 * (y - WINDOW[2]) / (WINDOW[3] - WINDOW[2])
    alb[in_win] = np.stack([grad * 0.9, grad, grad * 1.1], -1)[in_win]
    return x, y, alb, in_win


def render(model: FigModel, view: View, x, y, yaw, flipped, rng: np.random.Generator):
    """Dark, white and UV frames (uint8 BGR, sRGB) + fig / visible-spot masks."""
    pts, nrm = model.place(x, y, yaw, flipped)
    white_led, uv_led = view.leds()
    # surfaces must face the camera (the far face is hidden by the z-buffer anyway)
    e_white = irradiance(pts, nrm, white_led, view)
    e_uv = irradiance(pts, nrm, uv_led, view)
    leak_dir = np.array([rng.uniform(-0.6, 0.6), rng.uniform(-0.6, 0.6), 1 if not view.bottom else -1],
                        np.float32)
    leak_dir /= np.linalg.norm(leak_dir)
    e_leak = 0.4 + 0.6 * np.clip(nrm @ leak_dir, 0, 1)

    leak_col = np.array([0.55, 0.8, 1.0], np.float32) * rng.uniform(0.006, 0.025)   # warm stray light (BGR)
    white_int = rng.uniform(0.75, 1.1)
    uv_int = rng.uniform(0.8, 1.2)
    a = model.albedo
    dark_lin = a * leak_col * e_leak[:, None]
    white_lin = dark_lin + a * white_int * e_white[:, None] + 0.02 * e_white[:, None] ** 4
    fluo = (BGY * (model.k * 1.6 * model.bgy)[:, None]
            + SKIN_AUTOFLUO * (0.012 * model.autofluo)[:, None] * (1 - model.spot)[:, None]
            + SUGAR_FLUO * (0.025 * model.white)[:, None])
    uv_lin = dark_lin + uv_int * e_uv[:, None] * (0.04 * a * UV_VIOLET + fluo)

    u, v, z = view.project(pts)
    mask, (d_buf, w_buf, uv_buf, spot_buf) = splat(u, v, z, [dark_lin, white_lin, uv_lin,
                                                             model.spot * (model.k > 0)])

    # background on the tray plane, lit by the same lights
    bx, by, alb, in_win = background(view, rng, leak_dir)
    bp = np.stack([bx.ravel(), by.ravel(), np.full(bx.size, TRAY_Z, np.float32)], 1)
    bn = np.tile(np.array([0, 0, -1 if view.bottom else 1], np.float32), (bx.size, 1))
    bw = irradiance(bp, bn, white_led, view).reshape(IMG_H, IMG_W, 1)
    bu = irradiance(bp, bn, uv_led, view).reshape(IMG_H, IMG_W, 1)
    b_dark = alb * leak_col * 0.7
    b_white = b_dark + alb * white_int * bw
    b_uv = b_dark + alb * uv_int * bu * 0.04 * UV_VIOLET
    # lint / dust: faint bluish fluorescence, mostly blocked by the filter (not BGY!)
    if rng.random() < 0.35:
        lint = np.zeros((IMG_H, IMG_W), np.uint8)
        for _ in range(int(rng.integers(1, 4))):
            p0 = (int(rng.integers(150, 490)), int(rng.integers(80, 400)))
            p1 = (p0[0] + int(rng.integers(-25, 25)), p0[1] + int(rng.integers(-25, 25)))
            cv2.line(lint, p0, p1, 255, 1, cv2.LINE_AA)
        b_uv = b_uv + (lint.astype(np.float32) / 255)[..., None] * SUGAR_FLUO * 0.08 * uv_int

    m = mask[..., None]
    frames = {}
    for name, fg, bg in (("dark", d_buf, b_dark), ("white", w_buf, b_white), ("uv", uv_buf, b_uv)):
        lin = np.where(m, fg, bg)
        if view.bottom:   # through the mica: a little loss and a faint veil of LED light
            veil = {"dark": 0.0, "white": 0.012, "uv": 0.004}[name]
            lin = np.where(in_win[..., None], lin * 0.88 + veil, lin)
        frames[name] = lin
    spot_vis = (spot_buf > 0.5) & mask
    return frames, mask, spot_vis


def camera(frames: dict, rng: np.random.Generator) -> dict:
    """Yellow long-pass filter, exposure, focus blur, sensor noise -> uint8 BGR."""
    exposure = rng.uniform(0.85, 1.25)
    sigma = rng.uniform(0.3, 0.9)
    out = {}
    for name, lin in frames.items():
        img = lin * YELLOW_LONGPASS * exposure
        img = cv2.GaussianBlur(img.astype(np.float32), (0, 0), sigma)
        img8 = to_srgb(np.clip(img, 0, 1)).astype(np.int16)
        img8 += rng.normal(0, 255 * 0.004 + rng.uniform(0, 1.5), img8.shape).astype(np.int16)
        out[name] = np.clip(img8, 0, 255).astype(np.uint8)
    return out


def regions(mask: np.ndarray, spot_vis: np.ndarray, min_spot_px: int):
    """Labelled regions as (class, binary mask): the fig, then one per visible
    BGY region (neighbouring specks of one spot are one region, tiny ones
    are skipped)."""
    out = []
    if mask.any():
        out.append((0, mask))
    merged = cv2.dilate(spot_vis.astype(np.uint8), np.ones((5, 5), np.uint8))
    n, lab = cv2.connectedComponents(merged, connectivity=8)
    for i in range(1, n):
        reg = (lab == i) & spot_vis
        if reg.sum() >= min_spot_px:
            out.append((1, reg))
    return out


def boxes(mask: np.ndarray, spot_vis: np.ndarray, min_spot_px: int):
    """YOLO boxes: one per fig, one per visible BGY region."""
    out = []
    for cls, reg in regions(mask, spot_vis, min_spot_px):
        ys, xs = np.nonzero(reg)
        out.append((cls, xs.min(), ys.min(), xs.max() + 1, ys.max() + 1))
    return out


def polygons(mask: np.ndarray, spot_vis: np.ndarray, min_spot_px: int):
    """YOLO segmentation outlines (class, [[x, y], ...] in pixels): the fig's
    silhouette and the outline of every visible BGY region."""
    out = []
    for cls, reg in regions(mask, spot_vis, min_spot_px):
        m = reg.astype(np.uint8)
        if cls == 1:   # one closed outline around the specks of one spot
            m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
        contours, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
        c = max(contours, key=cv2.contourArea)
        c = cv2.approxPolyDP(c, 1.0 if cls == 0 else 0.6, True).reshape(-1, 2)
        if len(c) >= 3:
            out.append((cls, c))
    return out


def seg_line(cls, pts):
    return f"{cls} " + " ".join(f"{x / IMG_W:.6f} {y / IMG_H:.6f}" for x, y in pts)


def yolo_line(cls, x0, y0, x1, y1):
    return (f"{cls} {(x0 + x1) / 2 / IMG_W:.6f} {(y0 + y1) / 2 / IMG_H:.6f} "
            f"{(x1 - x0) / IMG_W:.6f} {(y1 - y0) / IMG_H:.6f}")


def model_input(cam: dict, kind: str) -> np.ndarray:
    """The image the model sees, built with the app's own functions
    (afla.imaging, as in detection/yolo_onnx.py) so training and runtime match."""
    cs = CaptureSet(0)
    cs.frames = {Phase.DARK: cam["dark"], Phase.WHITE: cam["white"], Phase.UV: cam["uv"]}
    if kind == "white":
        return cs.white
    if kind == "uv":
        return cs.uv
    fluo = fluorescence_image(cs)                 # UV - dark on linear light
    if kind == "fluo":
        return fluo
    return fused_image(cs.white, fluo)            # white x 0.6 + fluo x 2.5


def split_of(i: int, n: int, ratios) -> str:
    """Fig i of n -> split; figs are already shuffled."""
    a = round(n * ratios[0])
    b = a + round(n * ratios[1])
    return SPLITS[0] if i < a else SPLITS[1] if i < b else SPLITS[2]


def generate(args) -> Path:
    out = Path(args.out)
    if out.exists() and any(out.iterdir()):
        if not args.overwrite:
            sys.exit(f"{out} is not empty (use --overwrite)")
        shutil.rmtree(out)
    for s in SPLITS:
        (out / s / "images").mkdir(parents=True, exist_ok=True)
        (out / s / "labels").mkdir(parents=True, exist_ok=True)
    names = [n.strip() for n in args.names.split(",")]
    rng = np.random.default_rng(args.seed)
    n_inf = round(args.figs * args.infected)
    infected = rng.permutation([True] * n_inf + [False] * (args.figs - n_inf))
    ratios = [float(r) for r in args.split.split(",")]
    # balance clean / infected figs across the splits
    order = np.concatenate([rng.permutation(np.flatnonzero(infected == k)) for k in (True, False)])
    split = {}
    for k in (True, False):
        ids = [i for i in order if infected[i] == k]
        for j, i in enumerate(ids):
            split[i] = split_of(j, len(ids), ratios)

    rows, previews = [], []
    for i in range(args.figs):
        spec = make_fig(i + 1, rng, bool(infected[i]), args.sugar, args.max_spots)
        model = FigModel(spec, args.seed)
        for k in range(args.views):
            bottom = bool(rng.random() < args.bottom)
            view = View.make(bottom, rng)
            flipped = bool(rng.random() < 0.5)
            x, y = 0.0075 + rng.normal(0, 0.004), rng.normal(0, 0.004)
            frames, mask, spot_vis = render(model, view, x, y, rng.uniform(-math.pi, math.pi), flipped, rng)
            cam = camera(frames, rng)
            img = model_input(cam, args.input)
            labels = boxes(mask, spot_vis, args.min_spot_px)
            if args.task == "segment":
                polys = polygons(mask, spot_vis, args.min_spot_px)
                lines = [seg_line(c, p) for c, p in polys]
            else:
                polys = None
                lines = [yolo_line(*b) for b in labels]
            stem = f"synth_f{spec.idx:04d}_v{k + 1}"
            s = split[i]
            cv2.imwrite(str(out / s / "images" / f"{stem}.jpg"), img, [cv2.IMWRITE_JPEG_QUALITY, 92])
            (out / s / "labels" / f"{stem}.txt").write_text("".join(ln + "\n" for ln in lines))
            if args.raw:
                raw = out / "raw"
                raw.mkdir(exist_ok=True)
                for name, f in cam.items():
                    cv2.imwrite(str(raw / f"{stem}_{name}.png"), f)
            n_bgy = sum(ln.startswith("1 ") for ln in lines)
            rows.append([f"{s}/images/{stem}.jpg", s, spec.idx, int(spec.infected), spec.strength,
                         len(spec.spots), "bottom" if bottom else "top", int(flipped), n_bgy])
            if args.preview and len(previews) < args.preview:
                previews.append(draw(img, labels, names, polys, f"f{spec.idx} v{k + 1} {'INF ' + spec.strength if spec.infected else 'clean'}"))
        print(f"fig {i + 1}/{args.figs} ({'infected ' + spec.strength if spec.infected else 'clean'}) -> {split[i]}",
              flush=True)

    with open(out / "manifest.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["image", "split", "fig", "infected", "strength", "spots", "view", "flipped", "bgy_boxes"])
        w.writerows(rows)
    (out / "data.yaml").write_text(
        "# synthetic AFLA figs (sim/tools/synth_dataset.py) - keep apart from real photos\n"
        f"# labels: {'polygons (YOLO segmentation)' if args.task == 'segment' else 'boxes (YOLO detection)'}\n"
        f"# images: {args.input}\n"
        "train: ../train/images\nval: ../valid/images\ntest: ../test/images\n\n"
        f"nc: {len(names)}\nnames: [{', '.join(names)}]\n")
    if previews:
        cols = 4
        while len(previews) % cols:
            previews.append(np.zeros_like(previews[0]))
        grid = np.vstack([np.hstack(previews[r:r + cols]) for r in range(0, len(previews), cols)])
        cv2.imwrite(str(preview_path(out)), grid, [cv2.IMWRITE_JPEG_QUALITY, 85])
    if args.zip:
        shutil.make_archive(str(out), "zip", out)
    return out


def preview_path(out: Path) -> Path:
    """Next to the dataset, never inside it (it would be uploaded as data)."""
    return out.parent / f"{out.name}-preview.jpg"


def draw(img, labels, names, polys, title):
    vis = cv2.resize(img, (IMG_W // 2, IMG_H // 2))
    for cls, pts in polys or []:
        col = (60, 220, 60) if cls == 0 else (0, 255, 255)
        cv2.polylines(vis, [(pts // 2).astype(np.int32)], True, col, 1, cv2.LINE_AA)
    if polys is not None:
        labels = [(c, *(p.min(0)), *(p.max(0))) for c, p in polys]
    for cls, x0, y0, x1, y1 in labels:
        col = (60, 220, 60) if cls == 0 else (0, 255, 255)
        if polys is None:
            cv2.rectangle(vis, (int(x0 / 2), int(y0 / 2)), (int(x1 / 2), int(y1 / 2)), col, 1)
        cv2.putText(vis, names[cls], (int(x0 / 2), max(10, int(y0 / 2) - 3)), cv2.FONT_HERSHEY_SIMPLEX, 0.35, col, 1)
    cv2.putText(vis, title, (6, 16), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 255, 255), 1, cv2.LINE_AA)
    return vis


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--figs", type=int, default=60, help="number of different figs")
    ap.add_argument("--views", type=int, default=8, help="images per fig (new pose / side / light each)")
    ap.add_argument("--infected", type=float, default=0.5, help="share of figs with BGY spots")
    ap.add_argument("--sugar", type=float, default=0.3, help="share of figs with sugar crusts (hard negatives)")
    ap.add_argument("--max-spots", type=int, default=3)
    ap.add_argument("--bottom", type=float, default=0.25, help="share of views from below, through the mica")
    ap.add_argument("--input", choices=["fused", "fluo", "uv", "white"], default="fused",
                    help="image written to images/: fused = the app's model input (white x 0.6 + "
                         "(UV - dark) x 2.5, AFLA_MODEL_INPUT=fused), fluo = UV - dark, uv = raw UV frame")
    ap.add_argument("--task", choices=["detect", "segment"], default="segment",
                    help="detect = YOLO boxes (Object Detection project), "
                         "segment = YOLO polygons (Instance Segmentation project)")
    ap.add_argument("--names", default="fig,fluorescence",
                    help="class names for id 0 and 1, as the app expects them. Keep them in "
                         "alphabetical order: Roboflow renumbers classes alphabetically on export")
    ap.add_argument("--split", default="0.7,0.15,0.15", help="train,valid,test share of figs")
    ap.add_argument("--min-spot-px", type=int, default=12, help="smaller visible spots get no box")
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--raw", action="store_true", help="also keep the dark / white / uv frames as PNG")
    ap.add_argument("--preview", type=int, nargs="?", const=16, default=0,
                    help="write preview.jpg with the first N labelled images (default 16)")
    ap.add_argument("--zip", action="store_true", help="also write <out>.zip for upload")
    ap.add_argument("--out", default=str(Path(__file__).resolve().parents[1] / "results" / "synth"))
    ap.add_argument("--overwrite", action="store_true")
    out = generate(ap.parse_args(argv))
    print(f"dataset -> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
