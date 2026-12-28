"""docs/pilmatik-atim-animasyonu.html içindeki 3D sahneyi güncel CAD modelinden yeniler.

Kullanım (dizüstünde): `uv run --group cad python scripts/animasyon_guncelle.py`

Basılan parçalar, bağlantı elemanları ve kart vekilleri `on_panel` ve `kasa_ic` montajlarından
gelir. CAD'de karşılığı olmayan ayrıntılar (Pi 5'in üretici STEP'inden gelen konnektörleri,
buzzer, kapak sensörü, IR3, kova hacmi) sayfanın kendi sahnesinden alınıp güncel yerine taşınır;
bu yüzden komut tekrar tekrar çalıştırılabilir. Kablo güzergâhları şematiktir. Pil yolları ve
sayfanın kodu değişmez.
"""

from __future__ import annotations

import base64
import json
import re
from pathlib import Path
from typing import Any

import numpy as np
from build123d import Box, Location, Part

from pilmatik_cad.assembly import build_assembly, moves_with_tray
from pilmatik_cad.params import DEFAULT, Params
from pilmatik_cad.parts.electronics import ElectronicsLayout
from pilmatik_cad.parts.front_panel import PanelLayout
from pilmatik_cad.parts.ir_sensor import ir_sites

PAGE = Path(__file__).parents[1] / "docs" / "pilmatik-atim-animasyonu.html"
JSON_RE = re.compile(r'(<script type="application/json" id="pm-scene-json">)(.*?)(</script>)', re.S)
B64_RE = re.compile(r'(<script type="text/plain" id="pm-scene-b64">)(.*?)(</script>)', re.S)
TOLERANCE = 0.1
ANGULAR_TOLERANCE = 0.35

# Elektronik öğelerin sayfadaki malzeme türü (sayfada `ELEC`).
ELEC_KINDS = {
    "elektronik_tablasi": "plate",
    "active_cooler": "cooler",
    "klemens_karti": "pcb_blue",
    "idc_soket_pi": "header",
    "idc_soket_klemens": "header",
    "sigorta_yuvasi": "chip",
    "servo_kapasitoru": "cap",
    **{f"pi_aralayici_{k}": "standoff" for k in range(1, 5)},
}
# Pi'nin vekili yerine üretici modeli, kablo hacimleri yerine çizilen kablolar gösterilir.
SKIP = {"pi5", "idc_serit_kablo", "kamera_kablosu_pi", "hdmi_kablosu", "dokunmatik_kablosu"}
KEEP_FIXED = ("kova", "kapak_sensoru", "ir3_modul")
# Klemens kutuplarının soldan sağa sırası (şematik).
POLES = ("ir1", "ir2", "ir3", "buzzer", "led", "servo", "dokunmatik", "kapak", "5v")

Mesh = tuple[np.ndarray, np.ndarray]


def tessellate(shape: Any) -> Mesh:
    vertices, triangles = shape.tessellate(TOLERANCE, ANGULAR_TOLERANCE)
    points = np.array([(v.X, v.Y, v.Z) for v in vertices], dtype="<f4")
    return points, np.array(triangles, dtype="<u4").reshape(-1)


def read_meshes(scene: dict[str, Any], blob: bytes) -> dict[str, tuple[dict[str, Any], Mesh]]:
    out = {}
    for item in scene["items"]:
        (vo, vn), (io, count) = item["v"], item["i"]
        points = np.frombuffer(blob, "<f4", vn * 3, vo).reshape(-1, 3)
        out[item["name"]] = (item, (points, np.frombuffer(blob, "<u4", count, io)))
    return out


def terminal_xz(params: Params) -> tuple[dict[str, float], float, float]:
    """Kutupların x'i, klemens sırasının z ortası ve üst yüzünün y'si."""
    lay, b = ElectronicsLayout(params), params.breakout
    pitch = b.terminal_length / len(POLES)
    x0 = lay.breakout_x_left + (b.length - b.terminal_length) / 2
    xs = {name: x0 + pitch * (k + 0.5) for k, name in enumerate(POLES)}
    z = lay.breakout_top_z - b.height + b.terminal_from_far_edge + b.terminal_depth / 2
    return xs, z, lay.board_bottom_y + b.thickness + b.terminal_height


