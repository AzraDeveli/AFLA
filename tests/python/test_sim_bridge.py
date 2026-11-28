import json
import socket
import threading
import time

import pytest

from afla.platform.sim_bridge import SimBridge


def fake_mcu(port_holder, received):
    srv = socket.socket()
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(("127.0.0.1", 0))
    srv.listen(1)
    port_holder.append(srv.getsockname()[1])
    conn, _ = srv.accept()
    # Like the real Bridge, a notification that arrives before the handler is
    # provided is dropped - give the test time to call provide() first.
    time.sleep(0.3)
    f = conn.makefile("rw", encoding="utf-8")
    f.write(json.dumps({"type": "notify", "method": "afla_capture", "params": [1, 0]}) + "\n")
    f.flush()
    for line in f:
        msg = json.loads(line)
        received.append(msg)
        if msg["type"] == "call":
            f.write(json.dumps({"type": "result", "id": msg["id"], "result": "0,0,0,0,0,0,0",
                                "error": None}) + "\n")
            f.flush()


def test_roundtrip():
    port, received = [], []
    threading.Thread(target=fake_mcu, args=(port, received), daemon=True).start()
    while not port:
        time.sleep(0.01)
    got = []
    b = SimBridge("127.0.0.1", port[0])
    b.provide("afla_capture", lambda s, p: got.append((s, p)))
    assert b.connected.wait(3)
    assert b.call("afla_status", timeout=2) == "0,0,0,0,0,0,0"
    b.notify("afla_frame_done", 1, 0)
    deadline = time.time() + 2
    while time.time() < deadline and not (got and any(m["method"] == "afla_frame_done" for m in received)):
        time.sleep(0.01)
    assert got == [(1, 0)]
    assert any(m["method"] == "afla_frame_done" and m["params"] == [1, 0] for m in received)
    b.close()


def test_call_inside_handler_is_refused():
    port, received = [], []
    threading.Thread(target=fake_mcu, args=(port, received), daemon=True).start()
    while not port:
        time.sleep(0.01)
    errors = []
    b = SimBridge("127.0.0.1", port[0])

    def handler(s, p):
        try:
            b.call("afla_status", timeout=0.5)
        except RuntimeError as e:
            errors.append(e)

    b.provide("afla_capture", handler)
    deadline = time.time() + 3
    while time.time() < deadline and not errors:
        time.sleep(0.01)
    assert errors, "call() inside a handler must raise like the real Bridge"
    b.close()
