"""Bridge protocol shared with the MCU sketch.

Mirror of app/sketch/src/afla/types.h and protocol.h - keep them in sync.
docs/protocol.md explains the message flow.
"""
from __future__ import annotations

from enum import IntEnum

PROTOCOL_VERSION = 2

# Linux -> MCU (provided by the sketch). All are fire-and-forget notifies
# except STATUS, because Bridge handlers on the Linux side must not block on
# Bridge.call().
RPC_COMMAND = "afla_command"
RPC_FRAME_DONE = "afla_frame_done"
RPC_VERDICT = "afla_verdict"
RPC_HEARTBEAT = "afla_heartbeat"
RPC_STATUS = "afla_status"

# MCU -> Linux (provided here).
RPC_CAPTURE = "afla_capture"
RPC_SORTED = "afla_sorted"
RPC_EVENT = "afla_event"


class Phase(IntEnum):
    DARK = 0
    WHITE = 1
    UV = 2


class View(IntEnum):
    """Side of the fig the camera arm looks at (bottom = through the mica)."""
    TOP = 0
    BOTTOM = 1


class Verdict(IntEnum):
    NONE = 0
    CLEAN = 1
    SUSPICIOUS = 2


class State(IntEnum):
    IDLE = 0
    FEEDING = 1
    SETTLING = 2
    ILLUMINATING = 3
    AWAIT_FRAME = 4
    AWAIT_VERDICT = 5
    SORTING = 6
    RETURNING = 7
    FAULT = 8
    ARM_MOVING = 9


class Fault(IntEnum):
    NONE = 0
    LID_OPEN = 1
    ESTOP = 2
    TRAY_JAM = 3


class Command(IntEnum):
    START = 1
    STOP = 2
    RESET = 3


class Event(IntEnum):
    STATE_CHANGED = 1
    FAULT_RAISED = 2
    FAULT_CLEARED = 3
    FEED_EMPTY = 4
    FRAME_TIMEOUT = 5
    VERDICT_TIMEOUT = 6
    UV_PULSE_CAPPED = 7
    HOST_LOST = 8
    STALE_MESSAGE = 9


SORT_FORCED = 1 << 0


def parse_status(text: str) -> dict:
    """Parse the afla_status() reply "state,fault,seq,run,clean,susp,forced"."""
    parts = [int(p) for p in str(text).split(",")]
    state, fault, seq, run, clean, susp, forced = parts[:7]
    return {
        "state": State(state).name,
        "fault": Fault(fault).name,
        "seq": seq,
        "running": bool(run),
        "clean": clean,
        "suspicious": susp,
        "forced": forced,
    }