def wires(params: Params, delta: np.ndarray) -> list[dict[str, Any]]:
    """Şematik kablo güzergâhları (modül koordinatı)."""
    lay = ElectronicsLayout(params)
    xs, tz, ty = terminal_xz(params)
    lane_y = ty + 9

    def pole(name: str) -> list[list[float]]:
        return [[xs[name], lane_y, tz - 9], [xs[name], ty, tz]]

    def wire(name: str, signal: str, kind: str, gpio: int | None, cores: int, pts: Any) -> Any:
        points = [[round(float(c), 2) for c in p] for p in pts]
        return dict(name=name, signal=signal, kind=kind, gpio=gpio, cores=cores, pts=points)

    dx, dy, dz = delta
    csi = lay.csi_exit.position
    idc_x = lay.header_x
    jack = lay.dc_jack_lead.position
    led = [
        wire(
            f"LED şerit {side}",
            "led",
            "power",
            None,
            2,
            [
                [s * 45, 193, -20],
                [s * 52, 225, -36],
                [s * 60, 248, -75],
                [s * 60, 262, -150],
                [s * 48, lane_y, -190],
                *pole("led"),
            ],
        )
        for side, s in (("sol", -1), ("sağ", 1))
    ]
    return [
        wire(
            "IR1 modülü (FC-51)",
            "ir1",
            "signal",
            17,
            3,
            [[-101, 151.6, -111], [-108, 180, -120], [-100, 240, -155], *pole("ir1")],
        ),
        wire(
            "IR2 modülü (FC-51)",
            "ir2",
            "signal",
            27,
            3,
            [[-92, 204, -147], [-98, 228, -158], [-82, 256, -178], *pole("ir2")],
        ),
        wire(
            "IR3 modülü (hazneyle gelecek)",
            "ir3",
            "signal",
            22,
            3,
            [[-74, 266, -178], [-56, 268, -192], *pole("ir3")],
        ),
        wire(
            "Servo MG90S",
            "servo",
            "signal",
            12,
            3,
            [[60, 173, -122], [68, 225, -135], [64, 252, -165], [40, 268, -190], *pole("servo")],
        ),
        *led,
        wire(
            "Buzzer",
            "buzzer",
            "signal",
            24,
            2,
            [[46, 247, -112], [57, 256, -130], [56, 266, -180], [20, 270, -194], *pole("buzzer")],
        ),
        wire(
            "Kapak sensörü",
            "kapak",
            "signal",
            25,
            2,
            [[78, 290, -200], [66, 275, -198], [25, 270, -194], *pole("kapak")],
        ),
        wire(
            "Kamera CSI (22→15)",
            "csi",
            "ribbon",
            None,
            3,
            [[0, 221, -52.5], [0, 236, -52.5], [0, 246, -58], [csi[0], csi[1], csi[2]]],
        ),
        wire(
            "micro HDMI → HDMI",
            "hdmi",
            "hdmi",
            None,
            1,
            [
                [-7.4, 57, 153],
                [-10, 110, 135],
                [-14, 200, 110],
                [-18, 248, 40],
                [-17 + dx, 262 + dy, -36 + dz],
                [-17 + dx, 252 + dy, -54 + dz],
            ],
        ),
        wire(
            "Ekran 26 pin → klemens (8 tel)",
            "dokunmatik",
            "signal",
            None,
            4,
            [
                [0.9, 60, 92],
                [4, 110, 102],
                [24, 200, 92],
                [58, 252, 20],
                [66, 262, -100],
                [58, 268, -184],
                [24, 271, -196],
                *pole("dokunmatik"),
            ],
        ),
        wire(
            "40 pin IDC şerit",
            "idc",
            "ribbon",
            None,
            3,
            [
                [idc_x, lay.idc_y, lay.pi_socket_z[0]],
                [idc_x, lay.idc_y + 0.5, (lay.pi_socket_z[0] + lay.breakout_socket_z[1]) / 2],
                [idc_x, lay.idc_y, lay.breakout_socket_z[1]],
            ],
        ),
        wire(
            "27 W USB-C (Pi beslemesi)",
            "usbc",
            "usb",
            None,
            1,
            [
                [-41, 344, -30],
                [-39, 294, -42],
                [-31 + dx, 265 + dy, -39 + dz],
                [-31 + dx, 251 + dy, -55 + dz],
            ],
        ),
        wire(
            "5 V 3 A (servo + LED), sigortadan",
            "5v",
            "power",
            None,
            2,
            [
                [46, 344, -160],
                [60, 284, -162],
                [54, 258, -166],
                list(jack),
                [17, jack[1], jack[2]],
                *pole("5v"),
            ],
        ),
    ]


