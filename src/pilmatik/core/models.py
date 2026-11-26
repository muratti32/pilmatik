from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import Enum


class AtimSonucu(Enum):
    KABUL = "kabul"
    IADE = "iade"
    SIKISMA = "sikisma"


@dataclass(frozen=True)
class Atim:
    zaman: datetime
    sonuc: AtimSonucu
    ogrenci_no: str | None
    puan_yazildi: bool


class Ekran(Enum):
    ANA = "ana"
    SIKISMA = "sikisma"


@dataclass(frozen=True)
class ScreenState:
    """What the UI must show; the UI holds no rules of its own."""

    ekran: Ekran
    mesaj: str | None
    toplam_pil: int


@dataclass(frozen=True)
class Ayarlar:
    """Tunable values; measured on the prototype, later loaded from the store."""

    min_pil_frames: int = 4
    min_confidence: float = 0.85
    max_capture_attempts: int = 3
    frames_per_capture: int = 5
    min_bos_frames: int = 3
    decision_timeout_s: float = 5.0
    drop_wait_s: float = 3.0
    shake_count: int = 2
    tray_settle_s: float = 0.6
    reject_hold_s: float = 1.0
    message_s: float = 5.0
