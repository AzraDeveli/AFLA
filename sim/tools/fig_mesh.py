"""Procedural dried figs: wrinkled, pressed teardrop meshes with a baked skin
texture (golden brown, darker folds, pale sugar bloom).

Everything is drawn on one (theta, phi) grid around the stem - ostiole axis
(x), so wrinkles in the shape and dark folds in the texture always line up.
The mesh stays close to the ellipsoid world_manager.py uses for collision.
"""
from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np

H, W = 256, 512     # texture: theta (stem -> ostiole) x phi
STEP = (4, 2)       # mesh vertex every (theta, phi) texels: coarse along the folds, fine across


def _noise(rng, s_theta: float, s_phi: float) -> np.ndarray:
    """Smooth noise (zero mean, unit variance), seamless around phi."""
    ft, fp = np.fft.fftfreq(H)[:, None], np.fft.rfftfreq(W)[None, :]
    blur = np.exp(-2 * np.pi**2 * ((ft * s_theta) ** 2 + (fp * s_phi) ** 2))
    n = np.fft.irfft2(np.fft.rfft2(rng.standard_normal((H, W))) * blur, s=(H, W))
    return (n - n.mean()) / n.std()


def _smooth(x, lo, hi):
    t = np.clip((x - lo) / (hi - lo), 0, 1)
    return t * t * (3 - 2 * t)


