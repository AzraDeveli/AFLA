#!/usr/bin/env python3
"""Interactive 3D view of the AFLA station (drag to rotate, scroll to zoom).

    python3 hardware/3d/view.py              arm up (top view)
    python3 hardware/3d/view.py --arm 180    arm under the mica tray
    python3 hardware/3d/view.py --arm 90 --tray 30 --png out.png

Exports each part in machine coordinates with OpenSCAD (local or Docker,
like build.sh) into .cache/ and draws them with matplotlib.
"""
import argparse
import struct
import subprocess
import shutil
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
PARTS = {  # name: colour
    "m_tray_frame": "#d9d9d6", "m_shaft": "#b0b0b0", "m_post": "#5a5a5e",
    "m_ir": "#2b2b2b", "m_arm": "#3b4a52", "m_servo_gear": "#e08a2c",
    "m_servos": "#24306e", "m_rail_clean": "#3c8c52", "m_rail_suspect": "#3a5bb0",
    "m_rail_stand": "#6e6e72", "m_belt": "#202020",
}


def openscad(args):
    if shutil.which("openscad"):
        cmd = ["openscad", *args]
    else:
        import os
        cmd = ["docker", "run", "--rm", "-u", f"{os.getuid()}:{os.getgid()}", "-v", f"{HERE}:/w",
               "-w", "/w", "openscad/openscad:latest", "openscad", *args]
    subprocess.run(cmd, cwd=HERE, check=True, capture_output=True)


def read_stl(path):
    data = path.read_bytes()
    if data[:5] == b"solid":  # ASCII
        v = [list(map(float, l.split()[1:4])) for l in data.decode().splitlines() if l.strip().startswith("vertex")]
        return np.array(v).reshape(-1, 3, 3)
    n = struct.unpack("<I", data[80:84])[0]
    rec = np.frombuffer(data[84:84 + n * 50], dtype=np.dtype([("n", "<3f4"), ("v", "<9f4"), ("a", "<u2")]))
    return rec["v"].reshape(-1, 3, 3).astype(float)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--arm", type=float, default=0, help="arm angle, 0 = top, 180 = bottom")
    ap.add_argument("--tray", type=float, default=0, help="tray tilt, + = towards the clean rail")
    ap.add_argument("--png", help="save an image instead of opening a window")
    a = ap.parse_args()

    import matplotlib
    if a.png:
        matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from mpl_toolkits.mplot3d.art3d import Poly3DCollection

    cache = HERE / ".cache"
    cache.mkdir(exist_ok=True)
    light = np.array([0.4, -0.5, 0.8]); light /= np.linalg.norm(light)
    fig = plt.figure(figsize=(11, 8.5))
    ax = fig.add_subplot(projection="3d")
    for name, colour in PARTS.items():
        out = cache / f"{name}_a{a.arm:g}_t{a.tray:g}.stl"
        if not out.exists() or out.stat().st_mtime < (HERE / "afla.scad").stat().st_mtime:
            openscad(["-D", f'part="{name}"', "-D", f"arm_deg={a.arm}", "-D", f"tray_deg={a.tray}",
                      "-o", str(out.relative_to(HERE)), "afla.scad"])
        tri = read_stl(out)
        nrm = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
        nrm /= np.linalg.norm(nrm, axis=1, keepdims=True) + 1e-12
        shade = 0.45 + 0.55 * np.clip(nrm @ light, 0, 1)
        base = np.array(matplotlib.colors.to_rgb(colour))
        ax.add_collection3d(Poly3DCollection(tri, facecolors=np.clip(base * shade[:, None], 0, 1),
                                             linewidths=0, alpha=0.55 if name == "m_belt" else 1))
    ax.set_xlim(-200, 220); ax.set_ylim(-210, 210); ax.set_zlim(-220, 200)
    ax.set_box_aspect((420, 420, 420))
    ax.set_xlabel("x (mm) → direk"); ax.set_ylabel("y (mm) → temiz ray"); ax.set_zlabel("z (mm)")
    ax.view_init(elev=22, azim=-58)
    ax.set_title(f"AFLA muayene istasyonu — kol {a.arm:g}°, tabla {a.tray:g}°")
    if a.png:
        fig.savefig(a.png, dpi=110, bbox_inches="tight")
    else:
        plt.show()


if __name__ == "__main__":
    main()
