"""Tek parametre kaynağı: Pilmatik'in bütün baskı ölçüleri burada, adlandırılmış durur.

Ölçülerin kaynağı `docs/proje-notlari.md` ("3D tasarım" bölümü) ve spec #18. Birimler mm ve
derece. Bu modül build123d'ye bağlı değildir; parçalar, montaj ve testler ölçüleri buradan okur.

Doğrulanmamış (⚠) ölçüler parametre olarak durur ve doğrulanınca burada güncellenir:
- Camera Module 3 delik aralığı (PDF'ten okundu, kumpasla ölçülecek),
- kova ölçüsü (kutu alınana dek varsayım),
- ekranın HDMI fişi (90° açılı fişin ölçüleri, kablo alınınca ölçülecek).

Tolerans kuponu basılıp denenince seçilen paylar `Tolerances` alanlarına ve birleştirme yöntemi
`Params.joining` alanına girilir; sonraki bütün parçalar Zaxe X1'e göre kalibre olur. Birleştirme
kararı (2026-12-11): somun yuvası; heat-set insert kullanılmaz.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class JoiningMethod(Enum):
    """Parçaların birleştirme yöntemi (kuponla seçilir)."""

    HEAT_SET = "heat-set"
    NUT_TRAP = "somun yuvası"


class Material(Enum):
    PLA = "PLA"
    PETG = "PETG"


class Finish(Enum):
    """Baskı rengi: kameranın gördüğü iç yüzeyler mat siyah, diğerleri serbest."""

    ANY = "serbest"
    MATTE_BLACK = "mat siyah"
    # Işığı dağıtan ince plaka (kubbe difüzörü): beyaz, ince (≤ 1 mm) basılır.
    WHITE = "beyaz"


class ServoType(Enum):
    MG90S = "MG90S"
    MG996R = "MG996R"


class ReturnMouthLightBlock(Enum):
    """İade ağzının ışık kesme seçeneği; prototip seçer."""

    BRUSH_SEAL = "fırça conta yuvası"
    FELT_CURTAIN = "keçe perde yarığı"
    OPEN_HOOD = "kapaksız siper"


@dataclass(frozen=True)
class Range:
    """Kapalı aralık [low, high]."""

    low: float
    high: float

    def contains(self, value: float) -> bool:
        return self.low <= value <= self.high


@dataclass(frozen=True)
class Box3:
    x: float
    y: float
    z: float


@dataclass(frozen=True)
class PrintBounds:
    """Bir parçanın baskı yönünde sığması gereken hacim."""

    # Zaxe X1 baskı hacmi: 200×200×220 (kullanıcı doğruladı, 2026-12-01).
    printer_volume: Box3 = Box3(200.0, 200.0, 220.0)
    # Her eksende pay (etek/brim ve tabla kenarı için); parça sınırı = 190×190×210.
    margin: float = 10.0

    @property
    def part_limit(self) -> Box3:
        v = self.printer_volume
        return Box3(v.x - self.margin, v.y - self.margin, v.z - self.margin)


@dataclass(frozen=True)
class Tolerances:
    """Zaxe X1'e göre seçilen paylar (tolerans kuponundan). Kupon basılana dek varsayılan."""

    # Vida geçiş deliği: delik çapı = nominal + pay.
    hole_clearance: float = 0.2
    # Geçme dili/yuvası: yuva genişliği = dil genişliği + pay.
    fit_clearance: float = 0.2
    # M3 heat-set deliği çapı.
    heat_set_hole_diameter: float = 4.0
    # M3 somun yuvası: anahtar ağzı = somun anahtar ağzı + pay.
    nut_clearance: float = 0.2


@dataclass(frozen=True)
class Battery:
    """Pil dış ölçüsü. Silindir piller için diameter/length; 9V için kutu."""

    name: str
    diameter: float | None = None
    length: float | None = None
    box: Box3 | None = None


@dataclass(frozen=True)
class Batteries:
    aa: Battery = Battery("AA", diameter=14.5, length=50.5)
    aaa: Battery = Battery("AAA", diameter=10.5, length=44.5)
    c: Battery = Battery("C", diameter=26.2, length=50.0)
    d: Battery = Battery("D", diameter=34.2, length=61.5)
    nine_volt: Battery = Battery("9V", box=Box3(48.5, 26.5, 17.5))

    def all(self) -> tuple[Battery, ...]:
        return (self.aa, self.aaa, self.c, self.d, self.nine_volt)


@dataclass(frozen=True)
class Fasteners:
    """Vida, somun ve heat-set nominal ölçüleri."""

    m2: float = 2.0
    m2_5: float = 2.5
    m3: float = 3.0
    # M2 somun (DIN 934) ve silindir başlı vida (DIN 912): kamera kartı M2 vida + somunla
    # bağlanır (kubbe).
    m2_nut_across_flats: float = 4.0
    m2_nut_thickness: float = 1.6
    m2_head_diameter: float = 3.8
    m2_head_height: float = 2.0
    m2_screw_lengths: tuple[float, ...] = (4.0, 5.0, 6.0, 8.0, 10.0, 12.0, 16.0, 20.0)
    # M2.5 somun (DIN 934) ve silindir başlı vida (DIN 912): ekran kartı M2.5 vida + somunla
    # çerçeveye bağlanır (ekran çerçevesi).
    m2_5_nut_across_flats: float = 5.0
    m2_5_nut_thickness: float = 2.0
    m2_5_head_diameter: float = 4.5
    m2_5_head_height: float = 2.5
    m2_5_screw_lengths: tuple[float, ...] = (6.0, 8.0, 10.0, 12.0, 14.0, 16.0, 20.0)
    # Pi 5'i aralayıcılara bağlayan M2.5 vidanın satın alınan boyu.
    m2_5_screw_length: float = 5.0
    # M3 somun: anahtar ağzı ve kalınlık (DIN 934).
    m3_nut_across_flats: float = 5.5
    m3_nut_thickness: float = 2.4
    # M3 heat-set somun boyu (yaygın M3×5.7).
    m3_heat_set_length: float = 5.7
    # M3 silindir başlı vida (DIN 912): baş çapı, baş yüksekliği, satın alınabilen boylar.
    m3_head_diameter: float = 5.5
    m3_head_height: float = 3.0
    m3_screw_lengths: tuple[float, ...] = (
        *(4.0, 5.0, 6.0, 8.0, 10.0, 12.0, 14.0, 16.0, 18.0, 20.0, 22.0, 25.0),
        *(30.0, 35.0, 40.0, 45.0, 50.0, 60.0, 70.0, 80.0, 90.0, 100.0),
    )
    # Heat-set'te vidanın insert içine en az girdiği boy (mm). Vida boyu, cebin dibine
    # değmeyen en uzun standart boydur; bu kadar giremiyorsa liste üretilmez (hata).
    m3_min_engagement: float = 2.0


@dataclass(frozen=True)
class CouponTrials:
    """Tolerans kuponunda denenen değerler. Her biri kuponda kabartma etiketlidir."""

    hole_clearances: tuple[float, ...] = (0.0, 0.1, 0.2, 0.3, 0.4)
    fit_clearances: tuple[float, ...] = (0.0, 0.1, 0.2, 0.3, 0.4)
    heat_set_hole_diameters: tuple[float, ...] = (3.8, 4.0, 4.2, 4.4)
    nut_clearances: tuple[float, ...] = (0.0, 0.1, 0.2, 0.3, 0.4)
    # Geçme dili kesiti (yuva genişliği = dil genişliği + pay).
    tongue_width: float = 4.0
    tongue_height: float = 8.0
    tongue_length: float = 30.0
    groove_depth: float = 5.0


