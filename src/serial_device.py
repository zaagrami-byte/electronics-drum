"""Lecture série : un thread dédié par port, sans jamais bloquer l'UI.

Cycle : ouvrir le port → identifier la baguette (bannière HELLO ou préfixe
des trames) → boucle de lecture continue → en cas de déconnexion, backoff
exponentiel et reconnexion automatique tant que le manager n'arrête pas.
"""
from __future__ import annotations

import logging
import threading
import time

import serial
from serial import SerialException

from .sensor_parser import ParseError, parse_line

logger = logging.getLogger(__name__)


class SerialDevice(threading.Thread):
    def __init__(self, port, baudrate=115200, on_frame=None,
                 on_identified=None, on_state=None, stop_event=None,
                 handshake_timeout=2.0):
        super().__init__(daemon=True, name=f"serial:{port}")
        self.port = port
        self.baudrate = int(baudrate)
        self.on_frame = on_frame              # callable(SensorFrame)
        self.on_identified = on_identified    # callable(side)->bool accepté ?
        self.on_state = on_state              # callable(port, state, info)
        self.stop_event = stop_event or threading.Event()
        self.handshake_timeout = float(handshake_timeout)
        self.side = None
        self.frames_ok = 0
        self.frames_bad = 0

    def _state(self, state, info=""):
        if self.on_state:
            try:
                self.on_state(self.port, state, info)
            except Exception:
                logger.exception("callback on_state en échec")

    def run(self):
        backoff = 1.0
        while not self.stop_event.is_set():
            try:
                with serial.Serial(self.port, self.baudrate, timeout=0.2) as ser:
                    self._state("handshake")
                    side = self._identify(ser)
                    if side is None:
                        self._state("error", "baguette non identifiée")
                        return            # ce port n'est pas une baguette
                    if self.on_identified and not self.on_identified(side):
                        self._state("rejected", f"side {side} déjà connecté")
                        return
                    self.side = side
                    self._state("connected", side)
                    backoff = 1.0
                    self._read_loop(ser)
            except SerialException as exc:
                self.side = None
                self._state("disconnected", str(exc))
            except Exception:
                logger.exception("erreur inattendue sur %s", self.port)
                self._state("error", "exception inattendue")
            if self.stop_event.wait(timeout=backoff):
                break
            backoff = min(backoff * 2.0, 5.0)
        self._state("stopped")

    def _identify(self, ser):
        """Détermine LEFT/RIGHT : bannière HELLO, sinon vote sur le préfixe."""
        deadline = time.monotonic() + self.handshake_timeout
        votes = {"L": 0, "R": 0}
        banner = None
        buf = b""
        while time.monotonic() < deadline and not self.stop_event.is_set():
            try:
                waiting = ser.in_waiting
            except SerialException:
                raise
            chunk = ser.read(waiting or 1)
            if not chunk:
                continue
            buf += chunk
            while b"\n" in buf:
                raw, buf = buf.split(b"\n", 1)
                text = raw.decode("ascii", errors="replace").strip()
                if text.startswith("HELLO"):
                    banner = text            # "HELLO LEFT" / "HELLO RIGHT"
                    continue
                try:
                    frame = parse_line(raw)
                except ParseError:
                    continue
                votes[frame.side] += 1
        if banner and "LEFT" in banner:
            return "LEFT"
        if banner and "RIGHT" in banner:
            return "RIGHT"
        if votes["L"] >= 3 and votes["L"] > votes["R"]:
            return "LEFT"
        if votes["R"] >= 3 and votes["R"] > votes["L"]:
            return "RIGHT"
        return None

    def _read_loop(self, ser):
        buf = b""
        while not self.stop_event.is_set():
            try:
                waiting = ser.in_waiting
            except SerialException:
                raise                          # port débranché → reconnexion
            chunk = ser.read(waiting or 1)
            if not chunk:
                continue
            buf += chunk
            while b"\n" in buf:
                raw, buf = buf.split(b"\n", 1)
                if not raw.strip():
                    continue
                try:
                    frame = parse_line(raw)
                except ParseError:
                    self.frames_bad += 1
                    continue
                self.frames_ok += 1
                if self.on_frame:
                    try:
                        self.on_frame(frame)
                    except Exception:
                        logger.exception("callback on_frame en échec")
