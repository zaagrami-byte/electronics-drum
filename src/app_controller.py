"""Orchestrateur de l'application.

Flux :  SerialDevice/SimulationDevice (thread dédié)
          → deque de trames horodatées (par baguette)
            → thread processeur (calibration → détection → vélocité → mapping)
              → AudioEngine.play() (thread-safe, non bloquant)
                → callback PortAudio (mixage temps réel)
L'UI Qt lit un snapshot à ~30 Hz et ne partage aucune structure mutable.
"""
from __future__ import annotations

import logging
import math
import threading
import time
from collections import deque
from pathlib import Path

from . import config_loader
from .audio_engine import AudioEngine
from .calibration import Calibrator
from .drum_kit import KitManager
from .drum_mapper import DrumMapper, side_name
from .hit_detector import HitDetector
from .serial_manager import SerialManager
from .simulation import SimulationDevice
from .velocity import velocity_from_peak

logger = logging.getLogger(__name__)

LSB_G = 16384.0
LSB_DPS = 131.0
SIDES = ("LEFT", "RIGHT")


class StickState:
    def __init__(self):
        self.connected = False
        self.port = ""
        self.hz = 0.0
        self.last_acc_g = 0.0
        self.last_gyro_dps = 0.0
        self.hits = 0
        self.last_velocity = 0
        self.last_instrument = ""
        self.last_hit_ts = 0.0
        self.bad_frames = 0
        self.calibrating = False


