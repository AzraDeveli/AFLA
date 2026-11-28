"""AFLA - Linux-side entry point (Arduino App Lab app / Gazebo simulation).

On the UNO Q, App Lab runs this file. In simulation:
    AFLA_PLATFORM=sim python3 app/python/main.py
"""
from __future__ import annotations

import logging
import os
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from afla.camera import open_camera  # noqa: E402
from afla.config import APP_DIR, Config  # noqa: E402
from afla.detection import make_detector  # noqa: E402
from afla.protocol import Command  # noqa: E402
from afla.platform import detect_platform, get_bridge  # noqa: E402
from afla.sorter import Sorter  # noqa: E402
from afla.storage import RecordStore  # noqa: E402
from afla.web import PanelApi, start_panel  # noqa: E402

log = logging.getLogger("afla")


def main() -> None:
    logging.basicConfig(level=os.environ.get("AFLA_LOG", "INFO"),
                        format="%(asctime)s %(levelname)-7s %(name)s: %(message)s")
    cfg = Config.load()
    platform = detect_platform(cfg.platform)
    log.info("AFLA starting (platform=%s)", platform)

    bridge = get_bridge(cfg, platform)
    camera = open_camera(cfg, platform)
    detector = make_detector(cfg)
    store = RecordStore(cfg.data_dir, platform)
    if cfg.batch_name:
        store.new_batch(cfg.batch_name)
    sorter = Sorter(cfg, bridge, camera, detector, store)
    sorter.attach()

    api = PanelApi(sorter, store, platform, type(detector).__name__)
    start_panel(api, str(APP_DIR / "assets"), cfg.web_port, platform, cfg.media_dir)

    if os.environ.get("AFLA_AUTOSTART", "0") == "1":
        autostart(sorter)

    if platform == "unoq":
        from arduino.app_utils import App

        App.run(user_loop=lambda: time.sleep(1.0))
    else:
        try:
            while True:
                time.sleep(1.0)
        except KeyboardInterrupt:
            log.info("bye")


def autostart(sorter: Sorter) -> None:
    """Send Start once the MCU link answers (used by the simulation launcher)."""

    def run() -> None:
        for _ in range(120):
            if sorter.refresh_status().get("link"):
                sorter.command(Command.START)
                return
            time.sleep(0.5)
        log.error("autostart: MCU never answered")

    threading.Thread(target=run, name="afla-autostart", daemon=True).start()


if __name__ == "__main__":
    main()