@dataclass(frozen=True)
class Bucket:
    """Hazne içindeki metal kova (⚠ kutu alınana dek varsayım)."""

    diameter: float = 130.0
    height: float = 180.0


@dataclass(frozen=True)
class EntrySlot:
    """Yarık giriş ağzı (ön panelde yatay yarık).

    `width` pilin boyuna (yan yatan pilin ekseni, X), `height` pilin çapına (Z) bakar: D pil
    (Ø34.2×61.5) yan yatıp yuvarlanarak girer, 9V (48.5×26.5×17.5) düz yüzüyle geçer. Ağız
    ölçüsü ~38×66'dır; uzun kenar yatay yönde olmalıdır, çünkü pil raya yan yatık iner.
    """

    width: float = 66.0
    height: float = 38.0


@dataclass(frozen=True)
class Rail:
    """Eğimli ray. Değerleri prototip belirler."""

    angle_deg: float = 45.0
    angle_range: Range = Range(40.0, 45.0)
    end_angle_deg: float = 30.0
    end_angle_min_deg: float = 30.0


@dataclass(frozen=True)
class EntryModule:
    """Giriş ağzı + ray modülünün ölçüleri (ağız plakası, yan yanaklar, ray, giriş kapağı).

    Modül koordinatı: orijin ağız tabanının ön yüzdeki orta noktası; X genişlik, Y içeri
    (ön yüz y=0), Z yukarı.
    """

    plate_thickness: float = 4.0
    # Ray duvarları arası genişlik = ağız genişliği + 2 × bu pay.
    rail_side_clearance: float = 2.0
    rail_wall_thickness: float = 4.0
    # Duvar yüksekliği ray yüzeyine dik ölçülür.
    rail_wall_height: float = 20.0
    rail_floor_thickness: float = 4.0
    # Taban plakasının duvarın dışına taşan, vidalandığı kanat genişliği.
    rail_flange_width: float = 10.0
    # Eğik bölümlerin boyu (yüzey boyunca): üst bölüm `Rail.angle_deg`, son bölüm
    # `Rail.end_angle_deg` ile iner.
    rail_upper_length: float = 90.0
    rail_end_length: float = 50.0
    # Yanakların ray alt yüzünden aşağı inen kalınlığı (heat-set cebi ve iskelet bağlantısı için).
    cheek_depth_below_rail: float = 14.0
    # Ray tabanını yanağa bağlayan vida yerleri: her bölümde yüzey boyunca bu oranlarda.
    rail_screw_fractions: tuple[float, float] = (0.25, 0.75)
    # İç iskelete bağlanma noktaları: yanak dış yüzünde, yanak tabanından bu kadar yukarıda,
    # yanak uzunluğunun bu oranlarında.
    mount_height_above_bottom: float = 7.0
    mount_fractions: tuple[float, float] = (0.25, 0.75)
    # Heat-set cebi, insert boyundan bu kadar derin.
    heat_set_depth_extra: float = 0.8
    # Giriş kapağı.
    flap_thickness: float = 2.4
    flap_hinge_radius: float = 2.5
    flap_hinge_gap: float = 0.4
    flap_hinge_above_slot: float = 7.0
    flap_floor_clearance: float = 1.0
    flap_open_angle_deg: float = 80.0
    # Kapağın ön yüzünde (dışa bakan, ağızdan görünen) kabartma yazı: satırlar yukarıdan aşağı,
    # her satırın en büyük yazı boyu (font boyu, mm). Satır ağız genişliğine sığmazsa boyu
    # sığacak kadar küçültülür. Baskıda ön yüz yukarı baktığından harfler desteksiz çıkar;
    # kabartma ağız plakasının arkasıyla kapak arasındaki boşluğa (3 mm) sığar.
    flap_text_lines: tuple[str, ...] = (
        "ISPARTA BIST MTAL",
        "BİLİŞİM TEKNOLOJİLERİ ALANI",
        "MURAT ULUG",
    )
    flap_text_sizes: tuple[float, ...] = (6.5, 6.5, 6.0)
    flap_text_height: float = 0.6
    flap_text_line_gap: float = 3.0
    # Yazının ağız kenarlarından (yarık iç kenarı) içeride bırakılan pay.
    flap_text_margin: float = 2.5
    flap_text_font: str = "Arial"
    # Menteşe kulakları (ağız plakasından içeri uzanan, mili tutan).
    hinge_ear_thickness: float = 8.0
    hinge_ear_half_height: float = 6.0


@dataclass(frozen=True)
class ServoSpec:
    """Servo gövdesi, flanşı, mili ve çift kollu kornası (⚠ üretici çizimlerinden yaklaşık).

    Servo yatık takılır: mil ekseni X, uzun kenar Y, genişlik Z. `top_to_flange`: mil tarafındaki
    üst yüzden flanşın mil tarafındaki yüzüne mesafe. `shaft_length`: üst yüzden mil ucuna kadar;
    tabla ucu ile hazne duvarı arasındaki boşluğu da bu belirler.
    """

    body_length: float
    body_width: float
    body_height: float
    flange_length: float
    flange_thickness: float
    top_to_flange: float
    # Mil ekseninin gövdenin yakın kısa kenarına uzaklığı (uzun kenar boyunca).
    shaft_offset: float
    spline_diameter: float
    shaft_length: float
    horn_arm_length: float
    horn_arm_width: float
    horn_hub_diameter: float
    horn_thickness: float
    # Korna vida deliklerinin mil eksenine uzaklığı (kol boyunca, iki yanda).
    horn_screw_offset: float
    # Milin ucundaki merkez vida başı için tabla ucunda açılan cep çapı.
    center_screw_recess_diameter: float
    # Kütle (g), ağırlık merkezi yaklaşımı için (⚠ üretici verisi).
    mass: float


@dataclass(frozen=True)
class Servos:
    mg90s: ServoSpec = ServoSpec(
        body_length=22.8,
        body_width=12.2,
        body_height=22.7,
        flange_length=32.5,
        flange_thickness=2.5,
        top_to_flange=4.0,
        shaft_offset=6.0,
        spline_diameter=4.8,
        shaft_length=6.0,
        horn_arm_length=22.0,
        horn_arm_width=7.0,
        horn_hub_diameter=8.0,
        horn_thickness=2.0,
        horn_screw_offset=8.0,
        center_screw_recess_diameter=8.0,
        mass=13.4,
    )
    mg996r: ServoSpec = ServoSpec(
        body_length=40.7,
        body_width=19.7,
        body_height=37.0,
        flange_length=54.4,
        flange_thickness=2.5,
        top_to_flange=12.0,
        shaft_offset=10.0,
        spline_diameter=5.8,
        shaft_length=7.5,
        horn_arm_length=38.0,
        horn_arm_width=9.0,
        horn_hub_diameter=14.0,
        horn_thickness=3.0,
        horn_screw_offset=14.0,
        center_screw_recess_diameter=9.0,
        mass=55.0,
    )

    def spec(self, servo: ServoType) -> ServoSpec:
        return self.mg90s if servo is ServoType.MG90S else self.mg996r


