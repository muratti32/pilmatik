from __future__ import annotations

import csv
import io
import re
from collections.abc import Callable
from dataclasses import dataclass, fields, replace
from datetime import datetime, timedelta
from enum import Enum
from itertools import pairwise
from typing import Any

from pilmatik.core.events import (
    AdSoyadDuzeltildi,
    AdSoyadGirildi,
    AtimlariIptalEt,
    BenDegilim,
    Bitir,
    ClassificationResult,
    Etiket,
    Event,
    FrameResult,
    GunlukSinirDegistirildi,
    KapakDegisti,
    Kapat,
    NumaraGirildi,
    OgrenciAra,
    Onayla,
    PinBelirlendi,
    PinDegistirildi,
    RaporAl,
    SaatAyarlandi,
    Sensor,
    SensorEdge,
    SikismaOnayla,
    SupheliEsikDegistirildi,
    Tick,
    TrayPosition,
    VeriToplamaBaslat,
    YaziyiDuzelt,
    YedekAl,
    YeniDonemBaslat,
    YoneticidenCik,
    YoneticiGirisi,
)
from pilmatik.core.models import (
    Atim,
    AtimSonucu,
    Ayarlar,
    Ekran,
    Ogrenci,
    ScreenState,
    Supheli,
    SupheliSebep,
    VeriHedefi,
)
from pilmatik.core.pin import PinOzetiBozuk, gecerli_pin, ozet_uret, pin_dogru
from pilmatik.core.ports import Camera, Clock, Hardware, Sistem, Store, Usb

__all__ = ["Ekran", "Pilmatik", "ScreenState"]

MSG_REJECTED = "Bu kabul edilmiyor"
MSG_NOT_ME = "Öğretmenine başvur"
MSG_BAKIMDA = "Bakımda"
MSG_HAZNE_DOLU = "Hazne dolu, öğretmene haber ver"
MSG_YANLIS_PIN = "Yanlış PIN"
MSG_PIN_BOZUK = "PIN kaydı bozuk, kurulumu yeniden yapın"
MSG_AYAR_BOZUK = "Okunamayan ayar, varsayılan kullanıldı"
MSG_PIN_BICIMI = "PIN 4-8 haneli rakam olmalı"
MSG_SAAT_GECERSIZ = "Geçersiz tarih/saat"
MSG_SINIR = "Bugünkü puan sınırına ulaştın, pilin yine de toplandı"
MSG_USB_YOK = "USB bellek takılı değil"
MSG_RAPOR_YAZILDI = "Rapor USB belleğe yazıldı"
MSG_RAPOR_HATA = "Rapor yazılamadı"
MSG_YEDEK_YAZILDI = "Yedek USB belleğe yazıldı"
MSG_YEDEK_HATA = "Yedek yazılamadı"
MSG_YEDEK_GECE_YOK = "Gece yedeği alınamadı: USB bellek takılı değil"
MSG_YENI_DONEM = "Yeni dönem başlatıldı"
MSG_OGRENCI_YOK = "Öğrenci bulunamadı"
MSG_GEREKCE = "İptal için gerekçe yaz"
MSG_BOS_AD = "Ad soyad boş olamaz"
MSG_SINIR_GECERSIZ = "Günlük sınır 1 veya daha büyük olmalı"
MSG_NESNE_ID = "Nesne kimliği: harf, rakam, - veya _ (en çok 64)"
MSG_VERI_ZAMAN = "Veri toplama şimdi başlatılamaz"
MSG_ESIK_GECERSIZ = "Şüpheli eşiği: adet en az 2, aralık 0'dan büyük olmalı"

KEY_PIN = "pin_ozeti"
KEY_SON_YEDEK = "son_yedek_zamani"
KEY_YEDEK_UYARI = "yedek_uyari"
KEY_SAAT = "saat_ayarlandi"
KEY_GUNLUK_SINIR = "gunluk_sinir"
KEY_SUPHELI_ADET = "supheli_adet"
KEY_SUPHELI_ARALIK = "supheli_aralik_s"


_CANLI_AYARLAR = frozenset({"gunluk_sinir", "supheli_adet", "supheli_aralik_s"})
_NESNE_ID = re.compile(r"[A-Za-z0-9_-]{1,64}")


class Karar(Enum):
    PIL = "pil"
    PIL_DEGIL = "pil_degil"
    TEKRAR = "tekrar"


