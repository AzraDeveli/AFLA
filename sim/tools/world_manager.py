#!/usr/bin/env python3
"""AFLA world manager - everything in the simulation that is *not* AFLA.

1. Feeder      : spawns procedurally generated figs at the start of the belt
                 (the hopper / singulator of the real machine).
2. Optics      : emulates BGY fluorescence. While the UV LED is on
                 (/afla/sim/uv), fluorescent spots on infected figs become
                 emissive green-yellow, scaled by UV duty and spot strength.
3. Judge       : watches where every fig ends up (clean rail, suspicious rail,
                 lost), compares it with the ground truth and writes
                 sim/results/<run>/figs.csv + summary.json.

Ground truth never leaves this process - the AFLA app only sees pixels.

    python3 sim/tools/world_manager.py --figs 40 --infected 0.3 --seed 1
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import multiprocessing
import random
import signal
import sys
import tempfile
import threading
import time
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from gz.msgs10.boolean_pb2 import Boolean
from gz.msgs10.double_pb2 import Double
from gz.msgs10.entity_factory_pb2 import EntityFactory
from gz.msgs10.entity_pb2 import Entity
from gz.msgs10.material_color_pb2 import MaterialColor
from gz.msgs10.pose_v_pb2 import Pose_V
from gz.msgs10.stringmsg_pb2 import StringMsg
from gz.transport13 import Node

from fig_mesh import FigMesh

# --- geometry (must match sim/worlds/afla_cabin.sdf) -----------------------
SPAWN_X, SPAWN_Z = -0.40, 0.265
SPAWN_CLEAR_X = -0.31          # next fig only when the last one passed this x
TRAY_Z = 0.22                  # tray top = axis of the tray hinge and camera arm
TRAY_X = (-0.0165, 0.066)      # printed frame along the belt (71 mm mica)
TRAY_HALF_Y = 0.04             # printed frame across the belt (80 mm wide)
CLEAN_RAIL_Y, SUSPECT_RAIL_Y = 0.06, -0.06
RAIL_TOP_Z = 0.12              # a fig below this, beyond the rail y, is on that rail
SETTLE_S = 0.8                 # fig must rest on a rail this long to count

# Fluorescence colour (emissive, before the camera's yellow filter). BGY of
# aflatoxin-producing Aspergillus peaks near 490-510 nm.
BGY = (0.45, 1.0, 0.25)
STRENGTHS = {"weak": 0.35, "medium": 0.65, "strong": 1.0}
MAX_SPOTS = 3


@dataclass
class Fig:
    name: str
    infected: bool
    strength: str = ""
    spots: int = 0
    sugar: int = 0
    hidden: bool = False         # spots only on the underside (top view cannot see them)
    sdf: str = field(default="", repr=False)
    y0: float = 0.0
    yaw: float = 0.0
    t_spawn: float = 0.0
    upside_down: bool = False    # lay upside down on the tray while inspected
    outcome: str = ""            # "clean_rail", "suspect_rail", "lost"
    t_done: float = 0.0
    pos: tuple = (0.0, 0.0, 0.0)
    tray_pos: tuple | None = None  # last resting place on the level tray (x, y)
    _since: float = field(default=0.0, repr=False)
    _tray_samples: int = field(default=0, repr=False)
    _tray_flipped: int = field(default=0, repr=False)

    @property
    def spots_down(self) -> bool:
        """Did the spots face the mica (only the bottom view could see them)?"""
        return self.infected and (self.hidden != self.upside_down)
    _where: str = field(default="", repr=False)


def _mean(values) -> float:
    values = list(values)
    return sum(values) / len(values)


def fig_sdf(fig: Fig, rng: random.Random, meshes: Path, seed: int) -> str:
    # Dried figs are pressed flat: ~32-40 mm across, 12-15 mm thick.
    rx, ry = rng.uniform(0.016, 0.020), rng.uniform(0.014, 0.018)
    rz = rng.uniform(0.006, 0.0075)
    # Collision = the flat ellipsoid the wrinkled mesh is built on. It only rests stably
    # on its wide face, like a real pressed fig. (A cylinder rolled and stood
    # on its rim like a wheel; a box could stand on one of its side faces.)
    mass = rng.uniform(0.012, 0.020)
    ixx = mass * (ry**2 + rz**2) / 5
    iyy = mass * (rx**2 + rz**2) / 5
    izz = mass * (rx**2 + ry**2) / 5
    # dried fig skin: golden brown, varying
    base = (rng.uniform(0.42, 0.58), rng.uniform(0.26, 0.36), rng.uniform(0.10, 0.16))
    base = (base[0], min(base[1], 0.66 * base[0]), base[2])  # never olive green

    def surface_point(r_scale, bottom=False):
        a = rng.uniform(0, 2 * math.pi)
        d = math.sqrt(rng.uniform(0, 1)) * r_scale
        return d * rx * math.cos(a), d * ry * math.sin(a), not bottom

    spots = []
    for i in range(fig.spots):
        # Underside spots stay near the centre so the body hides them from the
        # top view (spots near the rim would peek out of the silhouette).
        x, y, top = surface_point(0.35 if fig.hidden else 0.65, bottom=fig.hidden)
        spots.append((x, y, top, rng.uniform(0.0022, 0.0038) * 0.9))
    # Sugar crusts: bright under white light, no fluorescence - a classic
    # false positive for colour-only sorting.
    sugar = [(*surface_point(0.7), rng.uniform(0.0025, 0.0040) * 0.9) for _ in range(fig.sugar)]

    # The look has its own random stream, so a seed keeps giving the same batch.
    mesh = FigMesh((rx, ry, rz), base, sugar, np.random.default_rng([seed, int(fig.name[4:])]))
    skin = meshes / f"{fig.name}.obj"
    mesh.write_skin(skin, skin.with_suffix(".png"))
    visuals = [
        f'<visual name="skin"><geometry><mesh><uri>file://{skin}</uri></mesh></geometry>'
        f'<material><ambient>1 1 1 1</ambient><diffuse>1 1 1 1</diffuse><specular>0.05 0.05 0.05 1</specular>'
        f'<pbr><metal><albedo_map>{skin.with_suffix(".png")}</albedo_map><roughness>0.75</roughness>'
        f'<metalness>0</metalness></metal></pbr></material></visual>']
    # Under white light a BGY spot is only a slightly paler blemish.
    c = tuple(min(1.0, v * 1.15 + 0.04) for v in base)
    for i, spot in enumerate(spots):
        patch = meshes / f"{fig.name}_spot{i}.obj"
        mesh.write_patch(patch, *spot)
        visuals.append(
            f'<visual name="afla_fluo_{fig.strength}_{i}"><geometry><mesh><uri>file://{patch}</uri></mesh></geometry>'
            f'<material><ambient>{c[0]*.6} {c[1]*.6} {c[2]*.6} 1</ambient>'
            f'<diffuse>{c[0]} {c[1]} {c[2]} 1</diffuse><emissive>0 0 0 1</emissive></material></visual>')

    return f"""<?xml version="1.0"?>
