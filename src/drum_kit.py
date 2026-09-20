"""Drum kits : fichiers JSON associant instruments et chemins de samples."""
from __future__ import annotations

import json
import logging
from pathlib import Path

logger = logging.getLogger(__name__)


class DrumKit:
    def __init__(self, name, samples):
        self.name = name
        self.samples = dict(samples)          # instrument -> chemin wav relatif

    def instruments(self):
        return list(self.samples)


class KitManager:
    def __init__(self, kits_dir):
        self.kits_dir = Path(kits_dir)
        self.kits_dir.mkdir(parents=True, exist_ok=True)
        self.current = None

    def list_kits(self):
        return sorted(path.stem for path in self.kits_dir.glob("*.json"))

    def load(self, name):
        path = self.kits_dir / f"{name}.json"
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ValueError(f"kit illisible: {path}") from exc
        samples = data.get("samples")
        if not isinstance(samples, dict) or not samples:
            raise ValueError(f"kit invalide (pas de 'samples'): {path}")
        self.current = DrumKit(data.get("name", name), samples)
        return self.current


def load_sample_file(path, target_sr):
    """Charge un WAV en RAM : mono float32, resampling linéaire si besoin,
    normalisé. Import local pour garder les tests indépendants de soundfile."""
    import numpy as np
    import soundfile as sf

    data, sr = sf.read(str(path), dtype="float32", always_2d=True)
    mono = data.mean(axis=1).astype(np.float32)
    if sr != target_sr and sr > 0 and mono.size:
        n = max(1, int(round(mono.size * target_sr / sr)))
        x_old = np.linspace(0.0, 1.0, num=mono.size, endpoint=False)
        x_new = np.linspace(0.0, 1.0, num=n, endpoint=False)
        mono = np.interp(x_new, x_old, mono).astype(np.float32)
    peak = float(np.max(np.abs(mono))) if mono.size else 0.0
    if peak > 1.0:
        mono = (mono / peak).astype(np.float32)
    return mono