def karar_ver(frames: tuple[FrameResult, ...], ayarlar: Ayarlar) -> Karar:
    if len(frames) != ayarlar.frames_per_capture:
        return Karar.PIL_DEGIL
    confident_pil = sum(
        1 for f in frames if f.label is Etiket.PIL and f.confidence >= ayarlar.min_confidence
    )
    if confident_pil >= ayarlar.min_pil_frames:
        return Karar.PIL
    if sum(1 for f in frames if f.label is Etiket.BOS) >= ayarlar.min_bos_frames:
        return Karar.TEKRAR
    return Karar.PIL_DEGIL


@dataclass
class _Ready:
    pass


@dataclass
class _Deciding:
    attempt: int
    deadline: datetime
    istek: int


@dataclass
class _AwaitingDrop:
    deadline: datetime
    shakes: int


@dataclass
class _Returning:
    until: datetime


@dataclass
class _Jammed:
    pass


@dataclass
class _KimlikOnay:
    ogrenci: Ogrenci


@dataclass
class _AdGiris:
    okul_no: str


@dataclass
class _KayitOnay:
    okul_no: str
    ad_soyad: str


_Giris = _KimlikOnay | _AdGiris | _KayitOnay


@dataclass
class _Bakimda:
    pass


@dataclass
class _HazneDolu:
    """IR3 says the tray is full: every object is returned until a cover cycle with IR3 clear."""

    iade_sayisi: int = 0
    ir1_sayildi: bool = False  # the object now at IR1 is already returned and counted
    donus: datetime | None = None
    buzzer_bitis: datetime | None = None


@dataclass
class _VeriToplama:
    """Data collection mode: the teacher names the class, the AI decides nothing."""

    sinif: Etiket
    nesne_id: str
    atim_sayisi: int = 0


_State = _Ready | _Deciding | _AwaitingDrop | _Returning | _Jammed | _Bakimda | _HazneDolu


