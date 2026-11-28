"""TCP stand-in for Arduino_RouterBridge, used with the Gazebo MCU simulator.

Mirrors the subset of ``arduino.app_utils.Bridge`` that AFLA uses:

    bridge.provide(name, handler)        MCU -> Linux notifications
    bridge.notify(name, *params)         fire-and-forget
    bridge.call(name, *params, timeout)  request / response

Wire format: one JSON object per line.
    {"type": "notify", "method": str, "params": [...]}
    {"type": "call",   "id": int, "method": str, "params": [...]}
    {"type": "result", "id": int, "result": any, "error": str | null}

Like the real Bridge, provided handlers run sequentially on one dedicated
thread, and calling ``call`` from inside a handler raises RuntimeError.
"""
from __future__ import annotations

import itertools
import json
import logging
import queue
import socket
import threading
from typing import Any, Callable

log = logging.getLogger(__name__)


class SimBridge:
    def __init__(self, host: str = "127.0.0.1", port: int = 5555, reconnect_s: float = 0.5):
        self._addr = (host, port)
        self._reconnect_s = reconnect_s
        self._sock: socket.socket | None = None
        self._send_lock = threading.Lock()
        self._handlers: dict[str, Callable[..., Any]] = {}
        self._pending: dict[int, "queue.Queue[dict]"] = {}
        self._ids = itertools.count(1)
        self._inbox: "queue.Queue[dict]" = queue.Queue()
        self._handler_thread_id: int | None = None
        self._stop = threading.Event()
        self.connected = threading.Event()
        threading.Thread(target=self._reader, name="simbridge-rx", daemon=True).start()
        threading.Thread(target=self._dispatch, name="simbridge-handlers", daemon=True).start()

    # --- public API (same names as arduino.app_utils.Bridge) ------------------
    def provide(self, method_name: str, handler: Callable[..., Any]) -> None:
        self._handlers[method_name] = handler

    def unprovide(self, method_name: str) -> None:
        self._handlers.pop(method_name, None)

    def notify(self, method_name: str, *params: Any) -> None:
        self._send({"type": "notify", "method": method_name, "params": list(params)})

    def call(self, method_name: str, *params: Any, timeout: float | None = 10) -> Any:
        if threading.get_ident() == self._handler_thread_id:
            raise RuntimeError("Bridge.call() must not be used inside a provided handler")
        if not self.connected.wait(timeout):
            raise ConnectionError("simulated MCU not connected")
        call_id = next(self._ids)
        box: "queue.Queue[dict]" = queue.Queue(maxsize=1)
        self._pending[call_id] = box
        try:
            self._send({"type": "call", "id": call_id, "method": method_name,
                        "params": list(params)})
            try:
                reply = box.get(timeout=timeout)
            except queue.Empty:
                raise TimeoutError(f"{method_name} timed out") from None
        finally:
            self._pending.pop(call_id, None)
        if reply.get("error"):
            raise ValueError(reply["error"])
        return reply.get("result")

    def close(self) -> None:
        self._stop.set()
        if self._sock:
            self._sock.close()

    # --- internals ------------------------------------------------------------
    def _send(self, msg: dict) -> None:
        data = (json.dumps(msg) + "\n").encode()
        with self._send_lock:
            if self._sock is None:
                return  # dropped, like the real Bridge when disconnected
            try:
                self._sock.sendall(data)
            except OSError:
                pass

    def _reader(self) -> None:
        while not self._stop.is_set():
            try:
                sock = socket.create_connection(self._addr, timeout=2)
            except OSError:
                self._stop.wait(self._reconnect_s)
                continue
            sock.settimeout(None)
            sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            with self._send_lock:
                self._sock = sock
            self.connected.set()
            log.info("connected to simulated MCU at %s:%d", *self._addr)
            try:
                for line in sock.makefile("r", encoding="utf-8"):
                    if line.strip():
                        self._on_message(json.loads(line))
            except (OSError, ValueError) as exc:
                log.warning("sim bridge link error: %s", exc)
            self.connected.clear()
            with self._send_lock:
                self._sock = None
            log.warning("simulated MCU disconnected, retrying")
            self._stop.wait(self._reconnect_s)

    def _on_message(self, msg: dict) -> None:
        kind = msg.get("type")
        if kind == "result":
            box = self._pending.get(msg.get("id"))
            if box is not None:
                box.put(msg)
        elif kind in ("notify", "call"):
            self._inbox.put(msg)

    def _dispatch(self) -> None:
        self._handler_thread_id = threading.get_ident()
        while True:
            msg = self._inbox.get()
            handler = self._handlers.get(msg.get("method"))
            result, error = None, None
            if handler is None:
                error = f"method {msg.get('method')} not provided"
            else:
                try:
                    result = handler(*msg.get("params", []))
                except Exception as exc:  # report, keep serving
                    log.exception("handler %s failed", msg.get("method"))
                    error = str(exc)
            if msg.get("type") == "call":
                self._send({"type": "result", "id": msg.get("id"), "result": result,
                            "error": error})
