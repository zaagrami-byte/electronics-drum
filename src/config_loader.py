"""Chargement / sauvegarde de la configuration JSON (fusion avec les défauts)."""
from __future__ import annotations

import copy
import json
import logging
import threading
from pathlib import Path

logger = logging.getLogger(__name__)

DEFAULT_SETTINGS = {
    "serial": {
        "baudrate": 115200,
        "left_port": "",
        "right_port": "",
        "auto_scan": True,
        "handshake_timeout_s": 2.0,
    },
    "audio": {
        "sample_rate": 44100,
        "blocksize": 128,
        "channels": 2,
        "device": None,
        "master_volume": 0.9,
    },
    "detection": {
        "threshold_g": 0.6,
        "sensitivity": 1.0,
        "retrigger_ms": 80,
        "smoothing": 0.35,
        "min_hit_ms": 12,
        "max_rise_ms": 60,
        "gyro_gate_dps": 0.0,
        "min_velocity": 20,
        "max_velocity": 127,
    },
    "mapping": {"LEFT": "snare", "RIGHT": "hihat_closed"},
    "kit": "default",
    "calibration": {},
    "logging": {"level": "INFO", "file": "logs/app.log"},
}


class Config:
    """Configuration thread-safe, persistante dans un fichier JSON."""

    def __init__(self, path):
        self.path = Path(path)
        self._lock = threading.Lock()
        self.data = self._load()

    def _load(self):
        if self.path.exists():
            try:
                raw = json.loads(self.path.read_text(encoding="utf-8"))
                return self._merge(copy.deepcopy(DEFAULT_SETTINGS), raw)
            except (OSError, json.JSONDecodeError) as exc:
                logger.error("config illisible (%s), défauts utilisés: %s", self.path, exc)
        return copy.deepcopy(DEFAULT_SETTINGS)

    @staticmethod
    def _merge(base, override):
        for key, value in override.items():
            if isinstance(value, dict) and isinstance(base.get(key), dict):
                Config._merge(base[key], value)
            else:
                base[key] = value
        return base

    def get(self, *keys, default=None):
        node = self.data
        for key in keys:
            if not isinstance(node, dict) or key not in node:
                return default
            node = node[key]
        return node

    def set(self, *keys, value):
        if not keys:
            raise ValueError("au moins une clé requise")
        with self._lock:
            node = self.data
            for key in keys[:-1]:
                node = node.setdefault(key, {})
            node[keys[-1]] = value

    def save(self):
        with self._lock:
            try:
                self.path.parent.mkdir(parents=True, exist_ok=True)
                tmp = self.path.with_suffix(".tmp")
                tmp.write_text(json.dumps(self.data, indent=2, ensure_ascii=False),
                               encoding="utf-8")
                tmp.replace(self.path)
            except OSError as exc:
                logger.error("impossible de sauvegarder la config: %s", exc)