class Pilmatik:
    """The core: events in, port commands and `screen` out. Holds every rule."""

    def __init__(
        self,
        hardware: Hardware,
        camera: Camera,
        clock: Clock,
        store: Store,
        sistem: Sistem,
        usb: Usb,
        ayarlar: Ayarlar | None = None,
    ) -> None:
        self._hardware = hardware
        self._camera = camera
        self._clock = clock
        self._store = store
        self._sistem = sistem
        self._usb = usb
        self._ayarlar = ayarlar or Ayarlar()
        self._state: _State = _Ready()
        self._ir1_blocked = False
        self._istek_no = 0
        self._ir3_blocked = False
        self._ir3_kesik_since: datetime | None = None
        self._tray_busy_until = clock.now()
        self._message: str | None = None
        self._message_until = clock.now()
        self._giris: _Giris | None = None
        self._oturum: Ogrenci | None = None
        self._puan_eklendi = False
        self._idle_deadline = clock.now()
        self._yonetici = False
        self._veri: _VeriToplama | None = None
        self._secili: str | None = None
        self._yonetici_deadline = clock.now()
        self._yedek_son_deneme: datetime | None = None
        self._ayarlari_yukle()
        hardware.move_tray(TrayPosition.CENTER)

    def _ayarlari_yukle(self) -> None:
        """Replace code defaults with the values stored under each field's name in Ayar.

        The three limits the admin screen edits keep their own readers (`_gunluk_sinir` ...)."""
        degisen: dict[str, Any] = {}  # int or float, per the field's own type
        bozuk: list[str] = []
        for alan in fields(self._ayarlar):
            if alan.name in _CANLI_AYARLAR:
                continue
            ham = self._store.ayar_oku(alan.name)
            if ham is None:
                continue
            tur = type(getattr(self._ayarlar, alan.name))
            try:
                deger = tur(ham)
            except ValueError:
                bozuk.append(alan.name)
                continue
            if not deger >= 0 or deger == float("inf"):
                bozuk.append(alan.name)
                continue
            degisen[alan.name] = deger
        self._ayarlar = replace(self._ayarlar, **degisen)
        if bozuk:
            self._say(f"{MSG_AYAR_BOZUK}: {', '.join(bozuk)}")

    @property
    def screen(self) -> ScreenState:
        toplam = self._store.toplam_pil_sayisi()
        adim = self._kurulum_adimi()
        if adim is Ekran.KURULUM_PIN:
            return ScreenState(adim, self._message, toplam)
        if adim is Ekran.KURULUM_SAAT or self._yonetici:
            ekran = adim or Ekran.YONETICI
            jams = tuple(self._store.sikisma_atimlari()) if adim is None else ()
            hazne = self._state if isinstance(self._state, _HazneDolu) else None
            secili = self._secili_kayit() if adim is None else None
            return ScreenState(
                ekran,
                self._message,
                toplam,
                simdi=self._clock.now(),
                sikisma_atimlari=jams,
                hazne_dolu=hazne is not None,
                hazne_dolu_iade=hazne.iade_sayisi if hazne else 0,
                gunluk_sinir=self._gunluk_sinir(),
                secili_ogrenci=secili[:2] if secili else None,
                secili_atimlar=secili[2] if secili else (),
                secili_donem_puani=self._store.donem_puani(secili[0]) if secili else None,
                secili_toplam_puan=self._store.toplam_puan(secili[0]) if secili else None,
                supheli_kayitlari=(
                    tuple(self._store.supheli_kayitlari(self._ayarlar.supheli_liste_siniri))
                    if adim is None
                    else ()
                ),
                supheli_adet=self._supheli_adet(),
                supheli_aralik_s=self._supheli_aralik_s(),
                usb_takili=self._usb.takili(),
                yedek_uyari=self._store.ayar_oku(KEY_YEDEK_UYARI) or None,
                son_yedek=self._son_yedek(),
            )
        if isinstance(self._state, _Jammed):
            return ScreenState(Ekran.SIKISMA, "Öğretmene haber ver", toplam)
        if isinstance(self._state, _Bakimda):
            return ScreenState(Ekran.BAKIMDA, MSG_BAKIMDA, toplam)
        if isinstance(self._state, _HazneDolu):
            return ScreenState(Ekran.HAZNE_DOLU, MSG_HAZNE_DOLU, toplam)
        if self._veri is not None:
            return ScreenState(
                Ekran.VERI_TOPLAMA,
                self._message,
                toplam,
                veri_sinif=self._veri.sinif,
                veri_nesne_id=self._veri.nesne_id,
                veri_atim_sayisi=self._veri.atim_sayisi,
            )
        giris = self._giris
        if isinstance(giris, _KimlikOnay):
            ogrenci = giris.ogrenci
            puan = self._store.donem_puani(ogrenci.okul_no)
            return ScreenState(Ekran.KIMLIK_ONAY, None, toplam, ogrenci.ad_soyad, puan)
        if isinstance(giris, _AdGiris):
            return ScreenState(Ekran.AD_GIRIS, None, toplam, okul_no=giris.okul_no)
        if isinstance(giris, _KayitOnay):
            return ScreenState(
                Ekran.KAYIT_ONAY, None, toplam, giris.ad_soyad, 0, okul_no=giris.okul_no
            )
        if self._oturum is not None:
            puan = self._store.donem_puani(self._oturum.okul_no)
            return ScreenState(
                Ekran.OTURUM, self._message, toplam, self._oturum.ad_soyad, puan, self._puan_eklendi
            )
        return ScreenState(Ekran.ANA, self._message, toplam)

    def _kurulum_adimi(self) -> Ekran | None:
        """The first-boot step still open, or None once PIN and clock are both set."""
        if self._store.ayar_oku(KEY_PIN) is None:
            return Ekran.KURULUM_PIN
        if self._store.ayar_oku(KEY_SAAT) is None:
            return Ekran.KURULUM_SAAT
        return None

    def _say(self, mesaj: str) -> None:
        self._message = mesaj
        self._message_until = self._after(self._ayarlar.message_s)

    def _on_pin_belirlendi(self, pin: str) -> None:
        if self._kurulum_adimi() is not Ekran.KURULUM_PIN:
            return
        if not gecerli_pin(pin):
            self._say(MSG_PIN_BICIMI)
            return
        self._store.ayar_yaz(KEY_PIN, ozet_uret(pin, self._ayarlar.pin_scrypt_n))
        self._message = None

    def _on_saat(self, zaman: datetime) -> None:
        if self._kurulum_adimi() not in (None, Ekran.KURULUM_SAAT):
            return
        if self._kurulum_adimi() is None and not self._yonetici:
            return
        if zaman.tzinfo is None:
            self._say(MSG_SAAT_GECERSIZ)
            return
        self._clock.set_now(zaman)
        self._store.ayar_yaz(KEY_SAAT, "1")
        # deadlines were computed on the old time; restart them on the new one
        self._tray_busy_until = self._clock.now()
        self._message = None
        self._touch()
        self._touch_yonetici()

    def _on_yonetici_giris(self, pin: str) -> None:
        if (
            self._kurulum_adimi() is not None
            or self._yonetici
            or self._veri is not None
            or self._oturum is not None
            or self._giris is not None
        ):
            return
        ozet = self._store.ayar_oku(KEY_PIN)
        try:
            dogru = ozet is not None and pin_dogru(pin, ozet)
        except PinOzetiBozuk:
            self._say(MSG_PIN_BOZUK)
            return
        if dogru:
            self._yonetici = True
            self._message = None
            self._touch_yonetici()
        else:
            self._say(MSG_YANLIS_PIN)

    def _on_pin_degistirildi(self, yeni_pin: str) -> None:
        if not self._yonetici:
            return
        self._touch_yonetici()
        if not gecerli_pin(yeni_pin):
            self._say(MSG_PIN_BICIMI)
            return
        self._store.ayar_yaz(KEY_PIN, ozet_uret(yeni_pin, self._ayarlar.pin_scrypt_n))
        self._message = None

    def _on_yonetici_cik(self) -> None:
        self._yonetici = False
        self._secili = None
        self._message = None

    def _on_veri_baslat(self, sinif: Etiket, nesne_id: str) -> None:
        if not self._yonetici:
            return
        self._touch_yonetici()
        if not _NESNE_ID.fullmatch(nesne_id):
            self._say(MSG_NESNE_ID)
            return
        if not isinstance(self._state, _Ready):
            self._say(MSG_VERI_ZAMAN)
            return
        self._veri = _VeriToplama(sinif, nesne_id)
        self._yonetici = False
        self._secili = None
        self._message = None

    def _on_bitir(self) -> None:
        if self._veri is not None:
            self._veri = None
            self._yonetici = True
            self._touch_yonetici()
        else:
            self._close_session()

    def _veri_hedefi(self, veri: _VeriToplama) -> VeriHedefi:
        veri.atim_sayisi += 1
        adi = f"{self._clock.now():%Y%m%d-%H%M%S}-{veri.atim_sayisi}"
        return VeriHedefi(veri.sinif, veri.nesne_id, adi)

    def _on_kapat(self) -> None:
        if self._yonetici:
            self._sistem.kapat()

    def _on_sikisma_onayla(self, atim_id: int) -> None:
        if self._yonetici:
            self._touch_yonetici()
            self._store.sikisma_onayla(atim_id)

    def _on_gunluk_sinir(self, sinir: int) -> None:
        if not self._yonetici:
            return
        self._touch_yonetici()
        if sinir < 1:
            self._say(MSG_SINIR_GECERSIZ)
            return
        self._store.ayar_yaz(KEY_GUNLUK_SINIR, str(sinir))
        self._message = None

    def _on_supheli_esik(self, adet: int, aralik_s: float) -> None:
        if not self._yonetici:
            return
        self._touch_yonetici()
        if adet < 2 or not aralik_s > 0:
            self._say(MSG_ESIK_GECERSIZ)
            return
        self._store.ayar_yaz(KEY_SUPHELI_ADET, str(adet))
        self._store.ayar_yaz(KEY_SUPHELI_ARALIK, str(aralik_s))
        self._message = None

    def _supheli_adet(self) -> int:
        deger = self._store.ayar_oku(KEY_SUPHELI_ADET)
        if deger is not None and deger.isdigit() and int(deger) >= 2:
            return int(deger)
        return self._ayarlar.supheli_adet

    def _supheli_aralik_s(self) -> float:
        deger = self._store.ayar_oku(KEY_SUPHELI_ARALIK)
        try:
            aralik = float(deger) if deger is not None else 0.0
        except ValueError:
            self._say(f"{MSG_AYAR_BOZUK}: {KEY_SUPHELI_ARALIK}")
            aralik = 0.0
        return aralik if aralik > 0 else self._ayarlar.supheli_aralik_s

    def _hizli_ardisik_mi(self, okul_no: str) -> bool:
        """The student's latest accepts are all closer together than the interval."""
        adet = self._supheli_adet()
        zamanlar = self._store.son_kabul_zamanlari(okul_no, adet)
        if len(zamanlar) < adet:
            return False
        aralik = timedelta(seconds=self._supheli_aralik_s())
        return all(yeni - eski < aralik for yeni, eski in pairwise(zamanlar))

    def _supheli(self, sebep: SupheliSebep, ogrenci_no: str | None, atim_id: int | None) -> None:
        self._store.kaydet_supheli(Supheli(self._clock.now(), sebep, ogrenci_no, atim_id))

    def _secili_kayit(self) -> tuple[str, str, tuple[Atim, ...]] | None:
        ogrenci = self._store.ogrenci_bul(self._secili) if self._secili else None
        if ogrenci is None:
            return None
        atimlar = tuple(self._store.ogrenci_atimlari(ogrenci.okul_no))
        return ogrenci.okul_no, ogrenci.ad_soyad, atimlar

    def _on_ogrenci_ara(self, okul_no: str) -> None:
        if not self._yonetici:
            return
        self._touch_yonetici()
        if self._store.ogrenci_bul(okul_no) is None:
            self._secili = None
            self._say(MSG_OGRENCI_YOK)
            return
        self._secili = okul_no
        self._message = None

    def _on_ad_duzelt(self, ad_soyad: str) -> None:
        if not self._yonetici or self._secili is None:
            return
        self._touch_yonetici()
        if not ad_soyad:
            self._say(MSG_BOS_AD)
            return
        self._store.ad_soyad_duzelt(self._secili, ad_soyad)
        self._message = None

    def _on_atim_iptal(self, atim_idleri: tuple[int, ...], gerekce: str) -> None:
        if not self._yonetici or self._secili is None:
            return
        self._touch_yonetici()
        if not gerekce:
            self._say(MSG_GEREKCE)
            return
        now = self._clock.now()
        for atim_id in atim_idleri:
            self._store.atim_iptal(self._secili, atim_id, gerekce, now)
        self._message = None

    def _on_yeni_donem(self) -> None:
        if not self._yonetici:
            return
        self._touch_yonetici()
        self._store.donem_baslat(self._clock.now())
        self._say(MSG_YENI_DONEM)

    def _usbye_yaz(
        self,
        dosya_adi: str,
        icerik: Callable[[], bytes],
        yazildi: str,
        hata: str,
    ) -> bool:
        """Write onto the stick and tell the user the outcome; False when nothing was written."""
        if not self._usb.takili():
            self._say(MSG_USB_YOK)
            return False
        try:
            self._usb.yaz(dosya_adi, icerik())
        except OSError as sorun:
            self._say(f"{hata}: {sorun.strerror or sorun}")
            return False
        self._say(yazildi)
        return True

    def _on_rapor(self) -> None:
        if not self._yonetici:
            return
        self._touch_yonetici()
        now = self._clock.now()
        self._usbye_yaz(
            f"pilmatik-rapor-{now:%Y-%m-%d_%H%M}.csv",
            self._rapor_csv,
            MSG_RAPOR_YAZILDI,
            MSG_RAPOR_HATA,
        )

    def _on_yedek(self) -> None:
        if not self._yonetici:
            return
        self._touch_yonetici()
        now = self._clock.now()
        if self._usbye_yaz(
            f"pilmatik-yedek-{now:%Y-%m-%d_%H%M}.db",
            self._store.yedek,
            MSG_YEDEK_YAZILDI,
            MSG_YEDEK_HATA,
        ):
            self._yedek_basarili(now)

    def _yedek_basarili(self, now: datetime) -> None:
        self._store.ayar_yaz(KEY_SON_YEDEK, now.isoformat())
        self._store.ayar_yaz(KEY_YEDEK_UYARI, "")
        self._yedek_son_deneme = None

    def _son_yedek(self) -> datetime | None:
        deger = self._store.ayar_oku(KEY_SON_YEDEK)
        return None if deger is None else datetime.fromisoformat(deger)

    def _gece_yedegi(self, now: datetime) -> None:
        """Nightly backup: due once the latest scheduled hour passed without a later backup.

        A device that was off or ticked rarely catches up on its next tick, once; a failed
        attempt is retried after `yedek_tekrar_s` and its warning stays until a success."""
        if self._kurulum_adimi() is not None:
            return
        plan = now.replace(hour=self._ayarlar.yedek_saat, minute=0, second=0, microsecond=0)
        if plan > now:
            plan -= timedelta(days=1)
        son = self._son_yedek()
        if son is not None and son >= plan:
            return
        deneme = self._yedek_son_deneme
        if deneme is not None and deneme <= now < deneme + timedelta(
            seconds=self._ayarlar.yedek_tekrar_s
        ):  # a clock set backwards must not stall retries
            return
        self._yedek_son_deneme = now
        try:
            if not self._usb.takili():
                self._yedek_uyari(MSG_YEDEK_GECE_YOK)
                return
            self._usb.yaz(f"pilmatik-yedek-{now:%Y-%m-%d}.db", self._store.yedek())
        except OSError as hata:
            self._yedek_uyari(f"Gece yedeği alınamadı: {hata.strerror or hata}")
            return
        self._yedek_basarili(now)

    def _yedek_uyari(self, mesaj: str) -> None:
        if self._store.ayar_oku(KEY_YEDEK_UYARI) != mesaj:
            self._store.ayar_yaz(KEY_YEDEK_UYARI, mesaj)

    def _rapor_csv(self) -> bytes:
        """UTF-8 with BOM and ';' delimiter: what Turkish Excel opens without an import wizard."""
        out = io.StringIO(newline="")
        yazici = csv.writer(out, delimiter=";", lineterminator="\r\n")
        yazici.writerow(["okul no", "ad soyad", "dönem puanı", "toplam puan"])
        for s in self._store.rapor_satirlari():
            yazici.writerow([s.okul_no, s.ad_soyad, s.donem_puani, s.toplam_puan])
        return b"\xef\xbb\xbf" + out.getvalue().encode("utf-8")

    def _gunluk_sinir(self) -> int:
        """The stored limit; a missing or unreadable value falls back to the default."""
        deger = self._store.ayar_oku(KEY_GUNLUK_SINIR)
        if deger is not None and deger.isdigit() and int(deger) >= 1:
            return int(deger)
        return self._ayarlar.gunluk_sinir

    def _sinira_ulasildi(self, okul_no: str) -> bool:
        now = self._clock.now()
        gun = now.replace(hour=0, minute=0, second=0, microsecond=0)
        bugun = self._store.gunluk_puan(okul_no, gun, gun + timedelta(days=1))
        return bugun >= self._gunluk_sinir()

    def _touch_yonetici(self) -> None:
        self._yonetici_deadline = self._after(self._ayarlar.yonetici_idle_s)

    def handle(self, event: Event) -> None:
        match event:
            case SensorEdge(Sensor.IR1, blocked):
                self._on_ir1(blocked)
            case SensorEdge(Sensor.IR2, True):
                self._on_ir2()
            case SensorEdge(Sensor.IR3, blocked):
                self._on_ir3(blocked)
            case KapakDegisti(acik):
                self._on_kapak(acik)
            case ClassificationResult(frames, istek):
                self._on_classified(frames, istek)
            case Tick():
                self._on_tick()
            case NumaraGirildi(okul_no):
                self._on_numara(okul_no.strip())
            case AdSoyadGirildi(ad_soyad):
                self._on_ad_soyad(" ".join(ad_soyad.split()))
            case Onayla():
                self._on_onayla()
            case BenDegilim():
                self._on_ben_degilim()
            case YaziyiDuzelt():
                self._on_yaziyi_duzelt()
            case Bitir():
                self._on_bitir()
            case PinBelirlendi(pin):
                self._on_pin_belirlendi(pin)
            case SaatAyarlandi(zaman):
                self._on_saat(zaman)
            case YoneticiGirisi(pin):
                self._on_yonetici_giris(pin)
            case PinDegistirildi(yeni_pin):
                self._on_pin_degistirildi(yeni_pin)
            case YoneticidenCik():
                self._on_yonetici_cik()
            case Kapat():
                self._on_kapat()
            case SikismaOnayla(atim_id):
                self._on_sikisma_onayla(atim_id)
            case GunlukSinirDegistirildi(sinir):
                self._on_gunluk_sinir(sinir)
            case YeniDonemBaslat():
                self._on_yeni_donem()
            case RaporAl():
                self._on_rapor()
            case YedekAl():
                self._on_yedek()
            case OgrenciAra(okul_no):
                self._on_ogrenci_ara(okul_no.strip())
            case AdSoyadDuzeltildi(ad_soyad):
                self._on_ad_duzelt(" ".join(ad_soyad.split()))
            case AtimlariIptalEt(atim_idleri, gerekce):
                self._on_atim_iptal(atim_idleri, gerekce.strip())
            case SupheliEsikDegistirildi(adet, aralik_s):
                self._on_supheli_esik(adet, aralik_s)
            case VeriToplamaBaslat(sinif, nesne_id):
                self._on_veri_baslat(sinif, nesne_id.strip())
            case _:
                pass

    def _on_ir3(self, blocked: bool) -> None:
        if blocked and not self._ir3_blocked:
            self._ir3_kesik_since = self._clock.now()
        elif not blocked:
            self._ir3_kesik_since = None
        self._ir3_blocked = blocked
        self._check_hazne_dolu()

    def _check_hazne_dolu(self) -> None:
        """Enter Hazne dolu once IR3 has been cut without a break for the debounce time."""
        since = self._ir3_kesik_since
        if not isinstance(self._state, _Ready) or since is None:
            return
        if self._clock.now() - since >= timedelta(seconds=self._ayarlar.hazne_dolu_s):
            self._close_session()
            self._message = None
            self._state = _HazneDolu()
            self._buzzer_cal()

    def _buzzer_cal(self) -> None:
        self._hardware.buzzer(True)
        if isinstance(self._state, _HazneDolu):
            self._state.buzzer_bitis = self._after(self._ayarlar.buzzer_s)

    def _hazne_nesne(self, state: _HazneDolu) -> None:
        """Hazne dolu: return whatever is at the entrance, never classify or score it."""
        if (
            self._yonetici
            or state.ir1_sayildi
            or state.donus is not None
            or self._clock.now() < self._tray_busy_until
        ):
            return
        state.ir1_sayildi = True
        self._move_tray(TrayPosition.REJECT)
        self._record(AtimSonucu.IADE)
        state.iade_sayisi += 1
        state.donus = self._after(self._ayarlar.reject_hold_s)
        self._buzzer_cal()

    def _on_kapak(self, acik: bool) -> None:
        if acik:
            if not isinstance(self._state, _Bakimda):
                self._hardware.buzzer(False)
                self._close_session()
                self._move_tray(TrayPosition.CENTER)
                self._message = None
                self._state = _Bakimda()
        else:
            self._veri = None  # the mode ends when the cover closes
            if isinstance(self._state, _Bakimda):
                self._state = _HazneDolu() if self._ir3_blocked else _Ready()
                if isinstance(self._state, _HazneDolu):
                    self._buzzer_cal()
                self._touch()

    def _on_numara(self, okul_no: str) -> None:
        if (
            self._oturum is not None
            or not okul_no
            or self._state_blocks_signin()
            or self._kurulum_adimi() is not None
            or self._yonetici
        ):
            return
        self._touch()
        ogrenci = self._store.ogrenci_bul(okul_no)
        self._giris = _KimlikOnay(ogrenci) if ogrenci else _AdGiris(okul_no)

    def _state_blocks_signin(self) -> bool:
        return isinstance(self._state, _Bakimda | _HazneDolu)

    def _on_ad_soyad(self, ad_soyad: str) -> None:
        if isinstance(self._giris, _AdGiris) and ad_soyad:
            self._touch()
            self._giris = _KayitOnay(self._giris.okul_no, ad_soyad)

    def _on_onayla(self) -> None:
        giris = self._giris
        if isinstance(giris, _KimlikOnay):
            self._open_session(giris.ogrenci)
        elif isinstance(giris, _KayitOnay):
            ogrenci = Ogrenci(giris.okul_no, giris.ad_soyad, self._clock.now())
            self._store.kaydet_ogrenci(ogrenci)
            self._open_session(ogrenci)

    def _on_yaziyi_duzelt(self) -> None:
        if isinstance(self._giris, _KayitOnay):
            self._touch()
            self._giris = _AdGiris(self._giris.okul_no)

    def _on_ben_degilim(self) -> None:
        if isinstance(self._giris, _KimlikOnay):
            self._giris = None
            self._message = MSG_NOT_ME
            self._message_until = self._after(self._ayarlar.message_s)

    def _open_session(self, ogrenci: Ogrenci) -> None:
        self._giris = None
        self._oturum = ogrenci
        self._puan_eklendi = False
        self._touch()

    def _close_session(self) -> None:
        self._giris = None
        self._oturum = None
        self._puan_eklendi = False

    def _touch(self) -> None:
        self._idle_deadline = self._after(self._ayarlar.oturum_idle_s)

    def _on_ir1(self, blocked: bool) -> None:
        self._ir1_blocked = blocked
        servo_moving = self._clock.now() < self._tray_busy_until
        if blocked and isinstance(self._state, _Ready) and not servo_moving:
            self._start_decision()
        elif isinstance(self._state, _HazneDolu):
            if blocked:
                self._hazne_nesne(self._state)
            else:
                self._state.ir1_sayildi = False

    def _start_decision(self) -> None:
        if self._kurulum_adimi() is not None or self._yonetici:
            return  # no normal use until setup is done; the tray stays still on the admin screen
        self._message = None
        self._puan_eklendi = False
        istek = self._yeni_istek()
        self._state = _Deciding(1, self._after(self._ayarlar.decision_timeout_s), istek)
        self._camera.request_capture(istek, self._veri_hedefi(self._veri) if self._veri else None)

    def _on_ir2(self) -> None:
        if isinstance(self._state, _AwaitingDrop):
            self._puan_eklendi = self._record(AtimSonucu.KABUL)
            if self._oturum is not None and not self._puan_eklendi:
                self._say(MSG_SINIR)
            self._move_tray(TrayPosition.CENTER)
            self._state = _Ready()
            self._touch()
        else:
            self._supheli(
                SupheliSebep.BEKLENMEYEN_IR2, self._oturum.okul_no if self._oturum else None, None
            )

    def _yeni_istek(self) -> int:
        self._istek_no += 1
        return self._istek_no

    def _on_classified(self, frames: tuple[FrameResult, ...], istek: int) -> None:
        state = self._state
        if not isinstance(state, _Deciding) or istek != state.istek:
            return  # an answer to an earlier object's capture
        match self._karar(frames):
            case Karar.PIL:
                self._move_tray(TrayPosition.ACCEPT)
                self._state = _AwaitingDrop(self._after(self._ayarlar.drop_wait_s), shakes=0)
            case Karar.PIL_DEGIL:
                self._reject()
            case Karar.TEKRAR:
                if not self._ir1_blocked:
                    self._state = _Ready()
                elif state.attempt >= self._ayarlar.max_capture_attempts:
                    self._reject()
                else:
                    yeni = self._yeni_istek()
                    self._state = _Deciding(
                        state.attempt + 1, self._after(self._ayarlar.decision_timeout_s), yeni
                    )
                    self._camera.request_capture(yeni)

    def _karar(self, frames: tuple[FrameResult, ...]) -> Karar:
        if self._veri is not None:  # data collection: the chosen class decides, not the AI
            return Karar.PIL if self._veri.sinif is Etiket.PIL else Karar.PIL_DEGIL
        return karar_ver(frames, self._ayarlar)

    def _on_tick(self) -> None:
        now = self._clock.now()
        if self._message is not None and now >= self._message_until:
            self._message = None
        if self._yonetici and now >= self._yonetici_deadline:
            self._on_yonetici_cik()
        self._check_hazne_dolu()
        self._gece_yedegi(now)
        state = self._state
        if isinstance(state, _HazneDolu):
            self._tick_hazne_dolu(state, now)
        if isinstance(state, _Deciding | _AwaitingDrop | _Returning):
            self._touch()  # the idle timer stands still only while a throw is processed
        elif (self._oturum or self._giris) and now >= self._idle_deadline:
            self._close_session()
        if isinstance(state, _Ready):
            if self._ir1_blocked and now >= self._tray_busy_until:
                self._start_decision()
        elif isinstance(state, _Deciding):
            if now >= state.deadline:
                self._reject()
        elif isinstance(state, _Returning) and now >= state.until:
            self._move_tray(TrayPosition.CENTER)
            self._state = _Ready()
            self._touch()
        elif isinstance(state, _AwaitingDrop) and now >= state.deadline:
            if state.shakes < self._ayarlar.shake_count:
                self._hardware.shake_tray()
                self._tray_busy_until = self._after(self._ayarlar.tray_settle_s)
                self._state = _AwaitingDrop(
                    self._after(self._ayarlar.drop_wait_s), state.shakes + 1
                )
            else:
                self._record(AtimSonucu.SIKISMA)
                self._state = _Jammed()

    def _tick_hazne_dolu(self, state: _HazneDolu, now: datetime) -> None:
        if state.buzzer_bitis is not None and now >= state.buzzer_bitis:
            state.buzzer_bitis = None
            self._hardware.buzzer(False)
        if state.donus is not None and now >= state.donus:
            state.donus = None
            self._move_tray(TrayPosition.CENTER)
        elif state.donus is None and self._ir1_blocked and now >= self._tray_busy_until:
            self._hazne_nesne(state)

    def _reject(self) -> None:
        self._move_tray(TrayPosition.REJECT)
        self._record(AtimSonucu.IADE)
        self._message = MSG_REJECTED
        self._message_until = self._after(self._ayarlar.message_s)
        self._state = _Returning(self._after(self._ayarlar.reject_hold_s))

    def _record(self, sonuc: AtimSonucu) -> bool:
        """Store the throw; returns whether it wrote a point (accept, session, under the limit)."""
        ogrenci_no = self._oturum.okul_no if self._oturum else None
        puan = (
            ogrenci_no is not None
            and sonuc is AtimSonucu.KABUL
            and self._veri is None
            and not self._sinira_ulasildi(ogrenci_no)
        )
        atim_id = self._store.kaydet_atim(
            Atim(
                zaman=self._clock.now(),
                sonuc=sonuc,
                ogrenci_no=ogrenci_no,
                puan_yazildi=puan,
                veri_toplama=self._veri is not None,
            )
        )
        if sonuc is AtimSonucu.KABUL and ogrenci_no and self._hizli_ardisik_mi(ogrenci_no):
            self._supheli(SupheliSebep.HIZLI_ARDISIK, ogrenci_no, atim_id)
        return puan

    def _move_tray(self, position: TrayPosition) -> None:
        self._hardware.move_tray(position)
        self._tray_busy_until = self._after(self._ayarlar.tray_settle_s)

    def _after(self, seconds: float) -> datetime:
        return self._clock.now() + timedelta(seconds=seconds)
