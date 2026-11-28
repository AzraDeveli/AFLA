"""Panel API - plain functions, shared by both web backends.

GET  /api/status            machine + batch summary + recent events
GET  /api/figs?limit=N      newest fig records of the current batch
GET  /api/batches           all batches with counts
GET  /api/batch.csv?id=N    CSV report of a batch (current if omitted)
POST /api/command?cmd=X     start | stop | reset
POST /api/batch?name=X      start a new batch
GET  /api/live.jpg          newest annotated capture
Fig images are static files under /media/<name>.
"""
from __future__ import annotations

import time

from .. import protocol as P


class PanelApi:
    def __init__(self, sorter, store, platform: str, detector_name: str) -> None:
        self.sorter = sorter
        self.store = store
        self.platform = platform
        self.detector_name = detector_name
        self._status_cache: tuple[float, dict] = (0.0, {})

    def status(self) -> dict:
        now = time.monotonic()
        if now - self._status_cache[0] > 0.3:  # do not flood the MCU
            self._status_cache = (now, dict(self.sorter.refresh_status()))
        return {
            "mcu": self._status_cache[1],
            "batch": self.store.summary(),
            "events": list(self.sorter.events)[:15],
            "latest": self.sorter.latest_info,
            "platform": self.platform,
            "detector": self.detector_name,
            "ambient_subtraction": self.sorter.cfg.ambient_subtraction,
        }

    def figs(self, limit: int = 40) -> list:
        return self.store.figs(limit=int(limit))

    def batches(self) -> list:
        return self.store.batches()

    def batch_csv(self, id: int = 0) -> str:  # noqa: A002 - query parameter name
        return self.store.csv(int(id) or None)

    def command(self, cmd: str) -> dict:
        mapping = {"start": P.Command.START, "stop": P.Command.STOP, "reset": P.Command.RESET}
        if cmd not in mapping:
            return {"ok": False, "error": f"unknown command {cmd}"}
        self.sorter.command(mapping[cmd])
        return {"ok": True}

    def new_batch(self, name: str = "") -> dict:
        return {"ok": True, "batch_id": self.store.new_batch(name)}

    def live_jpeg(self) -> bytes | None:
        return self.sorter.latest_jpeg
