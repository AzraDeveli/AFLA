"""Web panel backends.

* UNO Q: Arduino App Lab WebUI brick (serves /app/assets, exposes the API).
* Elsewhere: a small threaded stdlib HTTP server with the same routes, so
  the very same assets/index.html works in simulation.
"""
from __future__ import annotations

import json
import logging
import mimetypes
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from .api import PanelApi

log = logging.getLogger(__name__)


def start_panel(api: PanelApi, assets_dir: str, port: int, platform: str, media_dir: str):
    if platform == "unoq":
        return _start_webui(api, port)
    return _start_stdlib(api, assets_dir, port, media_dir)


# --- UNO Q: WebUI brick ------------------------------------------------------
def _start_webui(api: PanelApi, port: int):
    from arduino.app_bricks.web_ui import WebUI

    # Static files (index.html, media/) are served from /app/assets.
    ui = WebUI(port=port)
    ui.expose_api("GET", "/api/status", api.status)
    ui.expose_api("GET", "/api/figs", api.figs)
    ui.expose_api("GET", "/api/batches", api.batches)
    ui.expose_api("GET", "/api/batch.csv", api.batch_csv)
    ui.expose_api("POST", "/api/command", api.command)
    ui.expose_api("POST", "/api/batch", api.new_batch)
    # The newest capture is written to assets/media/live.jpg by the Sorter,
    # so the page shows it through a plain static URL on both backends.
    return ui


# --- simulation / desktop: stdlib server --------------------------------------
def _start_stdlib(api: PanelApi, assets_dir: str, port: int, media_dir: str):
    assets = Path(assets_dir).resolve()
    media = Path(media_dir).resolve()
    routes_get = {
        "/api/status": api.status,
        "/api/figs": api.figs,
        "/api/batches": api.batches,
    }
    routes_post = {"/api/command": api.command, "/api/batch": api.new_batch}

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt, *args):  # quiet
            log.debug("http: " + fmt, *args)

        def _send(self, code: int, body: bytes, ctype: str, cache: bool = False) -> None:
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            # fig images never change once written: let the browser keep them
            self.send_header("Cache-Control", "max-age=86400, immutable" if cache else "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _json(self, obj, code: int = 200) -> None:
            self._send(code, json.dumps(obj).encode(), "application/json")

        def _args(self) -> dict:
            return {k: v[-1] for k, v in parse_qs(urlparse(self.path).query).items()}

        def do_GET(self):  # noqa: N802
            path = urlparse(self.path).path
            try:
                if path in routes_get:
                    return self._json(routes_get[path](**self._args()))
                if path == "/api/batch.csv":
                    body = api.batch_csv(**self._args()).encode()
                    self.send_response(200)
                    self.send_header("Content-Type", "text/csv; charset=utf-8")
                    self.send_header("Content-Disposition", "attachment; filename=afla_batch.csv")
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                    return
                if path == "/api/live.jpg":
                    jpg = api.live_jpeg()
                    return self._send(200, jpg, "image/jpeg") if jpg else self._send(204, b"", "text/plain")
                return self._static(path)
            except TypeError as exc:
                return self._json({"error": str(exc)}, 400)

        def do_POST(self):  # noqa: N802
            path = urlparse(self.path).path
            if path not in routes_post:
                return self._json({"error": "not found"}, 404)
            try:
                return self._json(routes_post[path](**self._args()))
            except TypeError as exc:
                return self._json({"error": str(exc)}, 400)

        def _static(self, path: str):
            root = assets
            rel = "index.html" if path in ("", "/") else path.lstrip("/")
            if rel.startswith("media/"):
                # media_dir may live outside assets (e.g. per-run in simulation)
                root, rel = media, rel[len("media/"):]
            target = (root / rel).resolve()
            if root not in target.parents:
                return self._send(403, b"forbidden", "text/plain")
            if not target.is_file():
                return self._send(404, b"not found", "text/plain")
            ctype = mimetypes.guess_type(target.name)[0] or "application/octet-stream"
            cache = root == media and target.name != "live.jpg"
            return self._send(200, target.read_bytes(), ctype, cache)

    server = ThreadingHTTPServer(("0.0.0.0", port), Handler)
    threading.Thread(target=server.serve_forever, name="panel-http", daemon=True).start()
    log.info("panel on http://localhost:%d", port)
    return server
