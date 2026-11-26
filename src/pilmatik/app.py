"""NiceGUI kiosk app. Draws the core's screen state and forwards user actions as events."""

from __future__ import annotations

import os
from collections.abc import Callable
from pathlib import Path

from nicegui import events as ng_events
from nicegui import ui

from pilmatik.adapters.mock import MockCamera, MockHardware
from pilmatik.adapters.sqlite_store import SqliteStore
from pilmatik.adapters.system_clock import SystemClock
from pilmatik.core.events import (
    AdSoyadGirildi,
    BenDegilim,
    Bitir,
    Etiket,
    KapakDegisti,
    NumaraGirildi,
    Onayla,
    Sensor,
    SensorEdge,
    Tick,
)
from pilmatik.core.models import Ekran, ScreenState
from pilmatik.core.pilmatik import Pilmatik

BATTERY_TYPES: tuple[tuple[str, str], ...] = (
    ("AA", "Kalem pil"),
    ("AAA", "İnce kalem pil"),
    ("C", "Orta boy pil"),
    ("D", "Büyük boy pil"),
    ("9V", "Dikdörtgen pil"),
)

KEY_HELP = (
    "1: IR1 kes | 0: IR1 aç | 2: IR2 (hazneye düştü) | P / N / B: sınıf pil / pil değil / boş"
    " | K: kapak aç/kapat"
)


TR_KEYS: tuple[str, ...] = (
    "ERTYUIOPĞÜ",
    "ASDFGHJKLŞİ",
    "ZCVBNMÖÇ",
)


class Input:
    """Local, rule-free typing buffer of the on-screen keypad/keyboard."""

    def __init__(self) -> None:
        self.numara_modu = False
        self.buffer = ""