@dataclass(frozen=True)
class IRModule:
    """FC-51 / MH-B IR engel sensörü modülü (karar 2026-12-15; LM393, 3-pin OUT-GND-VCC).

    Yansımalı: şeffaf IR LED ışık yollar, siyah fotodiyot yansıyanı görür; eşik trimpotla
    ayarlanır, OUT nesne varken LOW. Kullanıcı kumpasla ölçtü (2026-12-15): kart 32 × 14.5 mm,
    LED ve pinlerle toplam boy 45 mm, LED ucu kart kenarından 9 mm, montaj deliği (Ø3) LED
    tarafındaki kenardan 24.3 mm (genişlikte ortada), iki LED gövdesi arası 2 mm (merkezler 7 mm).
    En yüksek bileşen karttan 6.6 mm (satıcı ölçüsü, ölçülmedi). LED'ler kartın ön kenarından kart
    düzlemine paralel uzanır.

    Modül yerel koordinatı: x' LED ekseni (algılama yönü, kanala doğru), y' iki LED'in dizildiği
    yön, z' kart normali (bileşen yüzü). Orijin: kartın ön kenarı, iki LED ekseninin ortası.
    """

    board_length: float = 32.0
    board_width: float = 14.5
    board_thickness: float = 1.6
    # Kartın alt yüzünden en yüksek bileşene (trimpot, LED üstü).
    height: float = 6.6
    led_diameter: float = 5.0
    # LED tabanındaki kenar (flanş) çapı; ⚠ yaklaşık.
    flange_diameter: float = 5.8
    led_pitch: float = 7.0
    # LED ekseninin kartın üst yüzünden yüksekliği (LED kartın üstüne yatık oturur).
    led_axis_above_board: float = 2.5
    # LED ucunun (mercek) kartın ön kenarından uzaklığı.
    led_reach: float = 9.0
    hole_diameter: float = 3.0
    hole_from_back: float = 7.7
    # Arka kenardan çıkan 3 pin (düz) ve dişi jumper başlığı: boy, genişlik, yükseklik.
    pin_length: float = 4.0
    connector_length: float = 14.0
    connector_width: float = 8.6
    connector_height: float = 2.6
    # Merceğin kanal iç yüzünden geride durduğu boy (LED duvar deliğinin içinde, korunur) ve kart
    # ön kenarının duvar dış yüzüne en az uzaklığı.
    lens_recess: float = 1.0
    wall_gap: float = 0.5


@dataclass(frozen=True)
class IRHolder:
    """IR modül tutucusu: iskeletin dış yüzüne iki M3 ile bağlanan L braket (flanş + yatak).

    Kart yatağın üstündeki iki rayda durur (alttaki lehim uçları yatağa değmez), montaj
    deliğinden M3 vidayla yatağa bağlanır; vida yataktaki yarıktan geçer, somun alttaki altıgen
    kanalda kayar ama dönmez. Yarık, aynı tutucunun IR1 (tabla) ve IR2 (oluk) yerinde kartı
    farklı derinlikte tutmasını sağlar (tek parça, iki yer).
    """

    flange_thickness: float = 4.0
    bed_thickness: float = 4.0
    # Kartın yatak üstünden yüksekliği (ray yüksekliği) ve ray genişliği (kartın kenar altında).
    rail_height: float = 2.0
    rail_width: float = 1.2
    # Kartın iki yanındaki dudaklar: boşluk ve kalınlık.
    side_clearance: float = 0.3
    lip_thickness: float = 1.6
    # Flanş ve iskelet penceresinin kart kesitinin çevresinde bıraktığı pay.
    window_margin: float = 0.8
    # Yatağın kartın arka kenarından taşan boyu; yarık uçlarının ek payı.
    bed_overhang: float = 1.0
    slot_margin: float = 0.5


@dataclass(frozen=True)
class Tray:
    """Üç konumlu devrilen tabla ve onu taşıyan yatak (plakalar, ped duvarı, huni).

    Tabla koordinatı: mafsal ekseni X'e paralel; V-beşiğin dibi eksenin `axis_below_cradle`
    üstündedir, tabanı eksenin `base_thickness` altındadır.
    """

    length: float = 70.0
    # Sığ V-beşik: her iki yüzün yatayla açısı (⚠ varsayım, prototip belirler).
    v_cradle_angle_deg: float = 10.0
    # Beşiğin kenar yüksekliği (dibe göre); beşik yarı genişliği = kenar yüksekliği / tan(açı).
    cradle_edge_height: float = 4.0
    positions_deg: tuple[float, float, float] = (0.0, 45.0, -45.0)
    wall_gap_min: float = 5.0
    # IR1 ışını V-beşik dibinden bu kadar yukarıda.
    ir1_beam_height: float = 5.0
    servo: ServoType = ServoType.MG90S
    # Tablanın mil ekseninden tabanına kalınlık.
    base_thickness: float = 6.0
    # Mil ekseni beşik dibinin en az bu kadar altındadır; IR1 cepleri ve servo yuvası
    # çakışmasın diye gerekirse (büyük servo) arttırılır.
    axis_below_cradle_min: float = 6.0
    # Ray bitişinden (yüzey ucu) tablanın ray tarafındaki üst kenarına yatay boşluk ve düşey iniş.
    rail_gap: float = 18.0
    entry_drop: float = 20.0
    # Yan plakalar ve servo yuvası.
    plate_thickness: float = 4.0
    # Servo yuvasının çevresi ile IR1 cebi arası en az et (mm).
    web_min: float = 1.5
    # Servo flanş sıkıştırma plakası: kalınlık, flanşa bastıran pabuç, yuva çevresi payı,
    # vidaların flanş ucundan uzaklığı. Kalınlık 4 mm: somun yuvasında vida somundan tam geçer,
    # ucu yatağın iç yüzünden (oluğa doğru) taşmaz (MG90S M3×12, MG996R M3×20).
    clamp_thickness: float = 4.0
    clamp_pad: float = 1.5
    clamp_margin: float = 2.0
    clamp_screw_offset: float = 4.5
    # Huni (kapalı çatı): yüzeyi yatayla bu açıda (≥ 45° desteksiz basılır), kalınlığı yüzeye dik,
    # tabla dönüş dairesine en az bu kadar uzak.
    roof_angle_deg: float = 45.0
    roof_thickness: float = 3.0
    roof_clearance: float = 5.5
    # Ped duvarı (tablanın +Y tarafında, sabit): kalınlık, yükseklik, köpük ped ölçüsü.
    pad_wall_thickness: float = 6.0
    pad_height: float = 28.0
    pad_foam_thickness: float = 3.0
    pad_foam_width: float = 60.0
    # Pilin ped duvarının alt kenarından geçerken bıraktığı en az boşluk.
    pad_clearance: float = 2.0
    # Düz yüzeyde pilin kaymaya başladığı eğim (sürtünme açısı, ⚠ PLA için varsayım).
    slide_start_deg: float = 25.0
    # Tabla ucundaki bağlantı cebi derinliği (korna/mil vidaları).
    end_pocket_depth: float = 10.0
    # İç iskelete bağlanma pedleri (her yan plakanın dış yüzünde üç ped): ped kenarı, üst iki
    # pedin plaka üst kenarından ve uçlarından içeriliği, alt pedin mil ekseninin altındaki
    # derinliği, heat-set cebinin dibinde kalan et. Ped kalınlığı plaka + ped cebe yetecek kadar.
    mount_pad_size: float = 12.0
    mount_inset: float = 6.0
    mount_low_below_axis: float = 38.0
    mount_skin: float = 1.5


@dataclass(frozen=True)
class Channel:
    """Oluk ve iade kanalının ortak ölçüleri (ikisi de tabla yüzeyinin devamında kayma yolu).

    İç genişlik, en uzun pilin (D) boyu + 2 × `side_clearance`. Dış yarı genişlik, tabla yatağı
    plakalarının iç yüzünden `plate_gap` içeridedir: kanallar plakaların arasına girer ve tablanın
    ucundan başlar.
    """

    side_clearance: float = 1.5
    plate_gap: float = 0.5
    floor_thickness: float = 4.0
    # Tabla ucundan (V-beşik yüzünün devrik uç noktası) kanal tabanının başlangıcına, yüzey
    # boyunca boşluk: tabla ile kanal arası ≥ `Tray.wall_gap_min` kalmalı.
    start_gap: float = 5.5
    # Kanal tabanı, tabla yüzeyinin devamından bu kadar aşağıdadır (yüzeye dik): basamak aşağıya
    # doğrudur, pil takılmaz.
    floor_drop: float = 1.0
    # Duvar et kalınlığı en az: heat-set cebi derinliği + bu et.
    wall_skin: float = 1.5