class AppController:
    def __init__(self):
        self.base_dir = Path(__file__).resolve().parent.parent
        self.cfg = config_loader.Config(self.base_dir / "config" / "settings.json")
        self._init_logging()
        self.kits = KitManager(self.base_dir / "config" / "kits")
        self.mapper = DrumMapper(self.cfg.get("mapping", default={}))
        self.engine = AudioEngine(
            sample_rate=self.cfg.get("audio", "sample_rate", default=44100),
            blocksize=self.cfg.get("audio", "blocksize", default=128),
            channels=self.cfg.get("audio", "channels", default=2),
            device=self.cfg.get("audio", "device", default=None),
            volume=self.cfg.get("audio", "master_volume", default=0.9),
        )
        self.sticks = {side: StickState() for side in SIDES}
        self._frames = {side: deque(maxlen=8192) for side in SIDES}
        self._events = deque(maxlen=16)          # frappes récentes pour l'UI
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._serial = SerialManager(self.cfg, on_frame=self._on_frame,
                                     on_state_change=self._on_port_state)
        self._sim = {}                            # "L"/"R" -> SimulationDevice
        self._detectors = None
        self._calibrators = {}
        self._processor = None
        self._rate = {side: {"n": 0, "t": time.monotonic()} for side in SIDES}
        self._cfg_dirty = False
        self._last_cfg_save = time.monotonic()

    # ---------- logging ----------
    def _init_logging(self):
        level = getattr(logging,
                        str(self.cfg.get("logging", "level", default="INFO")).upper(),
                        logging.INFO)
        log_file = self.base_dir / self.cfg.get("logging", "file",
                                                default="logs/app.log")
        log_file.parent.mkdir(parents=True, exist_ok=True)
        root = logging.getLogger()
        root.setLevel(level)
        fmt = logging.Formatter("%(asctime)s %(levelname)-7s %(name)s: %(message)s")
        fh = logging.FileHandler(log_file, encoding="utf-8")
        fh.setFormatter(fmt)
        root.addHandler(fh)
        ch = logging.StreamHandler()
        ch.setLevel(logging.WARNING)             # console : warnings et erreurs seulement
        ch.setFormatter(fmt)
        root.addHandler(ch)

    # ---------- cycle de vie ----------
    def start(self):
        self._load_current_kit()
        self._stop.clear()
        self._processor = threading.Thread(target=self._process_loop,
                                           daemon=True, name="processor")
        self._processor.start()
        if self.cfg.get("serial", "auto_scan", default=True):
            self.connect_serial()
        logger.info("contrôleur démarré")

    def shutdown(self):
        self._stop.set()
        self.disconnect_serial()
        self.stop_simulation()
        try:
            self.engine.stop()
        except Exception:
            logger.exception("arrêt audio en échec")
        if self._processor is not None:
            self._processor.join(timeout=1.0)
        self.cfg.save()
        logging.shutdown()

    # ---------- connexion série ----------
    def connect_serial(self):
        self._serial.start()

    def disconnect_serial(self):
        self._serial.stop()

    def _on_frame(self, frame):
        self._frames[side_name(frame.side)].append((time.monotonic(), frame))

    def _on_port_state(self, port, state, info):
        if state == "connected":
            st = self.sticks.get(info)
            if st is not None:
                st.connected = True
                st.port = port
        elif state in ("disconnected", "error", "stopped", "rejected"):
            for st in self.sticks.values():
                if st.port == port:
                    st.connected = False
                    st.port = ""
        logger.info("port %s → %s %s", port, state, info)

    # ---------- simulation ----------
    def start_simulation(self):
        if self._sim:
            return
        for side in ("L", "R"):
            dev = SimulationDevice(side, on_frame=self._on_frame)
            dev.start()
            self._sim[side] = dev
        for side in SIDES:
            self.sticks[side].connected = True
            self.sticks[side].port = "SIM"
        logger.info("mode simulation activé")

    def stop_simulation(self):
        for dev in self._sim.values():
            dev.stop_event.set()
        for dev in self._sim.values():
            dev.join(timeout=1.5)
        self._sim.clear()
        for side, st in self.sticks.items():
            if st.port == "SIM":
                st.connected = False
                st.port = ""
        logger.info("mode simulation arrêté")

    def sim_trigger(self, side_char, strength=0.9):
        dev = self._sim.get(side_char)
        if dev is not None:
            dev.trigger(strength)

    # ---------- audio ----------
    def audio_start(self):
        try:
            self.engine.start()
        except Exception as exc:
            logger.error("impossible de démarrer l'audio: %s", exc)

    def audio_stop(self):
        self.engine.stop()

    def set_volume(self, value):
        self.engine.set_volume(value)
        self.cfg.set("audio", "master_volume", value=value)
        self._cfg_dirty = True

    # ---------- kits ----------
    def _load_current_kit(self):
        name = self.cfg.get("kit", default="default")
        try:
            kit = self.kits.load(name)
        except ValueError as exc:
            logger.error("%s", exc)
            return
        self.engine.load_kit(kit, base_dir=self.base_dir)

    def set_kit(self, name):
        self.cfg.set("kit", value=name)
        self._load_current_kit()
        self._cfg_dirty = True

    # ---------- mapping ----------
    def set_mapping(self, side, instrument):
        try:
            self.mapper.set_instrument(side, instrument)
        except ValueError as exc:
            logger.error("%s", exc)
            return
        self.cfg.set("mapping", side, value=instrument)
        self._cfg_dirty = True

    # ---------- réglages de détection ----------
    def update_detection(self, params):
        """Mise à jour en direct depuis l'UI. params : seuil, sensibilité, etc."""
        live_keys = ("threshold_g", "retrigger_ms", "smoothing", "gyro_gate_dps")
        cfg_keys = live_keys + ("sensitivity", "min_velocity", "max_velocity")
        for det in (self._detectors or {}).values():
            for key in live_keys:
                if key in params:
                    setattr(det, key, float(params[key]))
        for key in cfg_keys:
            if key in params:
                self.cfg.set("detection", key, value=params[key])
        self._cfg_dirty = True

    # ---------- calibration ----------
    def start_calibration(self, window=200):
        if not any(st.connected for st in self.sticks.values()):
            return False
        for side, st in self.sticks.items():
            if st.connected:
                self._calibrators[side] = Calibrator(window)
                st.calibrating = True
        logger.info("calibration démarrée (%d trames par baguette)", window)
        return True

    def _finish_calibration(self, side):
        calib = self._calibrators.pop(side, None)
        offsets = calib.offsets() if calib else None
        if offsets:
            self.cfg.set("calibration", side, value=offsets)
            self._cfg_dirty = True
            logger.info("calibration %s : %s", side, offsets)
        self.sticks[side].calibrating = False

    # ---------- thread processeur ----------
    def _process_loop(self):
        d = lambda key, default: self.cfg.get("detection", key, default=default)
        self._detectors = {
            side: HitDetector(
                threshold_g=d("threshold_g", 0.6),
                retrigger_ms=d("retrigger_ms", 80),
                smoothing=d("smoothing", 0.35),
                min_hit_ms=d("min_hit_ms", 12),
                max_rise_ms=d("max_rise_ms", 60),
                gyro_gate_dps=d("gyro_gate_dps", 0.0),
            )
            for side in SIDES
        }
        while not self._stop.is_set():
            for side in SIDES:
                self._drain_side(side)
            now = time.monotonic()
            if self._cfg_dirty and now - self._last_cfg_save >= 3.0:
                self.cfg.save()
                self._cfg_dirty = False
                self._last_cfg_save = now
            self._stop.wait(0.002)

    def _drain_side(self, side):
        queue = self._frames[side]
        n = 0
        calib_offsets = self.cfg.get("calibration", side, default=None)
        while queue:
            ts, frame = queue.popleft()
            if calib_offsets:
                ax = frame.ax - calib_offsets["ax"]
                ay = frame.ay - calib_offsets["ay"]
                az = frame.az - calib_offsets["az"]
                gx = frame.gx - calib_offsets["gx"]
                gy = frame.gy - calib_offsets["gy"]
                gz = frame.gz - calib_offsets["gz"]
            else:
                ax, ay, az, gx, gy, gz = (frame.ax, frame.ay, frame.az,
                                          frame.gx, frame.gy, frame.gz)
            acc_g = math.sqrt(ax * ax + ay * ay + az * az) / LSB_G
            gyro_dps = math.sqrt(gx * gx + gy * gy + gz * gz) / LSB_DPS
            st = self.sticks[side]
            st.last_acc_g = acc_g
            st.last_gyro_dps = gyro_dps
            calibrator = self._calibrators.get(side)
            if calibrator is not None:
                if calibrator.add(frame):
                    self._finish_calibration(side)
                n += 1
                continue
            detector = self._detectors[side]
            event = detector.update(acc_g, gyro_dps, t_ms=ts * 1000.0)
            n += 1
            if event is not None:
                self._on_hit(side, event)
        if n:
            rate = self._rate[side]
            rate["n"] += n
            now = time.monotonic()
            elapsed = now - rate["t"]
            if elapsed >= 0.5:
                self.sticks[side].hz = rate["n"] / elapsed
                rate["n"] = 0
                rate["t"] = now

    def _on_hit(self, side, event):
        det = self.cfg.get("detection", default={})
        velocity = velocity_from_peak(
            event.peak_g,
            threshold_g=self._detectors[side].threshold_g,
            sensitivity=det.get("sensitivity", 1.0),
            min_v=int(det.get("min_velocity", 20)),
            max_v=int(det.get("max_velocity", 127)),
        )
        instrument = self.mapper.resolve(side)
        st = self.sticks[side]
        st.hits += 1
        st.last_velocity = velocity
        st.last_instrument = instrument
        st.last_hit_ts = time.monotonic()
        self.engine.play(instrument, velocity)      # non bloquant, thread-safe
        with self._lock:
            self._events.append({"side": side, "instrument": instrument,
                                 "velocity": velocity})
        logger.debug("HIT %s → %s (vel=%d, pic=%.2f g)",
                     side, instrument, velocity, event.peak_g)

    # ---------- snapshot pour l'UI (thread-safe) ----------
    def snapshot(self):
        with self._lock:
            events = list(self._events)
            self._events.clear()
        sticks = {}
        for side, st in self.sticks.items():
            sticks[side] = vars(st).copy()
        serial_status = self._serial.status()
        for side, st in sticks.items():
            port = st.get("port", "")
            if port and port in serial_status["ports"]:
                st["bad_frames"] = serial_status["ports"][port]["bad"]
        return {
            "sticks": sticks,
            "events": events,
            "serial": serial_status,
            "simulation": bool(self._sim),
            "audio": {
                "running": self.engine.running,
                "latency_ms": round(self.engine.output_latency * 1000.0, 1),
                "voices": self.engine.active_voices(),
                "xruns": self.engine.xruns,
                "played": self.engine.played,
            },
            "kit": self.kits.current.name if self.kits.current else "",
            "mapping": dict(self.mapper.mapping),
            "calibrated": sorted(self.cfg.get("calibration", default={}).keys()),
        }
