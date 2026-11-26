from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import Enum

from pilmatik.core.events import (
    ClassificationResult,
    Etiket,
    Event,
    FrameResult,
    Sensor,
    SensorEdge,
    Tick,
    TrayPosition,
)
from pilmatik.core.models import Atim, AtimSonucu, Ayarlar, Ekran, ScreenState
from pilmatik.core.ports import Camera, Clock, Hardware, Store

__all__ = ["Ekran", "Pilmatik", "ScreenState"]

MSG_REJECTED = "Bu kabul edilmiyor"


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


_State = _Ready | _Deciding | _AwaitingDrop | _Returning | _Jammed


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
        self._tray_busy_until = clock.now()
        self._message: str | None = None
        self._message_until = clock.now()
        hardware.move_tray(TrayPosition.CENTER)

    @property
    def screen(self) -> ScreenState:
        ekran = Ekran.SIKISMA if isinstance(self._state, _Jammed) else Ekran.ANA
        message = "Öğretmene haber ver" if ekran is Ekran.SIKISMA else self._message
        return ScreenState(ekran, message, self._store.toplam_pil_sayisi())

    def handle(self, event: Event) -> None:
        match event:
            case SensorEdge(Sensor.IR1, blocked):
                self._on_ir1(blocked)
            case SensorEdge(Sensor.IR2, True):
                self._on_ir2()
            case ClassificationResult(frames):
                self._on_classified(frames)
            case Tick():
                self._on_tick()
            case _:
                pass

    def _on_ir1(self, blocked: bool) -> None:
        self._ir1_blocked = blocked
        servo_moving = self._clock.now() < self._tray_busy_until
        if blocked and isinstance(self._state, _Ready) and not servo_moving:
            self._start_decision()

    def _start_decision(self) -> None:
        self._message = None
        self._state = _Deciding(1, self._after(self._ayarlar.decision_timeout_s))
        self._camera.request_capture()

    def _on_ir2(self) -> None:
        if isinstance(self._state, _AwaitingDrop):
            self._record(AtimSonucu.KABUL)
            self._move_tray(TrayPosition.CENTER)
            self._state = _Ready()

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
        if isinstance(state, _Ready):
            if self._ir1_blocked and now >= self._tray_busy_until:
                self._start_decision()
        elif isinstance(state, _Deciding):
            if now >= state.deadline:
                self._reject()
        elif isinstance(state, _Returning) and now >= state.until:
            self._move_tray(TrayPosition.CENTER)
            self._state = _Ready()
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
        self._store.kaydet_atim(
            Atim(zaman=self._clock.now(), sonuc=sonuc, ogrenci_no=None, puan_yazildi=False)
        )

    def _move_tray(self, position: TrayPosition) -> None:
        self._hardware.move_tray(position)
        self._tray_busy_until = self._after(self._ayarlar.tray_settle_s)

    def _after(self, seconds: float) -> datetime:
        return self._clock.now() + timedelta(seconds=seconds)