@dataclass(frozen=True)
class Chute:
    """Oluk: +45° tablanın kayma yolunun devamı, hazneye iner; IR2 ışını oluğun içinden geçer.

    Oluk girişi, tabla +45° devrilmişken pilin tablayı terk ettiği yere hizalıdır. Çıkışı
    (`ChuteLayout.outlet`) hazne/kova ağzının (#25) yerleştirileceği arayüzdür.
    """

    # Taban açısı (yatayla). Tabla yüzeyi 45° − V-beşik açısı kadardır; PLA'da kayma için en az
    # `Tray.slide_start_deg`.
    angle_deg: float = 35.0
    # Taban uzunluğu (yüzey boyunca) ve duvar yüksekliği (yüzeye dik).
    length: float = 60.0
    wall_height: float = 24.0
    # Giriş kenarından IR2 ışınına uzaklık (yüzey boyunca) ve ışının tabandan yüksekliği
    # (yüzeye dik). Işın, yatay yatan en ince pilin (AAA) çapından düşük olmalı ki oluğun
    # neresinde olursa olsun kessin.
    ir2_distance: float = 30.0
    ir2_beam_height: float = 5.0
    # İç iskelete bağlanma noktaları: dış yüzde, tabandan bu kadar yukarıda, bu uzunluk oranlarında.
    # Birinci nokta, büyük servonun (MG996R) iskeletteki servo penceresinin arkasında kalır.
    mount_height: float = 14.0
    mount_fractions: tuple[float, float] = (0.35, 0.85)


@dataclass(frozen=True)
class LightBlock:
    """İade ağzı ışık kesme seçeneklerinin ölçüleri (hazır malzeme: fırça şeridi, keçe/EVA)."""

    # Ağız tavanının bittiği yerden bu kadar içeride (yüzey boyunca).
    station_from_mouth: float = 14.0
    # Fırça conta: tavandaki şerit tutucunun yuvası (yüzey yönünde × derinlik) ve kıl kalınlığı;
    # kıllar tabana `brush_floor_gap` kala biter (esner, pil geçerken itilir).
    brush_holder_width: float = 6.0
    brush_holder_depth: float = 4.0
    brush_bristle_thickness: float = 3.0
    brush_floor_gap: float = 2.5
    # Keçe/EVA perde: kalınlık; tavan, yan duvar ve tabandaki yuva derinlikleri; perdenin yatay
    # yarığı (yükseklik) ve yarığın iki yanda bıraktığı kenar payı.
    felt_thickness: float = 2.5
    felt_lid_depth: float = 4.0
    felt_wall_depth: float = 2.0
    felt_floor_depth: float = 1.5
    felt_slit_height: float = 1.0
    felt_slit_margin: float = 6.0


@dataclass(frozen=True)
class ReturnChannel:
    """İade kanalı ve iade ağzı: −45° tablanın kayma yolunun devamı, ön yüzdeki ağza iner.

    Kanalın tabla tarafı açık oluktur (`trough_wall_height`); `lid_start`'tan sonra tavanla
    kapanan tünele döner. Tavan ayrı parçadır (desteksiz basılabilmesi için). Ağız ön yüzde
    (`mouth_y`, giriş ağzı plakasının ön yüzüyle aynı düzlem) biter; ağzın konumu ön panelle (#28)
    eşleşir (`ReturnLayout.mouth`).
    """

    angle_deg: float = 35.0
    # Tünel iç yüksekliği = D pil çapı + 2 × bu pay (yüzeye dik).
    clear_clearance: float = 2.0
    trough_wall_height: float = 24.0
    lid_thickness: float = 6.0
    # Tavanın kanal başından itibaren başladığı yer (yüzey boyunca): tabla −35°'de bile pili
    # kaydırırsa (yüzey eğimi 25°) pil tavanın önünden oluğa düşer; ray yanaklarının altında kalır.
    lid_start: float = 68.0
    mouth_y: float = 0.0
    # Kapaksız siper seçeneğinde duvarlar ve tavan, ağız düzleminin bu kadar dışına uzar.
    hood_overhang: float = 15.0
    # Tavan vidaları: tavan uzunluğunun bu oranlarında, her duvarın üstünde.
    lid_screw_fractions: tuple[float, float] = (0.12, 0.40)
    # İç iskelete bağlanma noktaları: dış yüzde, tabandan bu kadar yukarıda, kanal başından bu
    # uzaklıklarda (yüzey boyunca).
    mount_height: float = 12.0
    mount_distances: tuple[float, float] = (30.0, 100.0)


@dataclass(frozen=True)
class Skeleton:
    """İç iskelet (mekanizma düzeneğinin taşıyıcısı) ve kasa için ayrılan boş hacimler.

    Her yanda ön ve arka iki yan çerçeve (X'e dik levha), birleşim çizgisinde dış yüzden ek
    levhası; iki kiriş sol ve sağ çerçeveyi bağlar. Çerçeve, kenar çubuğu + bağlantı
    noktalarında ped + pedi kenara bağlayan çubuktan oluşur; aralar boştur (hafiflik, kablo).
    """

    frame_thickness: float = 8.0
    # Kenar çubuğu, ped ve bağlantı çubuğu genişliği.
    rim_width: float = 12.0
    # İç yüzden modül yüzüne uzanan vida taşıyıcısı (boss) yarıçapı.
    boss_radius: float = 5.0
    # Mekanizmanın en alçak noktası ile masaya basan taban arası.
    base_clearance: float = 3.0
    # Vida başı yuvası (havşa): çapı baş çapı + bu pay; yuvanın dibinde kalan en az et.
    counterbore_clearance: float = 0.5
    min_head_seat: float = 3.0
    # Kirişler (aynı parça, iki adet): yatay gövde (Y genişlik × kalınlık), uçlarda çerçeve iç
    # yüzüne oturan dikey flanşlar (X kalınlık × Z yükseklik); vida noktaları flanş kenarından.
    beam_web_width: float = 24.0
    beam_web_thickness: float = 6.0
    beam_flange_thickness: float = 8.0
    beam_flange_height: float = 30.0
    beam_screw_inset: float = 6.0
    # Kirişin üstünden geçen modüle (iade kanalı, oluk) en az boşluk.
    beam_clearance: float = 5.0
    # Ek levhası (ön ve arka çerçeveyi dış yüzden birleştirir): kalınlık, en çok Y genişlik
    # (modül vidalarının başlarına `counterbore_clearance` kala daraltılır).
    splice_thickness: float = 6.0
    splice_width: float = 40.0
    # Servo penceresi payı; servonun pencereden dışarı çekilebildiği yol. (IR modül pencereleri
    # `IRHolder` ölçülerinden türetilir.)
    servo_window_clearance: float = 3.0
    servo_access_travel: float = 30.0
    # Kasa bağlantı noktalarının kenar boyunca yerleri (oran).
    edge_fractions: tuple[float, float] = (1 / 3, 2 / 3)
    rear_edge_fractions: tuple[float, float] = (0.25, 0.75)
    front_edge_fractions: tuple[float, float] = (0.3, 0.7)
    # Boş hacimler: kova (hazne #25) oluk çıkışının altında, tabla yatağının arkasında; kova
    # yandaki bakım kapağından çekilir (çıkış yolu iki yana da boş). Kubbe (#24) tabla yatağının
    # üstünde, lensin üstüne `dome_above_lens` kadar.
    bucket_clearance: float = 5.0
    bucket_top_below_outlet: float = 15.0
    dome_half_width: float = 60.0
    dome_above_lens: float = 40.0
    # Ağırlık merkezinin ayak izi kenarına en az uzaklığı.
    com_margin: float = 10.0


