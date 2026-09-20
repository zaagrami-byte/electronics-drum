"""Découverte des ports et gestion des deux baguette LEFT / RIGHT."""
from __future__ import annotations

import logging
import threading

from serial.tools import list_ports

from .serial_device import SerialDevice

logger = logging.getLogger(__name__)


class SerialManager:
    def __init__(self, cfg, on_frame, on_state_change=None):
        self.cfg = cfg
        self.on_frame = on_frame
        self.on_state_change = on_state_change
        self._stop = threading.Event()
        self._devices = {}      # port -> SerialDevice
        self._sides = {}        # side ("LEFT"/"RIGHT") -> port
        self._lock = threading.Lock()

    def status(self):
        with self._lock:
            ports = {port: {"side": dev.side, "running": dev.is_alive(),
                            "ok": dev.frames_ok, "bad": dev.frames_bad}
                     for port, dev in self._devices.items()}
            return {"ports": ports, "sides": dict(self._sides)}

    def active(self):
        st = self.status()
        return bool(st["sides"]) or any(p["running"] for p in st["ports"].values())

    def start(self):
        """Ouvre les ports épinglés dans la config, sinon scan automatique."""
        self._stop.clear()
        baud = self.cfg.get("serial", "baudrate", default=115200)
        candidates = [p for p in (self.cfg.get("serial", "left_port", default=""),
                                  self.cfg.get("serial", "right_port", default=""))
                      if p]
        if self.cfg.get("serial", "auto_scan", default=True) or not candidates:
            seen = set(candidates)
            for info in list_ports.comports():
                if info.device not in seen:
                    candidates.append(info.device)
        for port in candidates:
            self._open(port, baud)

    def _open(self, port, baud):
        with self._lock:
            if port in self._devices:
                return
            dev = SerialDevice(
                port, baud,
                on_frame=self._on_frame,
                on_identified=self._on_identified,
                on_state=self._on_state,
                stop_event=self._stop,
                handshake_timeout=self.cfg.get("serial", "handshake_timeout_s",
                                               default=2.0),
            )
            self._devices[port] = dev
        dev.start()
        logger.info("tentative d'ouverture: %s", port)

    def stop(self):
        self._stop.set()
        with self._lock:
            devices = list(self._devices.values())
        for dev in devices:
            dev.join(timeout=1.5)
        with self._lock:
            self._devices.clear()
            self._sides.clear()

    # ---- callbacks internes ----
    def _on_frame(self, frame):
        if self.on_frame:
            self.on_frame(frame)

    def _on_identified(self, side):
        with self._lock:
            if side in self._sides:
                return False                 # ce côté est déjà pris
            self._sides[side] = None
        return True

    def _on_state(self, port, state, info):
        with self._lock:
            if state == "connected":
                self._sides[info] = port
            elif state in ("disconnected", "error", "stopped", "rejected"):
                for side, p in list(self._sides.items()):
                    if p == port:
                        del self._sides[side]
        if self.on_state_change:
            self.on_state_change(port, state, info)
