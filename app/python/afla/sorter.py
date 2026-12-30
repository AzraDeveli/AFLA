"""Linux-side orchestration of one sort cycle.

MCU                                   Linux (this module)
---                                   -------------------
LEDs for phase, wait light_settle
afla_capture(seq, phase, view) --->   grab first fresh frame
                          <-------    afla_frame_done(seq, phase)
... dark, white, uv ...
                                      ambient subtraction + detector + decide
                          <-------    afla_verdict(seq, verdict)
(top view clean: arm swings under the
 mica tray, the same three frames are
 taken with view = bottom and decided
 again)
arm up, tilt tray, level again
afla_sorted(seq, verdict) ------->    store record, update panel

Bridge handlers must return quickly and may not call Bridge.call(), so the
handlers only enqueue work; a worker thread does the camera / model work and
answers with notifications.
"""
from __future__ import annotations

import logging
import queue
import threading
import time
from collections import deque
from pathlib import Path

import cv2
import numpy as np

from . import protocol as P
from .decision import Decision, decide
from .imaging import CaptureSet, annotate, fluorescence_image

log = logging.getLogger(__name__)


class Sorter:
    def __init__(self, cfg, bridge, camera, detector, store) -> None:
        self.cfg = cfg
        self.bridge = bridge
        self.camera = camera
        self.detector = detector
        self.store = store
        self._jobs: "queue.Queue[tuple]" = queue.Queue()
        self._current: CaptureSet | None = None
        self._pending: dict[int, dict] = {}       # seq -> info until afla_sorted
        self._lock = threading.Lock()
        self.mcu = {"state": "UNKNOWN", "fault": "NONE", "running": False}
        self.events: deque = deque(maxlen=50)
        self.latest_jpeg: bytes | None = None
        self.latest_info: dict = {}
        Path(cfg.media_dir).mkdir(parents=True, exist_ok=True)

    # --- wiring ---------------------------------------------------------------
    def attach(self) -> None:
        self.bridge.provide(P.RPC_CAPTURE, self._on_capture)
        self.bridge.provide(P.RPC_SORTED, self._on_sorted)
        self.bridge.provide(P.RPC_EVENT, self._on_event)
        threading.Thread(target=self._worker, name="afla-worker", daemon=True).start()
        threading.Thread(target=self._heartbeat, name="afla-heartbeat", daemon=True).start()

    def command(self, cmd: P.Command) -> None:
        log.info("command %s", cmd.name)
        self.bridge.notify(P.RPC_COMMAND, int(cmd))

    def refresh_status(self) -> dict:
        """Ask the MCU for its status (call from the main loop / web thread only)."""
        try:
            self.mcu.update(P.parse_status(self.bridge.call(P.RPC_STATUS, timeout=1.0)))
            self.mcu["link"] = True
        except Exception as exc:  # link down or MCU busy
            self.mcu["link"] = False
            log.debug("status failed: %s", exc)
        return self.mcu

    # --- Bridge handlers (dedicated thread, must be fast) ---------------------
    def _on_capture(self, seq, phase, view=0) -> None:
        self._jobs.put(("capture", int(seq), P.Phase(int(phase)), P.View(int(view)),
                        time.monotonic()))

    def _on_sorted(self, seq, verdict, flags) -> None:
        self._jobs.put(("sorted", int(seq), P.Verdict(int(verdict)), int(flags)))

    def _on_event(self, event, arg) -> None:
        event, arg = P.Event(int(event)), int(arg)
        if event == P.Event.STATE_CHANGED:
            self.mcu["state"] = P.State(arg).name
            return  # too chatty for the event log
        if event == P.Event.FAULT_RAISED:
            self.mcu["fault"] = P.Fault(arg).name
        elif event == P.Event.FAULT_CLEARED:
            self.mcu["fault"] = "NONE"
        text = event.name
        if event == P.Event.FAULT_RAISED:
            text += f" {P.Fault(arg).name}"
        elif event == P.Event.FRAME_TIMEOUT:
            text += f" {P.Phase(arg).name}"
        else:
            text += f" {arg}"
        self.events.appendleft({"t": time.time(), "text": text})
        log.info("MCU event: %s", text)

    # --- worker ---------------------------------------------------------------
    def _worker(self) -> None:
        while True:
            job = self._jobs.get()
            try:
                if job[0] == "capture":
                    self._capture(*job[1:])
                else:
                    self._sorted(*job[1:])
            except Exception:
                log.exception("job %s failed", job[0])

    def _capture(self, seq: int, phase: P.Phase, view: P.View, requested_at: float) -> None:
        frame = self.camera.grab_fresh(requested_at, self.cfg.frame_guard_ms / 1000,
                                       self.cfg.frame_timeout_ms / 1000)
        if frame is None:
            log.warning("seq %d: no fresh %s frame", seq, phase.name)
            return  # MCU times out and retries / rejects
        cur = self._current
        if cur is None or cur.seq != seq or cur.view != view or phase == P.Phase.DARK:
            self._current = CaptureSet(seq, view=view)
            with self._lock:
                # the bottom view keeps the cycle start of the top view
                self._pending.setdefault(seq, {}).setdefault("t_first", requested_at)
        self._current.frames[phase] = frame.image
        self.bridge.notify(P.RPC_FRAME_DONE, seq, int(phase))
        if phase == P.Phase.UV and self._current.complete():
            self._decide(self._current)

    def _decide(self, cs: CaptureSet) -> None:
        if self.cfg.save_raw:
            self._save_raw(cs)
        t0 = time.monotonic()
        detections = self.detector.detect(cs)
        h, w = cs.white.shape[:2]
        d: Decision = decide(detections, self.cfg.fluo_inside_ratio, self.cfg.reject_if_no_fig,
                             image_center=(w / 2, h / 2))
        self.bridge.notify(P.RPC_VERDICT, cs.seq, int(d.verdict))
        dt = (time.monotonic() - t0) * 1000
        log.info("seq %d %s -> %s (%s, %d fluo, %.0f ms)", cs.seq, cs.view.name.lower(),
                 d.verdict.name, d.reason, d.fluo_regions, dt)
        image = self._save_image(cs, d)
        with self._lock:
            # a bottom-view decision replaces the (clean) top-view one
            self._pending.setdefault(cs.seq, {}).update(
                decision=d, decision_ms=dt, image=image, view=cs.view)

    def _sorted(self, seq: int, verdict: P.Verdict, flags: int) -> None:
        with self._lock:
            info = self._pending.pop(seq, {})
            # forget anything older (figs rejected before a decision)
            for old in [s for s in self._pending if s < seq]:
                self._pending.pop(old)
        d: Decision | None = info.get("decision")
        reason = d.reason if d and not flags & P.SORT_FORCED else "mcu_timeout_or_fault"
        if d and info.get("view") == P.View.BOTTOM:
            reason = "bottom:" + reason
        t_first = info.get("t_first")
        self.store.add_fig(
            seq=seq,
            verdict=verdict.name,
            model_verdict=d.verdict.name if d else "",
            forced=int(bool(flags & P.SORT_FORCED)),
            reason=reason,
            fluo_regions=d.fluo_regions if d else 0,
            max_fluo_conf=d.max_fluo_conf if d else 0.0,
            decision_ms=info.get("decision_ms"),
            cycle_ms=(time.monotonic() - t_first) * 1000 if t_first else None,
            image=info.get("image", ""),
        )

    def _save_image(self, cs: CaptureSet, d: Decision) -> str:
        """Panel / audit image: white frame | fluorescence, with boxes."""
        fluo = fluorescence_image(cs, self.cfg.ambient_subtraction)
        fluo_vis = cv2.convertScaleAbs(fluo, alpha=2.5)
        tag = f"#{cs.seq}" + (" alt" if cs.view == P.View.BOTTOM else "")
        left = annotate(cs.white, [x for x in d.detections if x.label == "fig"], tag)
        right = annotate(fluo_vis, d.detections)
        panel = np.hstack([left, right])
        # verdict bar on top (green = clean, BGY yellow-green = suspicious)
        bar = (60, 140, 50) if d.verdict == P.Verdict.CLEAN else (42, 240, 184)
        cv2.rectangle(panel, (0, 0), (panel.shape[1] - 1, 5), bar, -1)
        ok, jpg = cv2.imencode(".jpg", panel, [cv2.IMWRITE_JPEG_QUALITY, 80])
        if not ok:
            return ""
        self.latest_jpeg = jpg.tobytes()
        self.latest_info = {"seq": cs.seq, "verdict": d.verdict.name, "reason": d.reason,
                            "view": cs.view.name}
        suffix = "_bottom" if cs.view == P.View.BOTTOM else ""
        name = f"fig_{self.store.batch_id}_{cs.seq:06d}{suffix}.jpg"
        Path(self.cfg.media_dir, name).write_bytes(self.latest_jpeg)
        # small thumbnail for the record table (the panel image is ~40 kB)
        thumb = cv2.resize(panel, (192, 72), interpolation=cv2.INTER_AREA)
        cv2.imwrite(str(Path(self.cfg.media_dir, "thumb_" + name)), thumb,
                    [cv2.IMWRITE_JPEG_QUALITY, 75])
        tmp = Path(self.cfg.media_dir, "live.jpg.tmp")
        tmp.write_bytes(self.latest_jpeg)
        tmp.replace(Path(self.cfg.media_dir, "live.jpg"))  # atomic for readers
        self._prune_media()
        return name

    def _save_raw(self, cs: CaptureSet) -> None:
        raw = Path(self.cfg.media_dir, "raw")
        raw.mkdir(parents=True, exist_ok=True)
        for phase, img in cs.frames.items():
            cv2.imwrite(str(raw / f"b{self.store.batch_id}_s{cs.seq:06d}_{cs.view.name.lower()}"
                                  f"_{phase.name.lower()}.png"), img)

    def _prune_media(self) -> None:
        files = sorted(Path(self.cfg.media_dir).glob("fig_*.jpg"), key=lambda p: p.stat().st_mtime)
        for p in files[:-self.cfg.keep_images] if len(files) > self.cfg.keep_images else []:
            p.unlink(missing_ok=True)
            p.with_name("thumb_" + p.name).unlink(missing_ok=True)

    def _heartbeat(self) -> None:
        while True:
            self.bridge.notify(P.RPC_HEARTBEAT)
            time.sleep(self.cfg.heartbeat_s)
