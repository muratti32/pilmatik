"""Event input of the Pilmatik core: everything that can happen to it."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import Enum


class Sensor(Enum):
    IR1 = "ir1"
    IR2 = "ir2"
    IR3 = "ir3"


class Etiket(Enum):
    PIL = "pil"
    PIL_DEGIL = "pil_degil"
    BOS = "bos"


class TrayPosition(Enum):
    CENTER = 0
    ACCEPT = 45
    REJECT = -45


@dataclass(frozen=True)
class FrameResult:
    label: Etiket
    confidence: float


@dataclass(frozen=True)
class SensorEdge:
    """`blocked` is True when the beam is cut, False when it clears."""

    sensor: Sensor
    blocked: bool


@dataclass(frozen=True)
class ClassificationResult:
    """Answer to one capture request; `istek` is the id the core passed to the camera."""

    frames: tuple[FrameResult, ...]
    istek: int


@dataclass(frozen=True)
class Tick:
    """Clock tick: the core reads the time from the clock port and expires timeouts."""


@dataclass(frozen=True)
class NumaraGirildi:
    """The student submitted a school number on the keypad."""

    okul_no: str


@dataclass(frozen=True)
class AdSoyadGirildi:
    """A new student submitted their name on the keyboard."""

    ad_soyad: str


@dataclass(frozen=True)
class Onayla:
    """Confirm: "Bu benim" on a known number, or "Bilgilerini onayla" on a new one."""


@dataclass(frozen=True)
class YaziyiDuzelt:
    """ "Düzelt" on the registration confirmation: back to name entry, nothing saved."""


@dataclass(frozen=True)
class BenDegilim:
    """ "Bu ben değilim": abandon the sign-in without opening a session."""


@dataclass(frozen=True)
class KapakDegisti:
    """The maintenance cover sensor changed; a HIGH level (also a cut wire) is `acik=True`."""

    acik: bool


@dataclass(frozen=True)
class Bitir:
    """The student ends the session."""


@dataclass(frozen=True)
class PinBelirlendi:
    """First-boot setup: the teacher chose the admin PIN."""

    pin: str


@dataclass(frozen=True)
class SaatAyarlandi:
    """Date and time chosen on the setup or admin screen; `zaman` must be timezone-aware."""

    zaman: datetime


@dataclass(frozen=True)
class YoneticiGirisi:
    """A PIN was typed to open the admin screen."""

    pin: str


@dataclass(frozen=True)
class PinDegistirildi:
    """Admin screen: replace the PIN."""

    yeni_pin: str


@dataclass(frozen=True)
class YoneticidenCik:
    """Leave the admin screen."""


@dataclass(frozen=True)
class Kapat:
    """Admin screen "Kapat": shut the device down cleanly."""


@dataclass(frozen=True)
class SikismaOnayla:
    """Admin screen: the teacher confirms that a jammed throw really dropped."""

    atim_id: int


@dataclass(frozen=True)
class GunlukSinirDegistirildi:
    """Admin screen: set the daily point limit per student."""

    sinir: int


@dataclass(frozen=True)
class YeniDonemBaslat:
    """Admin screen "Yeni dönem başlat": period scores restart, no throw is deleted."""


@dataclass(frozen=True)
class RaporAl:
    """Admin screen "Rapor": write the points CSV to the USB stick."""


@dataclass(frozen=True)
class YedekAl:
    """Admin screen "Yedekle": copy the database to the USB stick now."""


@dataclass(frozen=True)
class OgrenciAra:
    """Admin screen: look a student up by school number to correct the record or cancel throws."""

    okul_no: str


@dataclass(frozen=True)
class AdSoyadDuzeltildi:
    """Admin screen: correct the name of the selected student."""

    ad_soyad: str


@dataclass(frozen=True)
class AtimlariIptalEt:
    """Admin screen: cancel throws of the selected student with a reason; nothing is deleted."""

    atim_idleri: tuple[int, ...]
    gerekce: str


@dataclass(frozen=True)
class SupheliEsikDegistirildi:
    """Admin screen: set the quick-succession rule, `adet` accepts each under `aralik_s` apart."""

    adet: int
    aralik_s: float


@dataclass(frozen=True)
class VeriToplamaBaslat:
    """Admin screen: start the data collection mode for `sinif` and the object `nesne_id`."""

    sinif: Etiket
    nesne_id: str


Event = (
    SensorEdge
    | ClassificationResult
    | Tick
    | NumaraGirildi
    | AdSoyadGirildi
    | Onayla
    | BenDegilim
    | YaziyiDuzelt
    | Bitir
    | KapakDegisti
    | PinBelirlendi
    | SaatAyarlandi
    | YoneticiGirisi
    | PinDegistirildi
    | YoneticidenCik
    | Kapat
    | SikismaOnayla
    | GunlukSinirDegistirildi
    | YeniDonemBaslat
    | RaporAl
    | YedekAl
    | OgrenciAra
    | AdSoyadDuzeltildi
    | AtimlariIptalEt
    | SupheliEsikDegistirildi
    | VeriToplamaBaslat
)