@dataclass(frozen=True)
class Camera:
    """Camera Module 3 (standart) ve kamera kablosu.

    Kart yerel koordinatı: orijin lens ekseninin kartın arka yüzündeki noktası; +Y kablo
    konnektörüne doğru. Lens kartın ön yüzünden `lens_block_height` çıkar; konnektör arka
    yüzdedir ve kablo kartın +Y kenarından çıkar. ⚠ Kartın boyutları, lensin kart üstündeki yeri
    ve delik satırı kumpasla doğrulanacak.
    """

    # Lens ile tabla tabanı (V-beşik dibi) arası.
    lens_to_tray: float = 145.0
    lens_to_tray_range: Range = Range(140.0, 150.0)
    # Montaj delik aralığı (⚠ PDF'ten okundu, kumpasla ölçülecek).
    hole_spacing_x: float = 21.0
    hole_spacing_y: float = 12.5
    hole_diameter: float = 2.2
    cable_length: float = 300.0
    # Kart (25×24, 1 mm) ve lens ekseninin lens tarafındaki kart kenarına uzaklığı (⚠).
    board_width: float = 25.0
    board_height: float = 24.0
    board_thickness: float = 1.0
    lens_from_edge: float = 9.5
    # İlk delik satırının lens tarafındaki kart kenarına uzaklığı (⚠); ikinci satır
    # `hole_spacing_y` ötede. Varsayılan: ilk satır lens eksenindeki satırdır.
    hole_row_from_edge: float = 9.5
    # Lens bloğu (kare gövde) ve kartın ön yüzünden çıkıntısı; toplam kalınlık 11.5 mm
    # (konnektör + kart + lens bloğu).
    lens_block_size: float = 8.5
    lens_block_height: float = 8.5
    # Arka yüzdeki 15 pin FPC konnektörü: genişlik, kart kenarından içeri derinlik, yükseklik.
    connector_width: float = 17.5
    connector_depth: float = 5.0
    connector_height: float = 2.0
    # Dar kablo ucu (15 pin): şerit genişliği ve kalınlığı; kablonun kubbede ayrılan yolunun
    # kalınlığı (şerit + katlanma payı).
    ribbon_width: float = 16.0
    ribbon_thickness: float = 0.3
    corridor_thickness: float = 2.0
    # CSI şerit kablonun en küçük bükülme yarıçapı (keskin katlanma yok) ve kubbedeki
    # kablo yolunda kullanılan yarıçap.
    min_bend_radius: float = 5.0
    bend_radius: float = 8.0
    # Kablonun her iki ucunun konnektöre girdiği boy (⚠): yol uzunluğuna eklenir.
    connector_insertion: float = 4.0
    # Pi 5 ucundaki dar (22 pin, 0.5 mm) şerit: genişlik ve konnektöre doğru bu uç boyu (⚠
    # kablo satıcısına göre değişir). Kablo yolu bu uçta daralır.
    pi_ribbon_width: float = 12.5
    pi_end_length: float = 10.0


@dataclass(frozen=True)
class Dome:
    """Kamera ve LED kubbesi (iskeletin üstüne, tabla yatağının üzerine oturan kapak).

    Baskıda ters durur: kamera plakası tablada, duvarlar dışa doğru açılır (desteksiz). Montajda
    açık yüzü aşağıda, iskeletin üst kenarındadır.
    """

    wall: float = 3.0
    # Ön duvarın iç yüzü, lensten tabla tabanının ön kenarına çizilen görüş çizgisinden bu kadar
    # dışarıdadır: kamera tablanın bütününü görür, duvar yine de ray ucundan inen pilin
    # geçtiği yerin ötesinde durur.
    view_margin: float = 2.0
    # Kamera plakası kalınlığı: kart plakanın altına oturur, M2 somunları üstten yuvaya girer.
    plate_thickness: float = 5.0
    # Kartın çevresinde bırakılan boşluk (kubbe iç boşluğunun tavan dikdörtgeni).
    board_margin: float = 2.0
    # İskelet vidası bağlantısı: alt flanşın dikey kalınlığı (vida başı bu yükseklikte oturur) ve
    # dikey yüksekliği; flanşın üstünde baş yuvası (yandan açık yarık) vardır.
    screw_seat: float = 6.0
    flange_height: float = 6.0
    # Alt flanştan sonra dış yüzün içe doğru en çok eğimi (yatayla değil dikeyden; ≤ 45° desteksiz).
    outer_slope_deg: float = 45.0
    # Heat-set/somun yerine kubbe vidası başının yuva payı (baş çapı + pay).
    head_slot_clearance: float = 0.5
    # LED şerit (5 V, 8 mm geniş): kesilen boy, genişlik, kalınlık; yuvanın şerit çevresi payı.
    led_strip_length: float = 50.0
    led_strip_width: float = 8.0
    led_strip_thickness: float = 2.0
    led_pocket_margin: float = 0.5
    # Şeridin iç yüzeydeki yeri: kubbe tabanından yüksekliği ve şeridin önündeki hava boşluğu
    # (şerit yüzeyi ile difüzör arası).
    led_height_above_base: float = 40.0
    led_air_gap: float = 1.0
    # Cep yan duvardan derindir: duvar cebin arkasında dıştan bir kabartmayla kalınlaşır. Cep
    # tabanının arkasında kalan et, kabartmanın cebi çevreleyen payı ve LED telinin çıktığı delik.
    led_back_thickness: float = 2.0
    led_pad_margin: float = 1.2
    led_wire_hole: float = 3.0
    # Difüzör: ince beyaz plaka (PLA), şeridi örter ve iç yüzeyin oyuğuna (rabbet) oturur.
    diffuser_thickness: float = 0.8
    diffuser_overlap: float = 2.0
    # Kablo yolu: şeridin kubbe arka duvarına en az uzaklığı, kablonun duvardan çıktığı çentik
    # (genişlik × yükseklik) ve kubbenin dışına uzanan serbest uç.
    cable_wall_gap: float = 3.0
    cable_notch_width: float = 22.0
    cable_notch_height: float = 12.0
    cable_exit_stub: float = 20.0
    # Kablo konnektörünün üstündeki şeridin kart arka yüzünden yüksekliği.
    cable_slot_height: float = 1.0


@dataclass(frozen=True)
class PiBlock:
    """Pi 5 kartı üstündeki konnektör bloğu (⚠ resmi mekanik çizimden yaklaşık).

    `u`, `v` bloğun orta noktası (Pi koordinatı, `Pi5` belgesine bakın); `height` kartın üst
    yüzünden yükseklik. Blok kartın kenarından dışa taşabilir.
    """

    name: str
    u: float
    v: float
    size_u: float
    size_v: float
    height: float


