"""Parça kaydı: basılacak her parça burada adıyla kayıtlıdır.

Her parça parametre kaynağından (`Params`) üretilir ve baskı yönünde, tabanı z=0'da döner.
Üretim komutu ve "her parça baskı sınırına sığar" testi bu kaydı dolaşır; yeni parça eklemek
için modülünü yazıp `PARTS`'a bir `PartSpec` eklemek yeter.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from functools import partial

from build123d import Part

from pilmatik_cad.params import Finish, Material, Params
from pilmatik_cad.parts.chute import chute, chute_assembled
from pilmatik_cad.parts.coupon import tolerance_coupon, tolerance_coupon_tongue
from pilmatik_cad.parts.display_frame import (
    DISPLAY_FRAME_PART,
    display_frame,
    display_frame_assembled,
)
from pilmatik_cad.parts.dome import (
    DIFFUSER_PART,
    DOME_PART,
    diffuser,
    diffuser_assembled,
    dome,
    dome_assembled,
)
from pilmatik_cad.parts.electronics import (
    ELECTRONICS_PART,
    electronics_tray,
    electronics_tray_assembled,
)
from pilmatik_cad.parts.entry_rail import (
    entry_body,
    entry_body_assembled,
    entry_flap,
    entry_flap_assembled,
    rail_end,
    rail_segment_assembled,
    rail_upper,
)
from pilmatik_cad.parts.front_panel import (
    CLIP_PART,
    LOWER_PART,
    UPPER_PART,
    clip_part,
    front_panel,
    front_panel_assembled,
)
from pilmatik_cad.parts.front_panel import SPLICE_PART as PANEL_SPLICE_PART
from pilmatik_cad.parts.front_panel import splice_part as panel_splice_part
from pilmatik_cad.parts.ir_sensor import IR_HOLDER_PART
from pilmatik_cad.parts.return_channel import (
    return_channel,
    return_channel_assembled,
    return_lid,
    return_lid_assembled,
)
from pilmatik_cad.parts.skeleton import (
    BEAM_PART,
    SIDES,
    SPLICE_PART,
    beam_part,
    frame_assembled,
    frame_name,
    frame_part,
    ir_holder_part,
    splice_part,
)
from pilmatik_cad.parts.tray import (
    cradle,
    cradle_assembled,
    servo_clamp,
    servo_clamp_assembled,
    tray,
    tray_assembled,
)


@dataclass(frozen=True)
class PartSpec:
    name: str
    # Baskı yönünde (taban z=0) üretir.
    build: Callable[[Params], Part]
    material: Material = Material.PLA
    # Montajdaki adet (baskı ve montaj listesi).
    count: int = 1
    # Montaj koordinatında üretir; yoksa parça baskı yönüyle montajda aynı konumdadır.
    build_assembled: Callable[[Params], Part] | None = None
    # Baskı rengi: kameranın gördüğü yüzeyler (tabla, yatak) mat siyah.
    finish: Finish = Finish.ANY


_SKELETON_FRAMES = tuple(
    PartSpec(
        frame_name(side, piece),
        partial(frame_part, side=side, piece=piece),
        build_assembled=partial(frame_assembled, side=side, piece=piece),
    )
    for piece in ("on", "arka")
    for side, _ in SIDES
)


PARTS: tuple[PartSpec, ...] = (
    PartSpec("tolerans_kuponu", tolerance_coupon),
    PartSpec("tolerans_kuponu_dil", tolerance_coupon_tongue),
    PartSpec("giris_agzi_govde", entry_body, build_assembled=entry_body_assembled),
    PartSpec("giris_kapagi", entry_flap, build_assembled=entry_flap_assembled),
    PartSpec("ray_ust", rail_upper, build_assembled=lambda p: rail_segment_assembled(p, 0)),
    PartSpec("ray_son", rail_end, build_assembled=lambda p: rail_segment_assembled(p, 1)),
    PartSpec("tabla", tray, build_assembled=tray_assembled, finish=Finish.MATTE_BLACK),
    PartSpec("tabla_yatagi", cradle, build_assembled=cradle_assembled, finish=Finish.MATTE_BLACK),
    PartSpec("servo_kelepcesi", servo_clamp, build_assembled=servo_clamp_assembled),
    PartSpec("oluk", chute, build_assembled=chute_assembled),
    PartSpec("iade_kanali", return_channel, build_assembled=return_channel_assembled),
    PartSpec("iade_kanali_tavani", return_lid, build_assembled=return_lid_assembled),
    # Ekran çerçevesi: görünen yüzü ön panelin arkasında kalır, rengi serbest.
    PartSpec(DISPLAY_FRAME_PART, display_frame, build_assembled=display_frame_assembled),
    # Ön panel iki parça; ek levhası ve kanca solda ve sağda aynı parçadır.
    *(
        PartSpec(
            name,
            partial(front_panel, name=name),
            build_assembled=partial(front_panel_assembled, name=name),
        )
        for name in (LOWER_PART, UPPER_PART)
    ),
    PartSpec(PANEL_SPLICE_PART, panel_splice_part, count=2),
    PartSpec(CLIP_PART, clip_part, count=2),
    *_SKELETON_FRAMES,
    # Kiriş ve ek levhası montajda iki yerde (ön/arka, sol/sağ) aynı parçadır.
    PartSpec(BEAM_PART, beam_part, count=2),
    PartSpec(SPLICE_PART, splice_part, count=2),
    # IR modül tutucusu: IR1 (tabla) ve IR2 (oluk) için aynı parça; IR3'ünki hazneyle (#25) gelir.
    PartSpec(IR_HOLDER_PART, ir_holder_part, count=2),
    # Kubbe: iç yüzeyleri mat siyah; ters basılır (plaka tablada). Difüzör ayrı ince beyaz plaka.
    PartSpec(DOME_PART, dome, build_assembled=dome_assembled, finish=Finish.MATTE_BLACK),
    PartSpec(
        DIFFUSER_PART,
        diffuser,
        count=2,
        build_assembled=diffuser_assembled,
        finish=Finish.WHITE,
    ),
    # Elektronik tablası (Pi 5, klemens kartı, havalandırma): ısıya dayansın diye PETG.
    PartSpec(
        ELECTRONICS_PART,
        electronics_tray,
        material=Material.PETG,
        build_assembled=electronics_tray_assembled,
    ),
)


def part_spec(name: str) -> PartSpec:
    for spec in PARTS:
        if spec.name == name:
            return spec
    raise KeyError(f"kayıtlı parça yok: {name}; kayıtlı olanlar: {[s.name for s in PARTS]}")


def build_part(name: str, params: Params) -> Part:
    return part_spec(name).build(params)


def build_assembled_part(name: str, params: Params) -> Part:
    """Parçayı montaj koordinatında üretir (baskı yönüne döndürülmemiş)."""
    spec = part_spec(name)
    return (spec.build_assembled or spec.build)(params)