class FigMesh:
    def __init__(self, radii, base, sugar, rng) -> None:
        """radii: collision ellipsoid (m); base: skin colour (0..1 RGB);
        sugar: [(x, y, top?, r)] sugar crusts to paint on the skin."""
        rx, ry, rz = radii
        theta = np.linspace(0, np.pi, H)[:, None]
        phi = (np.arange(W) * 2 * np.pi / W)[None, :]
        # folds run from the stem to the ostiole, fine cross wrinkles between them
        folds = np.exp(-(_noise(rng, 24, 6.5) / 0.42) ** 2)
        fine = np.clip(0.5 - 0.35 * _noise(rng, 7, 3.5), 0, 1.5)
        lumps = _noise(rng, 26, 34)
        body = np.sin(theta) ** 0.8                                # wrinkles fade at both ends
        depth = body * (0.065 * folds + 0.030 * fine) - 0.035 * body * lumps
        r = np.minimum(1 - depth, 1.02)

        st, ct = np.sin(theta), np.cos(theta)
        pear = 1 - 0.10 * _smooth(ct, 0.2, 1.0)                    # narrower towards the stem
        neck = 0.0030 * np.exp(-(theta / 0.15) ** 2)               # short dried stem
        dent = 0.0016 * np.exp(-((np.pi - theta) / 0.22) ** 2)     # ostiole
        sp = np.sin(phi)
        x = rx * np.sign(ct) * np.abs(ct) ** 0.9 * (1 - 0.35 * depth) + neck + dent
        y = ry * st**0.85 * np.cos(phi) * pear * r
        z = rz * st**0.85 * np.sign(sp) * np.abs(sp) ** 0.85 * pear**0.5 * r   # pressed flat
        self.p = np.stack(np.broadcast_arrays(x, y, z), -1)

        # skin
        shade = 1.18 - 0.34 * folds * body - 0.16 * fine * body + 0.07 * _noise(rng, 20, 20)
        shade = shade + 0.035 * _noise(rng, 1.0, 1.0)
        rgb = np.asarray(base)[None, None] * shade[..., None]
        rgb = rgb * (1 + 0.05 * _noise(rng, 35, 45)[..., None] * np.array([0.2, 0.5, 1.6]))
        ends = np.exp(-(theta / 0.16) ** 2) + np.exp(-((np.pi - theta) / 0.13) ** 2)
        rgb = rgb * (1 - 0.6 * np.broadcast_to(ends, (H, W))[..., None])
        bloom = 0.30 * _smooth(_noise(rng, 18, 18) + 0.5 * _noise(rng, 2, 2), 0.2, 2.4) * (1 - 0.6 * folds)
        for sx, sy, top, sr in sugar:
            d = self._dist(sx, sy, top) / sr + 0.18 * _noise(rng, 4, 4)
            crust = 1 - _smooth(d, 0.75, 1.1)
            bloom = np.maximum(bloom, 0.95 * crust * (0.92 + 0.05 * _noise(rng, 1.5, 1.5)))
        bloom = np.clip(bloom, 0, 1)[..., None]
        rgb = rgb * (1 - bloom) + np.array([0.92, 0.92, 0.88]) * bloom
        self.rgb = np.clip(rgb, 0.005, 1) ** (1 / 2.2)             # Gazebo reads textures as sRGB
        self.rng = rng

    def _dist(self, x, y, top):
        """Distance from (x, y), seen from above or below; inf on the other face."""
        d = np.hypot(self.p[..., 0] - x, self.p[..., 1] - y)
        return np.where((self.p[..., 2] > 0) == top, d, np.inf)

    def _grid(self, step):
        """Vertices, normals and uvs; phi is closed with a seam column."""
        rows = np.r_[0:H - 1:step[0], H - 1]
        cols = np.r_[0:W:step[1], 0]
        # normals come from the full grid, so a coarse mesh still shades like the fine one
        dt, dp = np.gradient(self.p, axis=0), np.roll(self.p, -1, 1) - np.roll(self.p, 1, 1)
        n = np.cross(dt, dp)
        n /= np.linalg.norm(n, axis=-1, keepdims=True) + 1e-12
        n[0], n[-1] = (1, 0, 0), (-1, 0, 0)
        p, n = self.p[rows][:, cols], n[rows][:, cols]
        u = (np.r_[0:W:step[1], W] + 0.5) / W
        v = 1 - (rows + 0.5) / H
        uv = np.stack(np.broadcast_arrays(u[None, :], v[:, None]), -1)
        return p, n, uv, rows, cols

    @staticmethod
    def _obj(path: Path, p, n, uv, keep=None) -> None:
        h, w = p.shape[:2]
        i = np.arange(h * w).reshape(h, w) + 1
        a, b, c, d = i[:-1, :-1], i[1:, :-1], i[1:, 1:], i[:-1, 1:]
        tri = np.concatenate([np.stack([a, b, c], -1).reshape(-1, 3), np.stack([a, c, d], -1).reshape(-1, 3)])
        if keep is not None:
            tri = tri[keep.reshape(-1)[tri - 1].all(1)]
        P, N, T = p.reshape(-1, 3), n.reshape(-1, 3), uv.reshape(-1, 2)
        # only the vertices in use
        used, inv = np.unique(tri, return_inverse=True)
        tri = inv.reshape(-1, 3) + 1
        P, N, T = P[used - 1], N[used - 1], T[used - 1]
        with open(path, "w") as fh:
            fh.writelines("v %.6f %.6f %.6f\n" % tuple(v) for v in P)
            fh.writelines("vt %.5f %.5f\n" % tuple(v) for v in T)
            fh.writelines("vn %.4f %.4f %.4f\n" % tuple(v) for v in N)
            fh.writelines("f %d/%d/%d %d/%d/%d %d/%d/%d\n" % tuple(np.repeat(t, 3)) for t in tri)

    def write_skin(self, obj: Path, png: Path) -> None:
        self._obj(obj, *self._grid(STEP)[:3])
        cv2.imwrite(str(png), (self.rgb[..., ::-1] * 255).astype(np.uint8))

    def write_patch(self, obj: Path, x, y, top, r) -> None:
        """Irregular patch of skin around (x, y), lifted 0.15 mm: a mould spot."""
        p, n, uv, rows, cols = self._grid((1, 1))
        d = self._dist(x, y, top) / r + 0.15 * _noise(self.rng, 5, 5)
        self._obj(obj, p + 0.00015 * n, n, uv, keep=d[rows][:, cols] < 1)
