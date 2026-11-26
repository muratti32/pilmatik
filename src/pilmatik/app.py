"""NiceGUI kiosk app. Draws the core's screen state and forwards user actions as events."""

from __future__ import annotations

import os
from collections.abc import Callable
from dataclasses import replace
from datetime import datetime
from enum import Enum
from pathlib import Path

from nicegui import app, ui
from nicegui import events as ng_events

from pilmatik.adapters.kare_arsivi import KareArsivi
from pilmatik.adapters.mock import MockCamera, MockHardware, MockSistem, MockUsb
from pilmatik.adapters.sqlite_store import SqliteStore
from pilmatik.adapters.system_clock import SystemClock
from pilmatik.core.events import (
    AdSoyadDuzeltildi,
    AdSoyadGirildi,
    AtimlariIptalEt,
    BenDegilim,
    Bitir,
    Etiket,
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
    VeriToplamaBaslat,
    YaziyiDuzelt,
    YedekAl,
    YeniDonemBaslat,
    YoneticidenCik,
    YoneticiGirisi,
)
from pilmatik.core.models import Ekran, ScreenState, SupheliSebep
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


TR_GENIS_KEYS: tuple[str, ...] = ("1234567890", *TR_KEYS, ".,-?!")

NESNE_KEYS: tuple[str, ...] = ("1234567890", "qwertyuiop", "asdfghjkl", "zxcvbnm_-")


class Mod(Enum):
    """What the on-screen keypad is currently collecting."""

    NUMARA = "numara"
    ADMIN_PIN = "admin_pin"
    YENI_PIN = "yeni_pin"
    SINIR = "sinir"
    ARA = "ara"
    DUZELT_AD = "duzelt_ad"
    SUPHELI_ADET = "supheli_adet"
    SUPHELI_ARALIK = "supheli_aralik"
    GEREKCE = "gerekce"
    NESNE_ID = "nesne_id"
    TARIH = "tarih"
    SAAT = "saat"


class Klavye(Enum):
    RAKAM = "rakam"
    TURKCE = "turkce"  # letters and space: names
    TURKCE_GENIS = "turkce_genis"  # plus digits and punctuation: free text
    NESNE = "nesne"  # letters, digits, "_" and "-": object ids


class Input:
    """Local, rule-free typing buffer of the on-screen keypad/keyboard."""

    def __init__(self) -> None:
        self.mod: Mod | None = None
        self.buffer = ""
        self.iptal: set[int] = set()
        self.gerekce = ""
        self.supheli_adet = 0
        self.nesne_id = ""
        self.veri_sinif = Etiket.PIL
        self.tarih: str | None = None  # "YYYY-MM-DD" picked on the keypad
        self.saat: str | None = None  # "HH:MM" picked on the keypad
        self.mask = False  # show typed characters as dots (PINs)
        self.label: ui.label | None = None  # persistent label showing the typed buffer
        self.pin_ilk: str | None = None  # first PIN entry, awaiting the repeat
        self.hata: str | None = None  # input error shown above the keypad
        self.onay: str | None = None  # pending in-app confirmation ("iptal" or "kapat")


