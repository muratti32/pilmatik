"""Ports: the only way the core touches hardware, camera, clock and storage.

Sensor edges and classification results flow back in as events.
"""

from __future__ import annotations

from datetime import datetime
from typing import Protocol

from pilmatik.core.events import TrayPosition
from pilmatik.core.models import Atim, Ogrenci, RaporSatiri, Supheli, VeriHedefi


class Hardware(Protocol):
    def move_tray(self, position: TrayPosition) -> None: ...

    def shake_tray(self) -> None: ...

    def buzzer(self, on: bool) -> None: ...


class Camera(Protocol):
    def request_capture(self, istek: int, hedef: VeriHedefi | None = None) -> None:
        """Start capturing and classifying 5 frames; the result arrives as an event carrying
        `istek`, so the core can discard answers to requests it no longer waits for.

        Only with a `hedef` (data collection mode) are the frames also written to disk;
        without one nothing is ever saved."""
        ...


class Clock(Protocol):
    def now(self) -> datetime: ...

    def set_now(self, moment: datetime) -> None:
        """Set the device date and time; `moment` is timezone-aware."""
        ...


class Store(Protocol):
    def kaydet_atim(self, atim: Atim) -> int:
        """Store the throw and return its id."""
        ...

    def sikisma_atimlari(self) -> list[Atim]:
        """Jammed throws still waiting for the teacher, oldest first, with their ids."""
        ...

    def sikisma_onayla(self, atim_id: int) -> None:
        """Turn an unconfirmed jam into an accept; points go to its student, limit ignored."""
        ...

    def toplam_pil_sayisi(self) -> int:
        """Accepted batteries in the bin, data collection mode throws excluded."""
        ...

    def kaydet_ogrenci(self, ogrenci: Ogrenci) -> None: ...

    def ogrenci_bul(self, okul_no: str) -> Ogrenci | None: ...

    def donem_puani(self, okul_no: str) -> int: ...

    def toplam_puan(self, okul_no: str) -> int:
        """Points over all periods, cancelled throws excluded."""
        ...

    def ad_soyad_duzelt(self, okul_no: str, ad_soyad: str) -> None: ...

    def ogrenci_atimlari(self, okul_no: str) -> list[Atim]:
        """Every throw written to the student, cancelled ones included, oldest first."""
        ...

    def atim_iptal(self, okul_no: str, atim_id: int, gerekce: str, zaman: datetime) -> None:
        """Mark the student's throw cancelled; never deletes, and a cancelled throw keeps its
        first reason and time. Points of a cancelled throw leave period and total scores."""
        ...

    def donem_baslat(self, baslangic: datetime) -> None:
        """Open a new period; the latest period row is the current one. Throws are kept."""
        ...

    def rapor_satirlari(self) -> list[RaporSatiri]:
        """Every registered student with period and total points, ordered by school number."""
        ...

    def gunluk_puan(self, okul_no: str, baslangic: datetime, bitis: datetime) -> int:
        """Points written to the student in [baslangic, bitis), cancelled ones excluded."""
        ...

    def son_kabul_zamanlari(self, okul_no: str, adet: int) -> list[datetime]:
        """Times of the student's latest accepted throws (points or not), newest first."""
        ...

    def kaydet_supheli(self, supheli: Supheli) -> None: ...

    def supheli_kayitlari(self, adet: int) -> list[Supheli]:
        """The latest suspicious records, newest first."""
        ...

    def yedek(self) -> bytes:
        """A consistent copy of the whole database as one SQLite file; safe while writes go on."""
        ...

    def ayar_oku(self, anahtar: str) -> str | None: ...

    def ayar_yaz(self, anahtar: str, deger: str) -> None: ...


class Usb(Protocol):
    def takili(self) -> bool: ...

    def yaz(self, dosya_adi: str, icerik: bytes) -> None:
        """Write a file onto the stick; raises OSError when it cannot be written."""
        ...


class Sistem(Protocol):
    def kapat(self) -> None:
        """Shut the device down cleanly (the mock adapter stops the app)."""
        ...
