"""Parsing du protocole série.

Trame : "L,ax,ay,az,gx,gy,gz" ou "R,..."  (7 champs, entiers bruts int16)
        + "\n". Valeurs brutes MPU6050 : accel 16384 LSB/g (±2 g),
        gyro 131 LSB/(°/s) (±250 °/s).
"""
from __future__ import annotations

from dataclasses import dataclass

EXPECTED_FIELDS = 7
VALID_SIDES = ("L", "R")


class ParseError(ValueError):
    """Ligne invalide ou non traitable."""


@dataclass(slots=True)
class SensorFrame:
    side: str   # "L" ou "R"
    ax: int
    ay: int
    az: int
    gx: int
    gy: int
    gz: int


def parse_line(line) -> SensorFrame:
    """Parse une ligne brute (bytes ou str). Lève ParseError si invalide."""
    if isinstance(line, bytes):
        line = line.decode("ascii", errors="replace")
    line = line.strip()
    if not line:
        raise ParseError("ligne vide")
    if line.startswith(("HELLO", "ERR")):
        raise ParseError("ligne de contrôle, pas une trame")
    parts = line.split(",")
    if len(parts) != EXPECTED_FIELDS:
        raise ParseError(f"nombre de champs invalide: {len(parts)}")
    side = parts[0].strip().upper()
    if side not in VALID_SIDES:
        raise ParseError(f"côté invalide: {side!r}")
    try:
        values = [int(part.strip()) for part in parts[1:]]
    except ValueError as exc:
        raise ParseError(f"valeur non entière: {exc}") from exc
    if any(v < -32768 or v > 32767 for v in values):
        raise ParseError("valeur hors int16")
    return SensorFrame(side, *values)