def main() -> None:
    params = DEFAULT
    html = PAGE.read_text(encoding="utf-8")
    scene = json.loads(JSON_RE.search(html)[2])  # type: ignore[index]
    old = read_meshes(scene, base64.b64decode(B64_RE.search(html)[2]))  # type: ignore[index]

    entries: list[tuple[dict[str, Any], Mesh]] = []
    seen: set[str] = set()

    def add(name: str, mesh: Mesh, **extra: Any) -> None:
        assert name not in seen, name
        seen.add(name)
        base = {"name": name, "part": name, "printed": False, "moving": False}
        entries.append(({**base, **extra}, mesh))

    for assembly in ("on_panel", "kasa_ic"):
        for item in build_assembly(assembly, params).items:
            if item.name in SKIP or item.name in seen:
                continue
            extra: dict[str, Any] = {
                "part": item.part,
                "printed": item.printed,
                "moving": moves_with_tray(item.name),
            }
            if item.name in ELEC_KINDS:
                extra |= {"group": "elec", "kind": ELEC_KINDS[item.name]}
            add(item.name, tessellate(item.shape), **extra)

    # Kabartma yazı ayrı renkte görünsün diye ayrı katı (panel yüzünden kıl payı önde).
    panel = PanelLayout(params)
    letters = Part([s for line in panel.texts for s in panel.relief(line)])
    add("on_panel_yazi", tessellate(letters.moved(Location((0, -0.05, 0)))), printed=True)

    lay = ElectronicsLayout(params)
    xs, tz, ty = terminal_xz(params)
    b = params.breakout
    for name, x in xs.items():
        width = b.terminal_length / len(POLES) - 0.6
        block = Box(width, b.terminal_height + 0.4, b.terminal_depth + 0.4)
        shape = block.moved(Location((x, ty - b.terminal_height / 2 + 0.2, tz)))
        add(f"klemens_{name}", tessellate(shape), group="elec", kind="terminal")

    # Sayfadan alınan ayrıntılar: Pi'nin alt yüzünün merkezine ve buzzer'ın yerine göre taşınır.
    pi = [
        lay.pi_x0 + params.pi5.board_length / 2,
        lay.board_bottom_y,
        (lay.pi_top_z + lay.pi_bottom_z) / 2,
    ]
    delta = np.array(pi) - np.array(scene["elec"]["pi_origin"])
    buzzer = [46.0, lay.y_front, -112.0]
    buzzer_delta = np.array(buzzer) - np.array(scene["elec"]["buzzer"])
    for name, (item, (points, index)) in old.items():
        if name.startswith("pi5_") and "aralayici" not in name and name != "pi5_active_cooler":
            shift = delta
        elif name == "buzzer":
            shift = buzzer_delta
        elif name in KEEP_FIXED or name == "ir3_verici":
            shift = np.zeros(3)
        else:
            continue
        new_name = "ir3_modul" if name == "ir3_verici" else name
        moved = (points + shift).astype("<f4")
        add(new_name, (moved, index), group="elec", kind=item["kind"])

    blob = bytearray()
    items = []
    for entry, (points, index) in entries:
        entry["v"] = [len(blob), len(points)]
        blob += points.astype("<f4").tobytes()
        entry["i"] = [len(blob), len(index)]
        blob += index.astype("<u4").tobytes()
        items.append(entry)

    # IR ışınları: mercekten kanalın karşı duvarına.
    beams = {}
    for site in ir_sites(params):
        y, z = site.center
        beams[site.name] = [[site.lens_x(params), y, z], [site.wall_inner, y, z]]

    # Sayfadaki USB-C ve HDMI uçları Pi'nin ilk (0, 248.48, -84) konumuna göre yazılmıştı.
    first_pi = np.array([0.0, 248.47646709192585, -84.0])
    scene |= {
        "items": items,
        "beams": beams,
        "wires": wires(params, np.array(pi) - first_pi),
        "elec": {"pi_origin": pi, "buzzer": buzzer},
    }
    text = json.dumps(scene, ensure_ascii=False, separators=(",", ":"))
    data = base64.b64encode(bytes(blob)).decode()
    html = JSON_RE.sub(lambda m: m[1] + text + m[3], html)
    html = B64_RE.sub(lambda m: m[1] + data + m[3], html)
    html = re.sub(
        r"Montaj yükleniyor \([^)]*\)",
        f"Montaj yükleniyor ({len(items)} parça, {len(blob) / 1e6:.1f} MB)",
        html,
    )
    PAGE.write_text(html, encoding="utf-8")
    print(f"{PAGE}: {len(items)} öğe, {len(blob) / 1e6:.1f} MB sahne")


if __name__ == "__main__":
    main()