<sdf version="1.9"><model name="{fig.name}">
  <link name="body">
    <inertial><mass>{mass}</mass><inertia><ixx>{ixx}</ixx><iyy>{iyy}</iyy><izz>{izz}</izz>
      <ixy>0</ixy><ixz>0</ixz><iyz>0</iyz></inertia></inertial>
    <collision name="col"><geometry><ellipsoid><radii>{rx} {ry} {rz}</radii></ellipsoid></geometry>
      <surface><friction><ode><mu>0.9</mu><mu2>0.9</mu2></ode></friction>
      <bounce><restitution_coefficient>0.05</restitution_coefficient></bounce></surface></collision>
    {''.join(visuals)}
  </link>
</model></sdf>"""


def _gz_request(service: str, msg_type: str, data: bytes, timeout_ms: int) -> bool:
    """Runs in its own process: Node.request() keeps the GIL while it waits, so
    next to the pose / UV subscriptions it can freeze until the timeout.
    The message travels as type name + bytes (gz messages cannot be pickled)."""
    global _request_node
    if "_request_node" not in globals():
        _request_node = Node()
    req_type = {"EntityFactory": EntityFactory, "Entity": Entity}[msg_type]
    ok, rep = _request_node.request(service, req_type.FromString(data), req_type, Boolean, timeout_ms)
    return ok and rep.data


class WorldManager:
    def __init__(self, args) -> None:
        self.args = args
        self.rng = random.Random(args.seed)
        self.world = args.world
        self.node = Node()
        self.requests = ProcessPoolExecutor(1, multiprocessing.get_context("spawn"))
        self.figs: dict[str, Fig] = {}
        self.lock = threading.Lock()
        self.spawned = 0
        self.uv = 0.0
        self.t0 = time.monotonic()
        stamp = time.strftime("%Y%m%d-%H%M%S")
        self.out = Path(args.out) if args.out else Path(args.results) / f"run-{stamp}"
        self.out.mkdir(parents=True, exist_ok=True)
        self.stats_pub = self.node.advertise("/afla/sim/stats", StringMsg)
        # material_color is a topic in Gazebo Harmonic (UserCommands system)
        self._mc_pub = self.node.advertise(f"/world/{self.world}/material_color", MaterialColor)
        self.node.subscribe(Pose_V, f"/world/{self.world}/dynamic_pose/info", self._on_poses)
        self.node.subscribe(Double, "/afla/sim/uv", self._on_uv)
        self.plan = self._make_plan()

    # --- optics -----------------------------------------------------------
    def _on_uv(self, msg) -> None:
        self.uv = max(0.0, min(1.0, msg.data))
        self.apply_fluorescence()

    def apply_fluorescence(self) -> None:
        for strength, k in STRENGTHS.items():
            for i in range(MAX_SPOTS):
                m = MaterialColor()
                m.entity.name = f"afla_fluo_{strength}_{i}"
                m.entity.type = Entity.VISUAL
                m.entity_match = MaterialColor.ALL
                e = self.uv * k
                m.emissive.r, m.emissive.g, m.emissive.b, m.emissive.a = (*[c * e for c in BGY], 1.0)
                self._mc_pub.publish(m)

    # --- feeder -----------------------------------------------------------
    def _make_plan(self) -> list[Fig]:
        """All figs are generated up front, so a seed always gives the same batch."""
        a = self.args
        n_inf = round(a.figs * a.infected)
        infected = [True] * n_inf + [False] * (a.figs - n_inf)
        self.rng.shuffle(infected)
        meshes = Path(tempfile.mkdtemp(prefix="afla-figs-"))  # only Gazebo needs them
        plan = []
        for idx, inf in enumerate(infected):
            fig = Fig(name=f"fig_{idx + 1:04d}", infected=inf)
            if inf:
                fig.strength = self.rng.choices(list(STRENGTHS), weights=[0.25, 0.4, 0.35])[0]
                fig.spots = self.rng.randint(1, MAX_SPOTS)
                fig.hidden = self.rng.random() < a.hidden
            elif self.rng.random() < a.sugar:
                fig.sugar = self.rng.randint(1, 2)
            fig.sdf = fig_sdf(fig, self.rng, meshes, a.seed)
            fig.y0 = self.rng.uniform(-0.008, 0.008)
            fig.yaw = self.rng.uniform(-math.pi, math.pi)
            plan.append(fig)
        return plan

    def spawn_next(self) -> None:
        fig = self.plan[self.spawned]
        fig.t_spawn = time.monotonic() - self.t0
        req = EntityFactory()
        req.sdf = fig.sdf
        req.pose.position.x = SPAWN_X
        req.pose.position.y = fig.y0
        req.pose.position.z = SPAWN_Z
        req.pose.orientation.z, req.pose.orientation.w = math.sin(fig.yaw / 2), math.cos(fig.yaw / 2)
        if not self.requests.submit(_gz_request, f"/world/{self.world}/create", "EntityFactory",
                                    req.SerializeToString(), 2000).result():
            print(f"[world] spawn of {fig.name} failed, retrying", flush=True)
            return
        with self.lock:
            self.figs[fig.name] = fig
        self.spawned += 1
        kind = (f"INFECTED ({fig.strength}, {fig.spots} spot{', underside' if fig.hidden else ''})"
                if fig.infected else '')
        kind = kind or (
            f"clean + {fig.sugar} sugar spot" if fig.sugar else "clean")
        print(f"[world] spawned {fig.name}: {kind}", flush=True)
        self.apply_fluorescence()  # new spots start with the current UV state

    # --- judge ------------------------------------------------------------
    def _on_poses(self, msg) -> None:
        now = time.monotonic()
        with self.lock:
            for p in msg.pose:
                fig = self.figs.get(p.name)
                if fig is None or fig.outcome:
                    continue
                last, fig.pos = fig.pos, (p.position.x, p.position.y, p.position.z)
                x, y, z = fig.pos
                if TRAY_X[0] < x < TRAY_X[1] and abs(y) < TRAY_HALF_Y and TRAY_Z - 0.01 < z < TRAY_Z + 0.02:
                    # on the (level) tray: which face points up?
                    q = p.orientation
                    up_z = 1.0 - 2.0 * (q.x * q.x + q.y * q.y)  # body z-axis, world z part
                    if math.dist(last, fig.pos) < 2e-5:
                        fig.tray_pos = (x, y)
                    fig._tray_samples += 1
                    fig._tray_flipped += up_z < 0
                    fig.upside_down = fig._tray_flipped * 2 > fig._tray_samples
                where = ""
                if z < RAIL_TOP_Z and y > CLEAN_RAIL_Y:
                    where = "clean_rail"
                elif z < RAIL_TOP_Z and y < SUSPECT_RAIL_Y:
                    where = "suspect_rail"
                elif z < -0.05 or abs(x) > 0.5 or abs(y) > 0.3:
                    where = "lost"
                if where != fig._where:
                    fig._where, fig._since = where, now
                elif where and now - fig._since >= SETTLE_S:
                    fig.outcome, fig.t_done = where, now - self.t0

    def finished(self) -> list[Fig]:
        with self.lock:
            return [f for f in self.figs.values() if f.outcome]

    def remove(self, fig: Fig) -> None:
        e = Entity()
        e.name, e.type = fig.name, Entity.MODEL
        self.requests.submit(_gz_request, f"/world/{self.world}/remove", "Entity", e.SerializeToString(), 1000)

    # --- results ----------------------------------------------------------
    def summary(self) -> dict:
        done = self.finished()
        tp = sum(f.infected and f.outcome == "suspect_rail" for f in done)
        fn = sum(f.infected and f.outcome == "clean_rail" for f in done)
        fp = sum(not f.infected and f.outcome == "suspect_rail" for f in done)
        tn = sum(not f.infected and f.outcome == "clean_rail" for f in done)
        lost = sum(f.outcome == "lost" for f in done)
        sugar = [f for f in done if f.sugar]
        down = [f for f in done if f.spots_down and f.outcome != "lost"]
        up = [f for f in done if f.infected and not f.spots_down and f.outcome != "lost"]
        by_strength = {}
        for s in STRENGTHS:
            grp = [f for f in done if f.infected and f.strength == s and f.outcome != "lost"]
            if grp:
                by_strength[s] = round(sum(f.outcome == "suspect_rail" for f in grp) / len(grp), 3)
        rest = [f.tray_pos for f in done if f.tray_pos]
        elapsed = (max((f.t_done for f in done), default=0) - min(
            (f.t_spawn for f in self.figs.values()), default=0)) or 1
        return {
            "figs_spawned": self.spawned,
            "figs_sorted": len(done),
            "infected_caught": tp, "infected_missed": fn,
            "clean_rejected": fp, "clean_passed": tn, "lost": lost,
            "recall": round(tp / (tp + fn), 3) if tp + fn else None,
            "false_reject_rate": round(fp / (fp + tn), 3) if fp + tn else None,
            # spots facing up are seen by the top view, facing down only through the mica
            "recall_spots_up": round(sum(f.outcome == "suspect_rail" for f in up)
                                        / len(up), 3) if up else None,
            "spots_down_caught": f"{sum(f.outcome == 'suspect_rail' for f in down)}/{len(down)}",
            "figs_upside_down": sum(f.upside_down for f in done),
            "sugar_figs_rejected": f"{sum(f.outcome == 'suspect_rail' for f in sugar)}/{len(sugar)}",
            "recall_by_strength": by_strength,
            # 0 = tray origin (hinge/camera axis, where the fig rests); x along the belt, y across it
            "rest_x_mm_min_mean_max": [round(k(p[0] for p in rest) * 1000, 1) for k in (min, _mean, max)] if rest else None,
            "rest_y_mm_min_mean_max": [round(k(p[1] for p in rest) * 1000, 1) for k in (min, _mean, max)] if rest else None,
            "throughput_figs_per_min": round(len(done) / elapsed * 60, 1),
            "targets": {"recall": ">= 0.90", "false_reject_rate": "< 0.05"},
            "seed": self.args.seed,
            "label": self.args.label,
        }

    def write_results(self) -> dict:
        s = self.summary()
        with open(self.out / "figs.csv", "w", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(["name", "infected", "strength", "spots", "underside", "upside_down",
                        "spots_down", "sugar", "tray_x_mm", "tray_y_mm", "outcome", "t_spawn_s", "t_done_s"])
            for f in sorted(self.figs.values(), key=lambda f: f.name):
                w.writerow([f.name, int(f.infected), f.strength, f.spots, int(f.hidden),
                            int(f.upside_down), int(f.spots_down), f.sugar,
                            *(round(v * 1000, 1) for v in f.tray_pos or (math.nan, math.nan)), f.outcome,
                            round(f.t_spawn, 2), round(f.t_done, 2)])
        (self.out / "summary.json").write_text(json.dumps(s, indent=2))
        return s

    # --- main loop --------------------------------------------------------
    def run(self) -> int:
        print(f"[world] feeding {self.args.figs} figs ({sum(f.infected for f in self.plan)} infected), "
              f"results -> {self.out}", flush=True)
        stop = threading.Event()
        signal.signal(signal.SIGINT, lambda *_: stop.set())
        signal.signal(signal.SIGTERM, lambda *_: stop.set())
        time.sleep(1.0)
        last_spawn, removed, last_stats = 0.0, set(), 0.0
        idle_since = time.monotonic()
        while not stop.is_set():
            now = time.monotonic()
            active = [f for f in self.figs.values() if not f.outcome]
            seen = [f for f in active if f.pos != (0.0, 0.0, 0.0)]
            if (self.spawned < self.args.figs and now - last_spawn > 1.0
                    and len(active) < self.args.queue
                    and len(seen) == len(active)        # every fig reported a pose
                    and all(f.pos[0] > SPAWN_CLEAR_X for f in seen)):
                self.spawn_next()
                last_spawn = now
            for f in self.finished():
                if f.name not in removed:
                    removed.add(f.name)
                    ok = "OK " if (f.outcome == "suspect_rail") == f.infected else "ERR"
                    print(f"[world] {ok} {f.name} infected={int(f.infected)} -> {f.outcome}", flush=True)
                    if not self.args.keep:
                        threading.Timer(2.0, self.remove, args=(f,)).start()
            if active:
                idle_since = now
            if now - last_stats > 2.0:
                last_stats = now
                m = StringMsg()
                m.data = json.dumps(self.summary())
                self.stats_pub.publish(m)
            if len(self.finished()) >= self.args.figs:
                break
            if self.spawned >= self.args.figs and now - idle_since > 30:
                break
            time.sleep(0.05)
        s = self.write_results()
        print("[world] SUMMARY " + json.dumps(s), flush=True)
        for t in threading.enumerate():  # pending removals need the request process
            if isinstance(t, threading.Timer):
                t.join()
        return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--world", default="afla")
    ap.add_argument("--figs", type=int, default=30, help="number of figs to feed")
    ap.add_argument("--infected", type=float, default=0.3, help="share of fluorescent figs")
    ap.add_argument("--sugar", type=float, default=0.25, help="share of clean figs with sugar spots")
    ap.add_argument("--hidden", type=float, default=0.1,
                    help="share of infected figs whose spots are only on the underside "
                         "(seen only by the bottom view through the mica)")
    ap.add_argument("--queue", type=int, default=3, help="max figs on the belt at once")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--keep", action="store_true", help="do not delete sorted figs")
    ap.add_argument("--label", default="", help="free text stored in summary.json")
    ap.add_argument("--results", default=str(Path(__file__).resolve().parents[1] / "results"))
    ap.add_argument("--out", default="", help="exact output directory (overrides --results)")
    return WorldManager(ap.parse_args()).run()


if __name__ == "__main__":
    sys.exit(main())
