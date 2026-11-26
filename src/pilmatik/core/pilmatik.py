from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import Enum

from pilmatik.core.events import (
    AdSoyadGirildi,
    BenDegilim,
    Bitir,
    ClassificationResult,
    Etiket,
    Event,
    FrameResult,
    KapakDegisti,
    NumaraGirildi,
    Onayla,
    Sensor,
    SensorEdge,
    Tick,
    TrayPosition,
)
from pilmatik.core.models import Atim, AtimSonucu, Ayarlar, Ekran, Ogrenci, ScreenState
from pilmatik.core.ports import Camera, Clock, Hardware, Store

__all__ = ["Ekran", "Pilmatik", "ScreenState"]

MSG_REJECTED = "Bu kabul edilmiyor"
MSG_NOT_ME = "Öğretmenine başvur"
MSG_BAKIMDA = "Bakımda"
MSG_HAZNE_DOLU = "Hazne dolu"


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
    """Cover closed but IR3 still sees a full tray; the full-tray behavior is a later ticket."""


_State = _Ready | _Deciding | _AwaitingDrop | _Returning | _Jammed | _Bakimda | _HazneDolu


class Pilmatik:
    """The core: events in, port commands and `screen` out. Holds every rule."""

    def __init__(
        self,
        hardware: Hardware,
        camera: Camera,
        clock: Clock,
        store: Store,
        ayarlar: Ayarlar | None = None,
    ) -> None:
        self._hardware = hardware
        self._camera = camera
        self._clock = clock
        self._store = store
        self._ayarlar = ayarlar or Ayarlar()
        self._state: _State = _Ready()
        self._ir1_blocked = False
        self._ir3_blocked = False
        self._tray_busy_until = clock.now()
        self._message: str | None = None
        self._message_until = clock.now()
        self._giris: _Giris | None = None
        self._oturum: Ogrenci | None = None
        self._puan_eklendi = False
        self._idle_deadline = clock.now()
        hardware.move_tray(TrayPosition.CENTER)

    @property
    def screen(self) -> ScreenState:
        toplam = self._store.toplam_pil_sayisi()
        if isinstance(self._state, _Jammed):
            return ScreenState(Ekran.SIKISMA, "Öğretmene haber ver", toplam)
        if isinstance(self._state, _Bakimda):
            return ScreenState(Ekran.BAKIMDA, MSG_BAKIMDA, toplam)
        if isinstance(self._state, _HazneDolu):
            return ScreenState(Ekran.HAZNE_DOLU, MSG_HAZNE_DOLU, toplam)
        giris = self._giris
        if isinstance(giris, _KimlikOnay):
            ogrenci = giris.ogrenci
            puan = self._store.donem_puani(ogrenci.okul_no)
            return ScreenState(Ekran.KIMLIK_ONAY, None, toplam, ogrenci.ad_soyad, puan)
        if isinstance(giris, _AdGiris):
            return ScreenState(Ekran.AD_GIRIS, None, toplam)
        if isinstance(giris, _KayitOnay):
            return ScreenState(Ekran.KAYIT_ONAY, None, toplam, giris.ad_soyad, 0)
        if self._oturum is not None:
            puan = self._store.donem_puani(self._oturum.okul_no)
            return ScreenState(
                Ekran.OTURUM, self._message, toplam, self._oturum.ad_soyad, puan, self._puan_eklendi
            )
        return ScreenState(Ekran.ANA, self._message, toplam)

    def handle(self, event: Event) -> None:
        match event:
            case SensorEdge(Sensor.IR1, blocked):
                self._on_ir1(blocked)
            case SensorEdge(Sensor.IR2, True):
                self._on_ir2()
            case SensorEdge(Sensor.IR3, blocked):
                self._ir3_blocked = blocked
            case KapakDegisti(acik):
                self._on_kapak(acik)
            case ClassificationResult(frames):
                self._on_classified(frames)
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
            case Bitir():
                self._close_session()
            case _:
                pass

    def _on_kapak(self, acik: bool) -> None:
        if acik:
            if not isinstance(self._state, _Bakimda):
                self._close_session()
                self._move_tray(TrayPosition.CENTER)
                self._message = None
                self._state = _Bakimda()
        elif isinstance(self._state, _Bakimda):
            self._state = _HazneDolu() if self._ir3_blocked else _Ready()
            self._touch()

    def _on_numara(self, okul_no: str) -> None:
        if self._oturum is not None or not okul_no or self._state_blocks_signin():
            return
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

    def _start_decision(self) -> None:
        self._message = None
        self._puan_eklendi = False
        self._state = _Deciding(1, self._after(self._ayarlar.decision_timeout_s))
        self._camera.request_capture()

    def _on_ir2(self) -> None:
        if isinstance(self._state, _AwaitingDrop):
            self._record(AtimSonucu.KABUL)
            self._puan_eklendi = self._oturum is not None
            self._move_tray(TrayPosition.CENTER)
            self._state = _Ready()
            self._touch()

    def _on_classified(self, frames: tuple[FrameResult, ...]) -> None:
        state = self._state
        if not isinstance(state, _Deciding):
            return
        match karar_ver(frames, self._ayarlar):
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
                    self._state = _Deciding(
                        state.attempt + 1, self._after(self._ayarlar.decision_timeout_s)
                    )
                    self._camera.request_capture()

    def _on_tick(self) -> None:
        now = self._clock.now()
        if self._message is not None and now >= self._message_until:
            self._message = None
        state = self._state
        if not isinstance(state, _Ready):
            self._touch()  # the idle timer stands still while a throw is processed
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

    def _reject(self) -> None:
        self._move_tray(TrayPosition.REJECT)
        self._record(AtimSonucu.IADE)
        self._message = MSG_REJECTED
        self._message_until = self._after(self._ayarlar.message_s)
        self._state = _Returning(self._after(self._ayarlar.reject_hold_s))

    def _record(self, sonuc: AtimSonucu) -> None:
        ogrenci_no = self._oturum.okul_no if self._oturum else None
        self._store.kaydet_atim(
            Atim(
                zaman=self._clock.now(),
                sonuc=sonuc,
                ogrenci_no=ogrenci_no,
                puan_yazildi=ogrenci_no is not None and sonuc is AtimSonucu.KABUL,
            )
        )

    def _move_tray(self, position: TrayPosition) -> None:
        self._hardware.move_tray(position)
        self._tray_busy_until = self._after(self._ayarlar.tray_settle_s)

    def _after(self, seconds: float) -> datetime:
        return self._clock.now() + timedelta(seconds=seconds)
