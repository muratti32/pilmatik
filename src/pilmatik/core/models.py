from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import Enum

from pilmatik.core.events import Etiket


class AtimSonucu(Enum):
    KABUL = "kabul"
    IADE = "iade"
    SIKISMA = "sikisma"


@dataclass(frozen=True)
class Ogrenci:
    okul_no: str
    ad_soyad: str
    kayit_zamani: datetime


@dataclass(frozen=True)
class Atim:
    zaman: datetime
    sonuc: AtimSonucu
    ogrenci_no: str | None
    puan_yazildi: bool
    id: int = 0
    iptal_edildi: bool = False
    iptal_gerekce: str | None = None
    iptal_zamani: datetime | None = None
    veri_toplama: bool = False  # thrown in data collection mode: no points, not school battery


class SupheliSebep(Enum):
    HIZLI_ARDISIK = "hizli_ardisik"
    BEKLENMEYEN_IR2 = "beklenmeyen_ir2"


@dataclass(frozen=True)
class Supheli:
    """A cheating sign for the teacher; `atim_id` is the throw behind it, when there is one."""

    zaman: datetime
    sebep: SupheliSebep
    ogrenci_no: str | None
    atim_id: int | None = None
    id: int = 0


@dataclass(frozen=True)
class RaporSatiri:
    okul_no: str
    ad_soyad: str
    donem_puani: int
    toplam_puan: int


@dataclass(frozen=True)
class VeriHedefi:
    """Where the camera saves the 5 frames of one throw in data collection mode."""

    sinif: Etiket
    nesne_id: str
    atim_adi: str


class Ekran(Enum):
    ANA = "ana"
    SIKISMA = "sikisma"
    KIMLIK_ONAY = "kimlik_onay"
    AD_GIRIS = "ad_giris"
    KAYIT_ONAY = "kayit_onay"
    OTURUM = "oturum"
    BAKIMDA = "bakimda"
    HAZNE_DOLU = "hazne_dolu"
    KURULUM_PIN = "kurulum_pin"
    KURULUM_SAAT = "kurulum_saat"
    YONETICI = "yonetici"
    VERI_TOPLAMA = "veri_toplama"


@dataclass(frozen=True)
class ScreenState:
    """What the UI must show; the UI holds no rules of its own."""

    ekran: Ekran
    mesaj: str | None
    toplam_pil: int
    ogrenci_ad_soyad: str | None = None
    donem_puani: int | None = None
    puan_eklendi: bool = False
    simdi: datetime | None = None
    sikisma_atimlari: tuple[Atim, ...] = ()
    hazne_dolu: bool = False
    hazne_dolu_iade: int = 0
    gunluk_sinir: int | None = None
    secili_ogrenci: tuple[str, str] | None = None
    secili_atimlar: tuple[Atim, ...] = ()
    secili_donem_puani: int | None = None
    secili_toplam_puan: int | None = None
    supheli_kayitlari: tuple[Supheli, ...] = ()
    supheli_adet: int | None = None
    supheli_aralik_s: float | None = None
    usb_takili: bool | None = None
    yedek_uyari: str | None = None
    son_yedek: datetime | None = None
    veri_sinif: Etiket | None = None
    veri_nesne_id: str | None = None
    veri_atim_sayisi: int = 0
    okul_no: str | None = None


@dataclass(frozen=True)
class Ayarlar:
    """Tunable values; a value stored in the Ayar table under the field name wins at startup."""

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
    oturum_idle_s: float = 45.0
    yonetici_idle_s: float = 120.0
    pin_scrypt_n: int = 2**14
    hazne_dolu_s: float = 4.0
    buzzer_s: float = 2.0
    gunluk_sinir: int = 30
    supheli_adet: int = 3
    supheli_aralik_s: float = 5.0
    supheli_liste_siniri: int = 50
    yedek_saat: int = 2
    yedek_tekrar_s: float = 600.0
