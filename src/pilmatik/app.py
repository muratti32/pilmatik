"""NiceGUI kiosk app. Draws the core's screen state and forwards user actions as events."""

from __future__ import annotations

import os
from pathlib import Path

from nicegui import events as ng_events
from nicegui import ui

from pilmatik.adapters.mock import MockCamera, MockHardware
from pilmatik.adapters.sqlite_store import SqliteStore
from pilmatik.adapters.system_clock import SystemClock
from pilmatik.core.events import Etiket, Sensor, SensorEdge, Tick
from pilmatik.core.models import Ekran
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
)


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
        ui.button(
            "Puan için numaranı gir",
            on_click=lambda: ui.notify("Numara girişi henüz açık değil"),
        ).props("size=xl color=primary")
        mock_info = ui.label().classes("text-sm text-slate-400 mt-auto")
        ui.label(KEY_HELP).classes("text-sm text-slate-500")

    def refresh() -> None:
        core.handle(Tick())
        result = camera.take_result()
        if result is not None:
            core.handle(result)
        state = core.screen
        total.set_text(str(state.toplam_pil))
        status.set_text(state.mesaj or ("Pil atabilirsin" if state.ekran is Ekran.ANA else ""))
        mock_info.set_text(f"[mock] tabla: {hardware.tray.name} | sallama: {hardware.shakes}")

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
