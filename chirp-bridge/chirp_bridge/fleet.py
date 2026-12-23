"""The bridge's cameras, changeable while it runs (the web page adds, edits and
removes them). Cameras from bridge.yaml or environment variables are "file"
cameras: shown on the page, changed only in the file."""
from __future__ import annotations

import json
import logging
import os
import threading
import time
import uuid
from typing import Dict, Optional

logger = logging.getLogger("chirp_bridge.fleet")


def write_private(path: str, data: dict) -> None:
    tmp = path + ".tmp"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        json.dump(data, f, indent=1)
    os.replace(tmp, path)


class Store:
    """DATA_DIR/bridge.json (0600): page password hash, Chirp server and
    bridge key, and the page's cameras (their addresses never leave here)."""

    def __init__(self, data_dir: str):
        self.path = os.path.join(data_dir, "bridge.json")
        os.makedirs(data_dir, exist_ok=True)
        try:
            with open(self.path) as f:
                self.data = json.load(f)
        except (OSError, ValueError):
            self.data = {}
        self.data.setdefault("cameras", [])
        self.data.setdefault("speech_filter", True)
        self.lock = threading.RLock()

    def save(self) -> None:
        with self.lock:
            write_private(self.path, self.data)

    def camera(self, cam_id: str) -> Optional[dict]:
        return next((c for c in self.data["cameras"] if c["id"] == cam_id), None)


class Fleet:
    """Running CameraStations by id. The main loop ticks them; the page edits them."""

    def __init__(self, make_station):
        self.make_station = make_station          # (cfg dict) -> CameraStation
        self.stations: Dict[str, object] = {}
        self.sources: Dict[str, str] = {}         # id -> "page" | "file"
        self.lock = threading.RLock()
        self.started = time.time()

    def add(self, cfg: dict, source: str = "page") -> object:
        cam_id = cfg.get("id") or str(uuid.uuid4())
        st = self.make_station(cfg)
        st.paused = bool(cfg.get("paused"))
        st.cam_id = cam_id
        with self.lock:
            old = self.stations.pop(cam_id, None)
            self.stations[cam_id] = st
            self.sources[cam_id] = source
        if old:
            old.stop()
        threading.Thread(target=self._bring_up, args=(st,), daemon=True, name=f"up-{cfg.get('name')}").start()
        return st

    @staticmethod
    def _bring_up(st) -> None:
        try:
            st.pair()
        except Exception as e:  # noqa: BLE001
            logger.warning("%s: %s (will still try to upload)", st.name, e)
        st.check_stream()
        st.apply_schedule()

    def remove(self, cam_id: str) -> None:
        with self.lock:
            st = self.stations.pop(cam_id, None)
            self.sources.pop(cam_id, None)
        if st:
            st.stop()

    def snapshot(self) -> list:
        with self.lock:
            return list(self.stations.items())

    def get(self, cam_id: str):
        with self.lock:
            return self.stations.get(cam_id)

    def tick(self, n: int) -> None:
        """Every 5 s: schedules; check-ins every 10 s for 5 minutes, then every minute."""
        items = self.snapshot()
        for _, st in items:
            st.apply_schedule()
        if n % (2 if time.time() - self.started < 300 else 12) == 0:
            for _, st in items:
                st.heartbeat()

    def stop_all(self) -> None:
        for _, st in self.snapshot():
            st.stop()