def build_page(core: Pilmatik, hardware: MockHardware, camera: MockCamera) -> None:
    ui.add_css("body { background: #0f172a; color: #f8fafc; }")

    with ui.column().classes("w-[1280px] h-[720px] mx-auto p-8 gap-6 items-center"):
        ui.label("Pilmatik").classes("text-5xl font-bold")
        status = ui.label().classes("text-3xl h-12 text-amber-300")
        total = ui.label().classes("text-6xl font-bold text-emerald-400")
        ui.label("okulun toplam pil sayısı").classes("text-xl text-slate-300 -mt-4")
        with ui.row().classes("gap-4"):
            for name, description in BATTERY_TYPES:
                with ui.card().classes("items-center w-44 bg-slate-800 text-slate-50"):
                    ui.label(name).classes("text-4xl font-bold")
                    ui.label(description).classes("text-base")
        ui.label("Li-ion ve düğme pil atmayın").classes("text-2xl text-red-400 font-semibold")
        panel = ui.column().classes("items-center gap-3")
        mock_info = ui.label().classes("text-sm text-slate-400 mt-auto")
        ui.label(KEY_HELP).classes("text-sm text-slate-500")

    typing = Input()
    shown: list[object] = []

    def press(char: str) -> None:
        typing.buffer += char
        render(core.screen, force=True)

    def back() -> None:
        typing.buffer = typing.buffer[:-1]
        render(core.screen, force=True)

    def clear_input() -> None:
        typing.buffer = ""
        typing.numara_modu = False
        render(core.screen, force=True)

    def submit_numara() -> None:
        okul_no = typing.buffer
        typing.buffer = ""
        typing.numara_modu = False
        core.handle(NumaraGirildi(okul_no))

    def submit_ad() -> None:
        ad = typing.buffer
        typing.buffer = ""
        core.handle(AdSoyadGirildi(ad))

    def keypad(on_submit: Callable[[], None], submit_label: str, digits: bool) -> None:
        ui.label(typing.buffer or " ").classes("text-5xl h-14 font-mono")
        rows = ("123", "456", "789") if digits else TR_KEYS
        for row in rows:
            with ui.row().classes("gap-2"):
                for ch in row:
                    ui.button(ch, on_click=lambda c=ch: press(c)).props("size=lg color=slate-7")
        with ui.row().classes("gap-2"):
            if digits:
                ui.button("0", on_click=lambda: press("0")).props("size=lg color=slate-7")
            else:
                ui.button("Boşluk", on_click=lambda: press(" ")).props("size=lg color=slate-7")
            ui.button("Sil", on_click=back).props("size=lg color=warning")
            ui.button("Vazgeç", on_click=clear_input).props("size=lg flat")
            ui.button(submit_label, on_click=on_submit).props("size=lg color=positive")

    def render(state: ScreenState, force: bool = False) -> None:
        key = (state, typing.numara_modu, typing.buffer)
        if not force and shown and shown[0] == key:
            return
        shown[:] = [key]
        panel.clear()
        with panel:
            match state.ekran:
                case Ekran.KIMLIK_ONAY:
                    ui.label(f"{state.ogrenci_ad_soyad}").classes("text-5xl font-bold")
                    ui.label(f"Dönem puanın: {state.donem_puani}").classes("text-3xl")
                    with ui.row().classes("gap-4"):
                        ui.button("Bu benim", on_click=lambda: core.handle(Onayla())).props(
                            "size=xl color=positive"
                        )
                        ui.button(
                            "Bu ben değilim", on_click=lambda: core.handle(BenDegilim())
                        ).props("size=xl color=negative")
                case Ekran.AD_GIRIS:
                    ui.label("Yeni kayıt: adın ve soyadın").classes("text-3xl")
                    keypad(submit_ad, "Tamam", digits=False)
                case Ekran.KAYIT_ONAY:
                    ui.label("Bilgilerini onayla").classes("text-6xl font-bold")
                    ui.label(f"{state.ogrenci_ad_soyad}").classes("text-5xl")
                    ui.button("Bilgilerini onayla", on_click=lambda: core.handle(Onayla())).props(
                        "size=xl color=positive"
                    )
                case Ekran.OTURUM:
                    ui.label(f"{state.ogrenci_ad_soyad}").classes("text-4xl font-bold")
                    if state.puan_eklendi:
                        ui.label("+1").classes("text-7xl font-bold text-emerald-400")
                    ui.label(f"Dönem puanın: {state.donem_puani}").classes("text-3xl")
                    ui.button("Bitir", on_click=lambda: core.handle(Bitir())).props(
                        "size=xl color=primary"
                    )
                case Ekran.ANA if typing.numara_modu:
                    ui.label("Okul numaranı gir").classes("text-3xl")
                    keypad(submit_numara, "Tamam", digits=True)
                case Ekran.ANA:
                    ui.button("Puan için numaranı gir", on_click=start_numara).props(
                        "size=xl color=primary"
                    )
                case Ekran.SIKISMA | Ekran.BAKIMDA | Ekran.HAZNE_DOLU:
                    pass

    def start_numara() -> None:
        typing.numara_modu = True
        render(core.screen, force=True)

    def refresh() -> None:
        core.handle(Tick())
        result = camera.take_result()
        if result is not None:
            core.handle(result)
        state = core.screen
        render(state)
        total.set_text(str(state.toplam_pil))
        idle = "Pil atabilirsin" if state.ekran in (Ekran.ANA, Ekran.OTURUM) else ""
        status.set_text(state.mesaj or idle)
        mock_info.set_text(f"[mock] tabla: {hardware.tray.name} | sallama: {hardware.shakes}")

    cover_open = [False]

    def on_key(event: ng_events.KeyEventArguments) -> None:
        if not event.action.keydown:
            return
        match event.key.name:
            case "1":
                core.handle(SensorEdge(Sensor.IR1, True))
            case "0":
                core.handle(SensorEdge(Sensor.IR1, False))
            case "2":
                core.handle(SensorEdge(Sensor.IR2, True))
            case "k" | "K":
                cover_open[0] = not cover_open[0]
                core.handle(KapakDegisti(acik=cover_open[0]))
            case "p" | "P":
                camera.next_label = Etiket.PIL
            case "n" | "N":
                camera.next_label = Etiket.PIL_DEGIL
            case "b" | "B":
                camera.next_label = Etiket.BOS

    ui.keyboard(on_key=on_key)
    ui.timer(0.2, refresh)


def main() -> None:
    db_path = Path(os.environ.get("PILMATIK_DB", "pilmatik.db"))
    hardware = MockHardware()
    camera = MockCamera()
    core = Pilmatik(hardware, camera, SystemClock(), SqliteStore(db_path))

    @ui.page("/")
    def index() -> None:
        build_page(core, hardware, camera)

    ui.run(title="Pilmatik", port=8080, reload=False, show=False, dark=True)


if __name__ in {"__main__", "__mp_main__"}:
    main()