@dataclass(frozen=True)
class Pi5:
    """Raspberry Pi 5: kart, montaj delikleri, konnektörler, 40 pin başlık ve Active Cooler.

    Pi koordinatı (vekil model ve `references.pi5_model`): `u` uzun kenar boyunca (0..85), `v`
    kısa kenar boyunca, `w` kartın alt yüzünden yukarı. v = 0 bağlantı kenarıdır (USB-C,
    micro-HDMI, iki CSI/DSI konnektörü); v = 56 kenarında 40 pin başlık vardır; sağ kısa kenarda
    (u = 85) USB ve Ethernet blokları durur. Ölçüler resmi mekanik çizimden yaklaşık (⚠):
    gerçek STEP `vendor_step` yolundaysa vekil yerine o kullanılır.
    """

    hole_diameter: float = 2.7
    hole_spacing_x: float = 58.0
    hole_spacing_y: float = 49.0
    # İlk deliğin kart köşesinden uzaklığı (kenardan 3.5 mm).
    hole_u0: float = 3.5
    hole_v0: float = 3.5
    board_length: float = 85.0
    board_width: float = 56.0
    board_thickness: float = 1.6
    # 40 pin kenarında IDC şerit kablo için boşluk.
    gpio_edge_clearance: float = 20.0
    # 40 pin başlık (2×20, 2.54 mm): ilk pinin u'su, uzunluk, genişlik, orta çizgisinin v'si,
    # siyah plastik taban yüksekliği.
    header_u0: float = 7.1
    header_length: float = 50.8
    header_width: float = 5.08
    header_v: float = 52.5
    header_base_height: float = 2.5
    # İki CSI/DSI (22 pin FPC) konnektörü bağlantı kenarında: kamera `csi_u`, ekran `dsi_u`
    # (⚠ resmi çizimden doğrulanacak). Konnektör kablo ağzı kart kenarına bakar.
    csi_u: float = 50.0
    dsi_u: float = 72.0
    fpc_connector_width: float = 13.0
    fpc_connector_depth: float = 5.0
    fpc_connector_height: float = 2.8
    # FPC kablo düzleminin kartın üst yüzünden yüksekliği.
    fpc_cable_height: float = 1.2
    blocks: tuple[PiBlock, ...] = (
        PiBlock("usb_c", 11.2, 3.5, 9.0, 8.0, 3.3),
        PiBlock("micro_hdmi_0", 25.8, 3.0, 7.5, 7.0, 3.4),
        PiBlock("micro_hdmi_1", 39.2, 3.0, 7.5, 7.0, 3.4),
        PiBlock("usb_a_0", 76.3, 13.0, 17.2, 13.1, 15.6),
        PiBlock("usb_a_1", 76.3, 31.0, 17.2, 13.1, 15.6),
        PiBlock("ethernet", 76.3, 47.0, 21.2, 16.0, 13.5),
    )
    # Active Cooler: taban dikdörtgeni (köşesi, boyutu) ve kartın üstünden yüksekliği; hava girişi
    # üst yüzdedir, önü `cooler_inlet_clearance` kadar açık kalmalıdır.
    cooler_u0: float = 17.0
    cooler_v0: float = 8.0
    cooler_length: float = 40.0
    cooler_width: float = 40.0
    cooler_height: float = 14.0
    cooler_inlet_clearance: float = 15.0
    # İsteğe bağlı resmi STEP (depo kökünden göreli, gitignore'lu; yoksa vekil model kullanılır).
    # Beklenen koordinat: orijin kartın alt yüzündeki köşe, u uzun kenar, v kısa kenar.
    vendor_step: str = "vendor/raspberry-pi-5.step"


@dataclass(frozen=True)
class Breakout:
    """GPIO klemens kartı: 3×7 cm çift yüzlü delikli plaket (pertinaks, 2.54 mm adım) üstüne
    lehimlenen 2×20 erkek pin başlık + 5.08 mm adımlı vidalı klemensler (karar 2026-12-15).

    Plaket 63.5×30 mm'ye kesilir (3×7 cm plaketten 25 sütun; sol uç iskeletin arka çubuğuna, sağ
    uç sigorta yuvasına dayandığı için daha geniş kart sığmaz); köşelerine `hole_inset` merkezli
    Ø3.2 delik delinir (plaketin kendi köşe delikleri M3'e uymayabilir). Tabladaki yer 30 mm'den
    yüksek kartı almaz.

    Kart koordinatı: `u` genişlik, `v` yükseklik (Pi'ye bakan kenar v = 0, uzaklaştıkça artar);
    IDC şerit kablonun erkek başlığı Pi'ye bakan kenara yakındır, vidalı klemensler karşı uçtadır.
    """

    length: float = 63.5
    height: float = 30.0
    thickness: float = 1.6
    # Montaj delikleri (M3, plakete delinir): köşelerden uzaklık.
    hole_inset: float = 3.5
    # IDC başlığı (2×20): orta çizgisinin Pi'ye bakan kenardan uzaklığı (montaj deliklerinin
    # üstünden geçmesin diye deliklerden uzakta), uzunluk, genişlik, taban yüksekliği.
    header_from_edge: float = 11.0
    # Başlığın orta çizgisinin kartın sol kenarından uzaklığı (sol köşe vidalarının ucu iskeletin
    # arka çubuğuna, sağ ucu sigorta yuvasına değmesin diye).
    header_u_center: float = 32.0
    header_length: float = 50.8
    header_width: float = 5.08
    header_base_height: float = 2.5
    # Vidalı klemens sırası (5.08 mm adım, ~10 kutup; köşe vidalarının başına değmez): kartın
    # uzak ucunda, boyut, yükseklik ve uzak kenardan uzaklığı.
    terminal_length: float = 50.0
    terminal_depth: float = 7.0
    terminal_height: float = 10.0
    terminal_from_far_edge: float = 2.0


@dataclass(frozen=True)
class FuseHolder:
    """Sigorta yuvası (3–4 A, ⚠ vekil): gövde uzunluğu, genişliği, yüksekliği."""

    length: float = 30.0
    width: float = 12.0
    height: float = 12.0


@dataclass(frozen=True)
class Capacitor:
    """Servo kapasitörü (470–1000 µF, ≥ 10 V, radyal; ⚠ vekil): çap ve boy."""

    diameter: float = 10.0
    length: float = 20.0


@dataclass(frozen=True)
class Electronics:
    """Elektronik tablası (#26): iskeletin arka kenarına M3 ile bağlanan dikey PETG levha; Pi 5,
    klemens kartı, sigorta yuvası ve kapasitör öne bakan yüzünde durur (levha baskıda arka
    yüzüyle tablaya yatar, parçalar yukarı büyür).

    Konumlar levha düzleminde (x, z), montaj koordinatında. 5 V DC jak arka panelde olur
    (#28/#29); burada yalnız jak kablosunun sigorta yuvasına geldiği nokta arayüzdür.
    """

    plate_thickness: float = 5.0
    # Levhanın altı iskeletin arka alt kenarından bu kadar yukarıda (kenar çubuğuna değmez).
    plate_floor_gap: float = 1.0
    # M2.5 aralayıcı (dişi–dişi, altıgen): boy, anahtar ağzı, levhadaki oturma derinliği. Vida
    # arkadan baş yuvasına (havşa) gömülür; havşa çapı baş çapı + pay, derinliği baş + pay.
    spacer_length: float = 8.0
    spacer_across_flats: float = 5.0
    spacer_seat_depth: float = 1.5
    counterbore_clearance: float = 0.5
    counterbore_extra_depth: float = 0.4
    # Kamera kablosunun Pi konnektörüne düz girdiği boy (yay bittikten sonra, kart kenarına kadar;
    # en az `Camera.pi_end_length` + 2 mm).
    csi_lead: float = 12.0
    # Kablo geçidi: kablo levhayı bu yarıktan geçer (kablo kalınlığının iki yanında pay).
    cable_passage_clearance: float = 1.5
    # Klemens kartı taşıyıcıları (M3 heat-set / somun yuvası cepli): çap.
    boss_diameter: float = 8.0
    # 40 pin IDC dişi–dişi şerit kablo: soket boyutu (uzunluk, kart kenarına dik derinlik,
    # yükseklik), şerit genişliği ve kalınlığı, satın alınan boy (⚠ 15–20 cm).
    idc_socket_length: float = 53.3
    idc_socket_depth: float = 8.0
    idc_socket_height: float = 8.5
    idc_ribbon_width: float = 51.0
    idc_ribbon_thickness: float = 1.4
    idc_cable_length: float = 150.0
    # Ekran DSI kablosunun Pi konnektöründen çıkışında ayrılan serbest boy (öbür ucu #27'de;
    # kablo bu boydan sonra yayla dönüp aynı geçitten levhayı geçer).
    dsi_stub_length: float = 8.0
    # Oluk duvarlarının levhaya girdiği yerde açılan pencerenin payı.
    chute_clearance: float = 1.5
    # Alt giriş havalandırma yarıkları: Pi'nin 40 pin kenarının altındaki boşlukta (IDC şeridinin
    # arkasında); Pi kenarından boşluk, yarık genişliği, yüksekliği; başlık ortasında `vent_pitch`
    # aralıklı `vent_count` yarık; en az toplam alan (mm²).
    vent_edge_margin: float = 3.5
    vent_width: float = 3.0
    vent_height: float = 15.0
    vent_pitch: float = 6.0
    vent_count: int = 9
    vent_area_min: float = 400.0
    # Sigorta yuvası ve kapasitör yerleri (levha düzleminde orta noktalar; ikisi X boyunca yatar,
    # Pi'nin sağ altındaki boşta), eyer bloğu, tabanı, duvarı ve bağ (kablo bağı) yarığı.
    fuse_center: tuple[float, float] = (32.0, -166.0)
    capacitor_center: tuple[float, float] = (32.0, -138.0)
    saddle_block: float = 4.0
    saddle_floor: float = 2.0
    saddle_wall: float = 3.0
    saddle_clearance: float = 0.4
    tie_slot_width: float = 4.0
    tie_slot_height: float = 1.6
    tie_slot_offset: float = 3.0