def build_page(core: Pilmatik, hardware: MockHardware, camera: MockCamera) -> None:
    ui.add_head_html('<script>document.documentElement.lang = "tr";</script>')
    ui.add_css(
        "html, body { margin: 0; overflow: hidden; background: #0f172a; color: #f8fafc; }"
        " .q-btn { text-transform: none !important; }"
    )

    with ui.column().classes("w-full max-w-[1280px] h-screen mx-auto px-4 py-2 gap-2 items-center"):
        with ui.row().classes("w-full items-center justify-between h-14 flex-none"):
            ui.label("Pilmatik").classes("text-4xl font-bold")
            with ui.row().classes("items-baseline gap-3"):
                ui.label("okulun toplam pil sayısı").classes("text-lg text-slate-300")
                total = ui.label().classes("text-5xl font-bold text-emerald-400")
        status = ui.label().classes(
            "w-full h-16 flex-none text-4xl font-bold text-center rounded-lg leading-[4rem]"
        )
        with ui.column().classes("items-center gap-1 flex-none") as battery_box:
            with ui.row().classes("gap-3"):
                for name, description in BATTERY_TYPES:
                    with ui.card().classes(
                        "items-center w-40 p-2 gap-0 bg-slate-800 text-slate-50"
                    ):
                        ui.label(name).classes("text-3xl font-bold")
                        ui.label(description).classes("text-sm")
            ui.label("Li-ion ve düğme pil atmayın").classes("text-xl text-red-400 font-semibold")
        panel = ui.column().classes("items-center gap-2 w-full flex-1 min-h-0 overflow-y-auto")
        mock_info = ui.label().classes("text-xs text-slate-400 flex-none")
        ui.label(KEY_HELP).classes("text-xs text-slate-500 flex-none")

    typing = Input()
    shown: list[object] = []
    live: list[Callable[[ScreenState], None]] = []

    def buffer_text() -> str:
        if not typing.buffer:
            return " "
        return "•" * len(typing.buffer) if typing.mask else typing.buffer

    def show_buffer() -> None:
        if typing.label is not None:
            typing.label.set_text(buffer_text())

    def press(char: str) -> None:
        typing.buffer += char
        show_buffer()

    def back() -> None:
        typing.buffer = typing.buffer[:-1]
        show_buffer()

    def reset_pin() -> None:
        typing.pin_ilk = None
        typing.hata = None

    def clear_input() -> None:
        typing.buffer = ""
        typing.mod = None
        reset_pin()
        render(core.screen, force=True)

    def take_buffer() -> str:
        value = typing.buffer
        typing.buffer = ""
        typing.mod = None
        return value

    def pin_iki_kez(gonder: Callable[[str], None]) -> None:
        """Collect a PIN twice; only a matching pair reaches the core as one PIN event."""
        deger = typing.buffer
        typing.buffer = ""
        if typing.pin_ilk is None:
            typing.pin_ilk = deger
            typing.hata = None
        elif typing.pin_ilk == deger:
            typing.mod = None
            reset_pin()
            gonder(deger)
            return
        else:
            typing.pin_ilk = None
            typing.hata = "PIN'ler aynı değil, baştan gir"
        render(core.screen, force=True)

    def onay_iste(ne: str | None) -> None:
        typing.onay = ne
        render(core.screen, force=True)

    def onay_evet(evet: Callable[[], None]) -> None:
        onay_iste(None)
        evet()

    def onay_satiri(evet: Callable[[], None]) -> None:
        with ui.row().classes("items-center gap-3"):
            ui.label("Emin misin?").classes("text-2xl font-bold text-amber-300")
            ui.button("Evet", on_click=lambda: onay_evet(evet)).props(
                "size=lg color=negative"
            ).classes("min-h-14 min-w-24")
            ui.button("Hayır", on_click=lambda: onay_iste(None)).props(
                "size=lg color=primary"
            ).classes("min-h-14 min-w-24")

    def submit_numara() -> None:
        core.handle(NumaraGirildi(take_buffer()))

    def submit_admin_pin() -> None:
        core.handle(YoneticiGirisi(take_buffer()))

    def submit_yeni_pin() -> None:
        pin_iki_kez(lambda pin: core.handle(PinDegistirildi(pin)))

    def submit_sinir() -> None:
        deger = take_buffer()
        core.handle(GunlukSinirDegistirildi(int(deger) if deger else 0))

    def submit_supheli_adet() -> None:
        deger = take_buffer()
        typing.supheli_adet = int(deger) if deger else 0
        typing.mod = Mod.SUPHELI_ARALIK
        render(core.screen, force=True)

    def submit_supheli_aralik() -> None:
        deger = take_buffer()
        core.handle(SupheliEsikDegistirildi(typing.supheli_adet, float(deger) if deger else 0.0))

    def supheli_paneli(state: ScreenState) -> None:
        ui.label("Şüpheli atımlar").classes("text-2xl")
        ui.button(
            f"Şüpheli eşiği: {state.supheli_adet} kabul, her biri "
            f"{state.supheli_aralik_s:g} sn'den kısa aralıkla",
            on_click=lambda: start_mod(Mod.SUPHELI_ADET),
        ).props("color=primary")
        if not state.supheli_kayitlari:
            ui.label("Şüpheli kayıt yok").classes("text-xl")
        for kayit in state.supheli_kayitlari:
            sebep = (
                "hızlı art arda kabul"
                if kayit.sebep is SupheliSebep.HIZLI_ARDISIK
                else "beklenmeyen hazne düşüşü"
            )
            with ui.row().classes("items-center gap-4"):
                ui.label(
                    f"{kayit.zaman:%d.%m.%Y %H:%M:%S} - öğrenci: {kayit.ogrenci_no or 'yok'}"
                    f" - {sebep}"
                ).classes("text-xl")
                if kayit.ogrenci_no is not None:
                    ui.button(
                        "Atımlara git",
                        on_click=lambda _, n=kayit.ogrenci_no: core.handle(OgrenciAra(n)),
                    ).props("color=primary")

    def submit_ara() -> None:
        typing.iptal = set()
        typing.gerekce = ""
        core.handle(OgrenciAra(take_buffer()))

    def submit_duzelt_ad() -> None:
        core.handle(AdSoyadDuzeltildi(take_buffer()))

    def iptal_et() -> None:
        secilen = tuple(sorted(typing.iptal))
        typing.iptal = set()
        core.handle(AtimlariIptalEt(secilen, typing.gerekce))
        typing.gerekce = ""

    def toggle_iptal(atim_id: int, secili: bool) -> None:
        typing.iptal.discard(atim_id)
        if secili:
            typing.iptal.add(atim_id)

    def ogrenci_paneli(state: ScreenState) -> None:
        if state.secili_ogrenci is None:
            return
        okul_no, ad = state.secili_ogrenci
        ui.label(f"{okul_no} - {ad}").classes("text-2xl font-bold")
        ui.label(
            f"Dönem puanı: {state.secili_donem_puani} · Toplam puan: {state.secili_toplam_puan}"
        ).classes("text-xl")
        ui.button("Adı düzelt", on_click=lambda: start_mod(Mod.DUZELT_AD)).props("color=primary")
        for atim in state.secili_atimlar:
            durum = f"İPTAL: {atim.iptal_gerekce}" if atim.iptal_edildi else atim.sonuc.value
            puan = " (puan yok)" if atim.iptal_edildi else (" (+1)" if atim.puan_yazildi else "")
            etiket = f"{atim.zaman:%d.%m.%Y %H:%M} - {durum}{puan}"
            if atim.iptal_edildi:
                ui.label(etiket).classes("text-lg text-slate-400")
            else:
                ui.checkbox(
                    etiket,
                    value=atim.id in typing.iptal,
                    on_change=lambda e, i=atim.id: toggle_iptal(i, bool(e.value)),
                ).props("size=56px").classes("text-xl")
        ui.button(
            f"İptal gerekçesi: {typing.gerekce or '(yaz)'}",
            on_click=lambda: start_mod(Mod.GEREKCE, typing.gerekce),
        ).props("color=primary")
        if typing.onay == "iptal":
            onay_satiri(iptal_et)
        else:
            ui.button("Seçilenleri iptal et", on_click=lambda: onay_iste("iptal")).props(
                "size=lg color=negative"
            )

    def submit_gerekce() -> None:
        typing.gerekce = take_buffer()
        render(core.screen, force=True)

    def submit_nesne_id() -> None:
        typing.nesne_id = take_buffer()
        render(core.screen, force=True)

    def submit_tarih() -> None:
        deger = take_buffer()
        try:
            typing.tarih = datetime.strptime(deger, "%Y%m%d").strftime("%Y-%m-%d")
        except ValueError:
            ui.notify("Tarih okunamadı (YYYYAAGG, örn. 20260302)", type="negative")
        render(core.screen, force=True)

    def submit_saat() -> None:
        deger = take_buffer()
        try:
            typing.saat = datetime.strptime(deger, "%H%M").strftime("%H:%M")
        except ValueError:
            ui.notify("Saat okunamadı (SSDD, örn. 0930)", type="negative")
        render(core.screen, force=True)

    def submit_kurulum_pin() -> None:
        pin_iki_kez(lambda pin: core.handle(PinBelirlendi(pin)))

    def veri_formu() -> None:
        ui.label("Veri toplama").classes("text-2xl")
        with ui.row().classes("items-center gap-4"):
            sinif = ui.select(
                {e.value: e.value for e in Etiket}, value=typing.veri_sinif.value, label="Sınıf"
            ).classes("w-40")
            sinif.on_value_change(lambda e: setattr(typing, "veri_sinif", Etiket(e.value)))
            ui.button(
                f"Nesne kimliği: {typing.nesne_id or '(yaz)'}",
                on_click=lambda: start_mod(Mod.NESNE_ID, typing.nesne_id),
            ).props("size=lg color=primary")
            ui.button(
                "Başlat",
                on_click=lambda: core.handle(VeriToplamaBaslat(typing.veri_sinif, typing.nesne_id)),
            ).props("size=lg color=primary")

    def saat_degerleri(state: ScreenState) -> tuple[str, str]:
        simdi = (state.simdi or datetime.now().astimezone()).astimezone()
        return (
            typing.tarih or simdi.strftime("%Y-%m-%d"),
            typing.saat or simdi.strftime("%H:%M"),
        )

    def saat_formu(state: ScreenState) -> None:
        tarih, saat = saat_degerleri(state)
        with ui.row().classes("items-center gap-4"):
            tarih_dugme = ui.button(f"Tarih: {tarih}", on_click=lambda: start_mod(Mod.TARIH))
            tarih_dugme.props("size=lg color=primary")
            saat_dugme = ui.button(f"Saat: {saat}", on_click=lambda: start_mod(Mod.SAAT))
            saat_dugme.props("size=lg color=primary")

        def guncelle(durum: ScreenState) -> None:
            t, h = saat_degerleri(durum)
            tarih_dugme.set_text(f"Tarih: {t}")
            saat_dugme.set_text(f"Saat: {h}")

        live.append(guncelle)

        def uygula() -> None:
            t, h = saat_degerleri(core.screen)
            naive = datetime.strptime(f"{t} {h}", "%Y-%m-%d %H:%M")
            typing.tarih = None
            typing.saat = None
            core.handle(SaatAyarlandi(naive.astimezone()))

        ui.button("Saati kaydet", on_click=uygula).props("size=lg color=positive")

    def submit_ad() -> None:
        ad = typing.buffer
        typing.buffer = ""
        core.handle(AdSoyadGirildi(ad))

    def keypad(
        on_submit: Callable[[], None], submit_label: str, klavye: Klavye, mask: bool = False
    ) -> None:
        typing.mask = mask
        if typing.hata:
            ui.label(typing.hata).classes("text-2xl font-bold text-red-400")
        typing.label = ui.label(buffer_text()).classes("text-5xl h-14 font-mono")
        rows = {
            Klavye.RAKAM: ("123", "456", "789"),
            Klavye.TURKCE: TR_KEYS,
            Klavye.TURKCE_GENIS: TR_GENIS_KEYS,
            Klavye.NESNE: NESNE_KEYS,
        }[klavye]
        key_classes = "w-16 h-14 text-2xl min-h-14"
        for row in rows:
            with ui.row().classes("gap-2"):
                for ch in row:
                    ui.button(ch, on_click=lambda c=ch: press(c)).props("color=slate-7").classes(
                        key_classes
                    )
        with ui.row().classes("gap-2"):
            if klavye is Klavye.RAKAM:
                ui.button("0", on_click=lambda: press("0")).props("color=slate-7").classes(
                    key_classes
                )
            elif klavye is not Klavye.NESNE:
                ui.button("Boşluk", on_click=lambda: press(" ")).props("color=slate-7").classes(
                    "w-28 h-14 text-xl min-h-14"
                )
            wide = "h-14 text-xl min-h-14 min-w-24"
            ui.button("Sil", on_click=back).props("color=warning").classes(wide)
            ui.button("Vazgeç", on_click=clear_input).props("flat").classes(wide)
            ui.button(submit_label, on_click=on_submit).props("color=positive").classes(wide)

    def render(state: ScreenState, force: bool = False) -> None:
        # Fields the panel never draws (clock, message, total) stay out of the key, so the
        # panel is rebuilt only when what it shows changes; the typed buffer never rebuilds it.
        key = (replace(state, simdi=None, mesaj=None, toplam_pil=0), typing.mod)
        if not force and shown and shown[0] == key:
            return
        shown[:] = [key]
        live.clear()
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
                    ui.label(f"Okul no: {state.okul_no} - adın ve soyadın").classes("text-3xl")
                    keypad(submit_ad, "Tamam", Klavye.TURKCE)
                case Ekran.KAYIT_ONAY:
                    ui.label("Bilgilerin doğru mu?").classes("text-4xl font-bold")
                    ui.label(f"Okul no: {state.okul_no}").classes("text-7xl font-bold")
                    ui.label(f"{state.ogrenci_ad_soyad}").classes("text-6xl")
                    with ui.row().classes("gap-4"):
                        ui.button(
                            "Bilgilerini onayla", on_click=lambda: core.handle(Onayla())
                        ).props("size=xl color=positive")
                        ui.button("Düzelt", on_click=lambda: core.handle(YaziyiDuzelt())).props(
                            "size=xl color=primary"
                        )
                case Ekran.OTURUM:
                    ui.label(f"{state.ogrenci_ad_soyad}").classes("text-4xl font-bold")
                    if state.puan_eklendi:
                        ui.label("+1").classes("text-7xl font-bold text-emerald-400")
                    ui.label(f"Dönem puanın: {state.donem_puani}").classes("text-3xl")
                    ui.button("Bitir", on_click=lambda: core.handle(Bitir())).props(
                        "size=xl color=primary"
                    )
                case Ekran.KURULUM_PIN:
                    ui.label(
                        "İlk kurulum: PIN'i tekrar gir"
                        if typing.pin_ilk is not None
                        else "İlk kurulum: yönetici PIN'i belirle (4-8 rakam)"
                    ).classes("text-3xl")
                    keypad(submit_kurulum_pin, "Tamam", Klavye.RAKAM, mask=True)
                case Ekran.KURULUM_SAAT | Ekran.YONETICI if typing.mod is Mod.TARIH:
                    ui.label("Tarih: YYYYAAGG (örn. 20260302)").classes("text-3xl")
                    keypad(submit_tarih, "Tamam", Klavye.RAKAM)
                case Ekran.KURULUM_SAAT | Ekran.YONETICI if typing.mod is Mod.SAAT:
                    ui.label("Saat: SSDD (örn. 0930)").classes("text-3xl")
                    keypad(submit_saat, "Tamam", Klavye.RAKAM)
                case Ekran.KURULUM_SAAT:
                    ui.label("İlk kurulum: tarih ve saati ayarla").classes("text-3xl")
                    saat_formu(state)
                case Ekran.YONETICI if typing.mod is Mod.GEREKCE:
                    ui.label("İptal gerekçesi").classes("text-3xl")
                    keypad(submit_gerekce, "Tamam", Klavye.TURKCE_GENIS)
                case Ekran.YONETICI if typing.mod is Mod.NESNE_ID:
                    ui.label("Nesne kimliği (harf, rakam, - veya _)").classes("text-3xl")
                    keypad(submit_nesne_id, "Tamam", Klavye.NESNE)
                case Ekran.YONETICI if typing.mod is Mod.YENI_PIN:
                    ui.label(
                        "Yeni PIN'i tekrar gir"
                        if typing.pin_ilk is not None
                        else "Yeni PIN (4-8 rakam)"
                    ).classes("text-3xl")
                    keypad(submit_yeni_pin, "Kaydet", Klavye.RAKAM, mask=True)
                case Ekran.YONETICI if typing.mod is Mod.SINIR:
                    ui.label("Günlük puan sınırı (öğrenci başına)").classes("text-3xl")
                    keypad(submit_sinir, "Kaydet", Klavye.RAKAM)
                case Ekran.YONETICI if typing.mod is Mod.SUPHELI_ADET:
                    ui.label("Kaç hızlı kabul şüpheli sayılsın? (en az 2)").classes("text-3xl")
                    keypad(submit_supheli_adet, "İleri", Klavye.RAKAM)
                case Ekran.YONETICI if typing.mod is Mod.SUPHELI_ARALIK:
                    ui.label("Hızlı sayılan aralık (saniye)").classes("text-3xl")
                    keypad(submit_supheli_aralik, "Kaydet", Klavye.RAKAM)
                case Ekran.YONETICI if typing.mod is Mod.ARA:
                    ui.label("Öğrenci okul numarası").classes("text-3xl")
                    keypad(submit_ara, "Bul", Klavye.RAKAM)
                case Ekran.YONETICI if typing.mod is Mod.DUZELT_AD:
                    ui.label("Doğru ad soyad").classes("text-3xl")
                    keypad(submit_duzelt_ad, "Kaydet", Klavye.TURKCE)
                case Ekran.YONETICI:
                    ui.label("Yönetici ekranı").classes("text-4xl font-bold")
                    if state.hazne_dolu:
                        ui.label(
                            f"Hazne dolu - iade edilen nesne: {state.hazne_dolu_iade}"
                        ).classes("text-2xl text-red-600")
                    if state.usb_takili is False:
                        ui.label("USB bellek takılı değil - yedek alınamaz").classes(
                            "text-2xl text-red-600"
                        )
                    if state.yedek_uyari:
                        ui.label(state.yedek_uyari).classes("text-2xl text-red-600")
                    ui.label(
                        "Son yedek: "
                        + (
                            f"{state.son_yedek:%d.%m.%Y %H:%M}"
                            if state.son_yedek
                            else "hiç alınmadı"
                        )
                    ).classes("text-xl")
                    ui.button("PIN değiştir", on_click=lambda: start_mod(Mod.YENI_PIN)).props(
                        "size=lg color=primary"
                    )
                    ui.button(
                        f"Günlük sınır: {state.gunluk_sinir}", on_click=lambda: start_mod(Mod.SINIR)
                    ).props("size=lg color=primary")
                    with ui.row().classes("gap-4"):
                        ui.button(
                            "Yeni dönem başlat", on_click=lambda: core.handle(YeniDonemBaslat())
                        ).props("size=lg color=primary")
                        ui.button("Rapor", on_click=lambda: core.handle(RaporAl())).props(
                            "size=lg color=primary"
                        )
                        ui.button("Yedekle", on_click=lambda: core.handle(YedekAl())).props(
                            "size=lg color=primary"
                        )
                    veri_formu()
                    saat_formu(state)
                    ui.button("Öğrenci bul", on_click=lambda: start_mod(Mod.ARA)).props(
                        "size=lg color=primary"
                    )
                    ogrenci_paneli(state)
                    supheli_paneli(state)
                    ui.label("Sıkışan atımlar").classes("text-2xl")
                    if not state.sikisma_atimlari:
                        ui.label("Sıkışan atım yok").classes("text-xl")
                    for atim in state.sikisma_atimlari:
                        with ui.row().classes("items-center gap-4"):
                            ui.label(
                                f"{atim.zaman:%d.%m.%Y %H:%M} - öğrenci: {atim.ogrenci_no or 'yok'}"
                            ).classes("text-xl")
                            ui.button(
                                "Onayla",
                                on_click=lambda _, i=atim.id: core.handle(SikismaOnayla(i)),
                            ).props("color=positive")
                    with ui.row().classes("gap-4"):
                        if typing.onay == "kapat":
                            onay_satiri(lambda: core.handle(Kapat()))
                        else:
                            ui.button("Kapat", on_click=lambda: onay_iste("kapat")).props(
                                "size=lg color=negative"
                            )
                        ui.button("Çık", on_click=lambda: core.handle(YoneticidenCik())).props(
                            "size=lg flat"
                        )
                case Ekran.ANA if typing.mod is Mod.NUMARA:
                    ui.label("Okul numaranı gir").classes("text-3xl")
                    keypad(submit_numara, "Tamam", Klavye.RAKAM)
                case Ekran.ANA if typing.mod is Mod.ADMIN_PIN:
                    ui.label("Yönetici PIN'i").classes("text-3xl")
                    keypad(submit_admin_pin, "Giriş", Klavye.RAKAM, mask=True)
                case Ekran.ANA:
                    ui.button(
                        "Puan için numaranı gir", on_click=lambda: start_mod(Mod.NUMARA)
                    ).props("size=xl color=primary")
                    ui.button("Yönetici", on_click=lambda: start_mod(Mod.ADMIN_PIN)).props(
                        "size=sm flat"
                    )
                case Ekran.VERI_TOPLAMA:
                    ui.label("Veri toplama modu").classes("text-4xl font-bold")
                    sinif_adi = state.veri_sinif.value if state.veri_sinif else ""
                    ui.label(f"Sınıf: {sinif_adi}").classes("text-3xl")
                    ui.label(f"Nesne: {state.veri_nesne_id}").classes("text-3xl")
                    ui.label(f"Atım: {state.veri_atim_sayisi} (puan yazılmaz)").classes("text-2xl")
                    ui.button("Bitir", on_click=lambda: core.handle(Bitir())).props(
                        "size=xl color=primary"
                    )
                case Ekran.SIKISMA | Ekran.BAKIMDA | Ekran.HAZNE_DOLU:
                    pass

    def start_mod(mod: Mod, buffer: str = "") -> None:
        typing.mod = mod
        typing.buffer = buffer
        typing.onay = None
        reset_pin()
        render(core.screen, force=True)

    def refresh() -> None:
        core.handle(Tick())
        result = camera.take_result()
        if result is not None:
            core.handle(result)
        state = core.screen
        render(state)
        for guncelle in live:
            guncelle(state)
        total.set_text(str(state.toplam_pil))
        home = state.ekran is Ekran.ANA and typing.mod is None
        battery_box.set_visibility(home or state.ekran is Ekran.OTURUM)
        idle = (
            "Pil atabilirsin"
            if state.ekran in (Ekran.ANA, Ekran.OTURUM) and typing.mod is None
            else ""
        )
        status.set_text(state.mesaj or idle or " ")
        uyari = "bg-amber-400 text-slate-900"
        normal = "bg-slate-800 text-emerald-300"
        status.classes(
            add=uyari if state.mesaj else normal,
            remove=normal if state.mesaj else uyari,
        )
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
    camera = MockCamera(KareArsivi(Path(os.environ.get("PILMATIK_VERI", "veri"))))
    core = Pilmatik(
        hardware,
        camera,
        SystemClock(),
        SqliteStore(db_path),
        MockSistem(app.shutdown),
        MockUsb(Path(os.environ.get("PILMATIK_USB", "usb"))),
    )

    @ui.page("/")
    def index() -> None:
        build_page(core, hardware, camera)

    ui.run(title="Pilmatik", port=8080, reload=False, show=False, dark=True)


if __name__ in {"__main__", "__mp_main__"}:
    main()
