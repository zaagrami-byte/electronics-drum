"""Association baguette (LEFT/RIGHT) → instrument."""
from __future__ import annotations

INSTRUMENTS = ["snare", "kick", "hihat_closed", "hihat_open",
               "tom", "crash", "ride"]
DEFAULT_MAPPING = {"LEFT": "snare", "RIGHT": "hihat_closed"}
SIDE_NAMES = {"L": "LEFT", "R": "RIGHT"}


def side_name(code):
    return SIDE_NAMES.get(str(code).upper(), "LEFT")


class DrumMapper:
    def __init__(self, mapping=None):
        base = dict(DEFAULT_MAPPING)
        if mapping:
            for side, inst in mapping.items():
                if side in base and inst in INSTRUMENTS:
                    base[side] = inst
        self.mapping = base

    def set_instrument(self, side, instrument):
        if side not in self.mapping:
            raise ValueError(f"côté invalide: {side!r}")
        if instrument not in INSTRUMENTS:
            raise ValueError(f"instrument invalide: {instrument!r}")
        self.mapping[side] = instrument

    def resolve(self, side):
        return self.mapping.get(side, "snare")