@dataclass(frozen=True)
class Display:
    """Waveshare 5inch HDMI LCD (SKU 10563, Rev3.1), yatay: 800×480, rezistif dokunmatik
    (XPT2046, SPI). Görüntü HDMI'dan (Pi 5 micro HDMI → HDMI kablo); dokunmatik ve 5 V besleme
    kartın arkasındaki 26 pin dişi başlıktan (kablo klemens kartına gider).

    Ölçüler Waveshare'in 3D modelinden (`5inch-hdmi-lcd-sku10563_asm.stp`, wiki "5inch HDMI LCD
    3D drawing") ölçüldü; ürün sayfası çizimiyle (kart 121.11×89.37, delik aralığı
    115.11×83.92, Ø3) ve panel çiziminden (cam 120.70×75.80, aktif alan 108.00×64.80, görüş alanı
    110.70×67.40) uyuşur. Kart ve cam aynı merkezlidir; aktif alan 2.14 mm yukarı kaçıktır.

    Ekran yerel koordinatı: orijin camın ön yüzünün merkezi; X genişlik (önden bakana sağ +X),
    Z yükseklik, Y arkaya. Ön katman (dokunmatik film + cam + arka ışık) y=0..`front_stack`, kart
    `front_stack`..`thickness`; HDMI soketi, 26 pin başlık ve yan konnektörler kartın arka
    yüzündedir (y > `thickness`).
    """

    board_width: float = 121.11
    board_height: float = 89.37
    board_thickness: float = 1.6
    glass_width: float = 120.70
    glass_height: float = 75.80
    # Ön yüzden kartın ön yüzüne derinlik (STEP: dokunmatik 1.1 + cam ve arka ışık 5.1).
    front_stack: float = 6.2
    active_width: float = 108.0
    active_height: float = 64.8
    active_offset_x: float = 0.0
    active_offset_z: float = 2.14
    # Görüş alanı (V.A): rezistif film bunun içinde basınca dokunma sayar; çerçeve buraya basmaz.
    view_width: float = 110.70
    view_height: float = 67.40
    # 4 köşe deliği (kartın cam dışında kalan üst ve alt şeritlerinde), M2.5 vida geçer.
    screw: float = 2.5
    screw_count: int = 4
    hole_diameter: float = 3.0
    hole_spacing_x: float = 115.11
    hole_spacing_z: float = 83.92
    # HDMI soketi (tam boy, A tipi): kartın arka yüzünde, üst kenara yakın; ağzı +Z'ye (üst kenara)
    # bakar, kenardan 5 mm içeride. (x0, x1, z0, z1) ve arka yüzden yüksekliği.
    hdmi_x0: float = -15.0
    hdmi_x1: float = 0.1
    hdmi_z0: float = 27.44
    hdmi_z1: float = 39.54
    hdmi_height: float = 6.0
    # 26 pin dişi başlık (Pi başlığının 1–26. pinleri): arka yüzden en yüksek öğe.
    header_x0: float = -15.6
    header_x1: float = 17.4
    header_z0: float = -16.26
    header_z1: float = -11.26
    header_height: float = 13.5
    # Sağ kenarda micro USB ("Power Only", kullanılmaz) ve arka ışık anahtarı: kart kenarından
    # 0.65 mm taşar. Anahtar montajdan önce ON'a alınır; çerçeve duvarında erişim çentiği var.
    side_x0: float = 55.6
    side_x1: float = 61.2
    side_z0: float = -15.86
    side_z1: float = -7.96
    side_height: float = 3.4
    # İsteğe bağlı Waveshare STEP'i: depo köküne göre (gitignore'lu `vendor/`) ya da mutlak yol.
    # STEP'in kendi ekseninde ön yüz +Z'ye, üst kenar +Y'ye bakar; `step_front_center` camın ön
    # yüzünün merkezidir (STEP koordinatı). Yüklenince ölçüsü kart ölçüsünden
    # `step_size_tolerance`'tan fazla saparsa hata verilir.
    step_path: str = "vendor/waveshare-5inch-hdmi-lcd.step"
    step_front_center: tuple[float, float, float] = (0.0, -2.14, 4.2)
    step_size_tolerance: float = 1.0

    @property
    def thickness(self) -> float:
        """Ön yüzden kartın arka yüzüne."""
        return self.front_stack + self.board_thickness

    @property
    def hdmi_center_x(self) -> float:
        return (self.hdmi_x0 + self.hdmi_x1) / 2


@dataclass(frozen=True)
class DisplayFrame:
    """Ekran çerçevesi (tek parça): ön tarafta pencereli ön yüz plakası, çevresinde yan duvarlar,
    köşelerde kartı taşıyan dört blok, yan kenarlarda ön panele bağlanan M3 kulaklar.

    Ekran arkadan yuvaya konur; kart köşe bloklarına oturur, 4 M2.5 vida kartın deliklerinden
    geçip blokların üstündeki somun yuvalarına sıkılır. Yerleşim (modül koordinatı): çerçevenin
    ön yüzü `front_y`'de (ön panelin arka yüzü, iskeletin ön yüzüyle aynı düzlem); alt kenarı
    giriş kapağı plakasının üstünde `gap_above_entry` boşlukla durur. Ön panel (`FrontPanel`)
    arka yüzünü ve üst kenarını buradan alır.
    """

    wall: float = 3.0
    # Ön yüz plakasının kalınlığı.
    bezel_thickness: float = 4.0
    # Duvarın kartın arka yüzünden bu kadar yukarı uzaması (sertlik).
    rim_above_rear: float = 3.0
    # Pencere, aktif alandan her kenarda bu kadar geniş; görüş alanını (V.A) da açık bırakmalı.
    window_margin: float = 1.5
    # Ekranın ön yüzü ile plaka arasındaki boşluk: köşe blokları kartı bu kadar geride tutar,
    # plaka rezistif filme bastırmaz (basınç sahte dokunma üretir).
    touch_relief: float = 0.2
    # Köşe bloğunun delik ekseninden içeriye (ekran merkezine doğru, X) genişliği.
    block_inner_half_width: float = 4.5
    # Vida ucunun somunun altına taşan kısmı için delik payı; yuva ile cam yuvası arası en az et.
    screw_relief_extra: float = 0.5
    relief_skin: float = 1.0
    # Ön panele bağlanma kulakları (her yanda): genişlik (duvar dışına), yükseklik, ekran
    # merkezinden dikey yerleri, heat-set cebinin dibinde kalan et.
    mount_ear_width: float = 12.0
    mount_ear_height: float = 12.0
    mount_z: tuple[float, ...] = (-28.0, 28.0)
    mount_skin: float = 1.5
    # Duvar çentikleri (HDMI fişi, yan konnektörler): öğenin iki yanında pay, kartın arka
    # yüzünün altına inen taban.
    relief_margin: float = 1.5
    relief_below_rear: float = 1.0
    # ⚠ micro HDMI → HDMI kablonun HDMI ucu 90° açılı, kablo arkaya (+Y) çıkar: düz fiş üst
    # kenardan ~40 mm taşar ve kablo dönüşüyle birlikte ekranın üstüne sığmaz. Fiş başı zarfı
    # (genişlik X, soket ağzından yükseklik Z, kartın arka yüzünden derinlik Y), kablo çapı ve
    # başın arkasından düz giden serbest uç (Pi tarafı #26 buna bağlanır).
    hdmi_plug_width: float = 21.0
    hdmi_plug_rise: float = 15.0
    hdmi_plug_depth: float = 25.0
    hdmi_cable_diameter: float = 6.0
    hdmi_exit_length: float = 20.0
    # 26 pin başlığa takılan dişi-erkek jumper demeti (8 tel): konnektör gövdeleri başlıktan
    # düz arkaya; gövde boyu, demetin her yanda başlıktan taşması, serbest uç (klemens kartına).
    touch_housing_length: float = 14.0
    touch_bundle_margin: float = 1.0
    touch_exit_length: float = 20.0
    # Yerleşim.
    front_y: float = 0.0
    gap_above_entry: float = 5.0


@dataclass(frozen=True)
class FrontPanel:
    """Ön panel: iskelete bağlanan alt parça + ekranı ve giriş ağzını taşıyan üst parça.

    Arka yüzü `DisplayFrame.front_y` düzleminde. Kalınlık, havşaya gömülen vida başının altında
    standart vida boylarının somundan taşmadan geçtiği 4 mm et bırakacak kadardır.
    """

    # Ekran çerçevesinin kulaklarını (±75.8) örter.
    width: float = 164.0
    thickness: float = 7.0
    # Masadan yükseklik ve ekran çerçevesinin üst kenarından taşma.
    bottom_gap: float = 2.0
    top_margin: float = 0.5
    # Ekran açıklığı: çerçeve penceresinden pay ve parmağın kenara ulaşması için 45° pah.
    display_margin: float = 1.0
    display_bevel: float = 6.0
    # Giriş ve iade ağzı açıklıklarının payı ve pahı; giriş açıklığının ağız tabanından yüksekliği.
    mouth_margin: float = 0.5
    mouth_bevel: float = 3.0
    entry_floor_step: float = 0.3
    # Ek levhası (sağdaki; soldaki aynası): giriş ağzı gövdesinin (±49) yanında. Vidaların levha
    # merkezinden uzaklıkları.
    splice_x0: float = 51.0
    splice_x1: float = 78.0
    splice_height: float = 44.0
    splice_thickness: float = 8.0
    splice_screw_x: float = 6.5
    splice_screw_z: float = 13.0
    # Kanca: parmak giriş ağzı plakasının arkasına `clip_reach` girer; menteşe milinin altında,
    # rayın üstünde durur.
    clip_center_z: float = 24.0
    clip_height: float = 22.0
    clip_thickness: float = 8.0
    clip_body_width: float = 14.0
    clip_reach: float = 4.0
    # Kabartma yazılar (metinler `Texts`): en büyük font boyları, kabartma, kenarlardan pay.
    brand_size: float = 28.0
    accepted_size: float = 10.0
    warning_size: float = 8.0
    # Künye satırlarının (`Texts.credits`) font boyları ve her satırın üstündeki boşluk.
    credit_sizes: tuple[float, ...] = (14.0, 9.0, 10.0, 10.0)
    credit_gaps: tuple[float, ...] = (12.0, 6.0, 10.0, 5.0)
    text_height: float = 0.6
    text_margin: float = 4.0
    text_font: str = "Arial"


@dataclass(frozen=True)
class Power:
    dc_jack_outer: float = 5.5
    dc_jack_inner: float = 2.1


@dataclass(frozen=True)
class Texts:
    """Panellerdeki kabartma/gömme yazılar."""

    brand: str = "Pilmatik"
    accepted: str = "AA · AAA · C · D · 9V"
    warning: str = "Li-ion / şişmiş pil atmayın"
    # Ön panelin alt parçasında markanın altındaki künye satırları (okul, alan, isimler).
    credits: tuple[str, ...] = (
        "ISPARTA BIST MTAL",
        "BİLİŞİM TEKNOLOJİLERİ ALANI",
        "Murat Uluğ",
        "Zeyd Öztaş",
    )


@dataclass(frozen=True)
class Params:
    print_bounds: PrintBounds = field(default_factory=PrintBounds)
    tolerances: Tolerances = field(default_factory=Tolerances)
    joining: JoiningMethod = JoiningMethod.NUT_TRAP
    fasteners: Fasteners = field(default_factory=Fasteners)
    coupon: CouponTrials = field(default_factory=CouponTrials)
    batteries: Batteries = field(default_factory=Batteries)
    bucket: Bucket = field(default_factory=Bucket)
    entry_slot: EntrySlot = field(default_factory=EntrySlot)
    rail: Rail = field(default_factory=Rail)
    entry_module: EntryModule = field(default_factory=EntryModule)
    tray: Tray = field(default_factory=Tray)
    skeleton: Skeleton = field(default_factory=Skeleton)
    channel: Channel = field(default_factory=Channel)
    chute: Chute = field(default_factory=Chute)
    return_channel: ReturnChannel = field(default_factory=ReturnChannel)
    light_block: LightBlock = field(default_factory=LightBlock)
    servos: Servos = field(default_factory=Servos)
    ir: IRModule = field(default_factory=IRModule)
    ir_holder: IRHolder = field(default_factory=IRHolder)
    camera: Camera = field(default_factory=Camera)
    dome: Dome = field(default_factory=Dome)
    pi5: Pi5 = field(default_factory=Pi5)
    breakout: Breakout = field(default_factory=Breakout)
    fuse_holder: FuseHolder = field(default_factory=FuseHolder)
    capacitor: Capacitor = field(default_factory=Capacitor)
    electronics: Electronics = field(default_factory=Electronics)
    display: Display = field(default_factory=Display)
    display_frame: DisplayFrame = field(default_factory=DisplayFrame)
    front_panel: FrontPanel = field(default_factory=FrontPanel)
    power: Power = field(default_factory=Power)
    return_mouth_light_block: ReturnMouthLightBlock = ReturnMouthLightBlock.BRUSH_SEAL
    texts: Texts = field(default_factory=Texts)
    total_height_max: float = 450.0
    # PLA yoğunluğu (g/cm³), ağırlık merkezi yaklaşımı için (dolu katı varsayımı).
    pla_density: float = 1.24


DEFAULT = Params()
