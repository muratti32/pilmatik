"""Tek parametre kaynağı: Pilmatik'in bütün baskı ölçüleri burada, adlandırılmış durur.

Ölçülerin kaynağı `docs/proje-notlari.md` ("3D tasarım" bölümü) ve spec #18. Birimler mm ve
derece. Bu modül build123d'ye bağlı değildir; parçalar, montaj ve testler ölçüleri buradan okur.

Doğrulanmamış (⚠) ölçüler parametre olarak durur ve doğrulanınca burada güncellenir:
- Zaxe X1 baskı hacmi (üçüncü taraf kaynak),
- Camera Module 3 delik aralığı (PDF'ten okundu, kumpasla ölçülecek),
- kova ölçüsü (kutu alınana dek varsayım),
- 5" Touch Display 2 STEP'i (bulunamazsa datasheet ölçülerinden kutu modeli).

Tolerans kuponu basılıp denenince seçilen paylar `Tolerances` alanlarına ve birleştirme yöntemi
`Params.joining` alanına girilir; sonraki bütün parçalar Zaxe X1'e göre kalibre olur.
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


class DisplaySide(Enum):
    """Ekranın yan kenarı: ön yüzden bakana göre sol (-X) ya da sağ (+X)."""

    LEFT = "sol"
    RIGHT = "sağ"

    @property
    def sign(self) -> float:
        return -1.0 if self is DisplaySide.LEFT else 1.0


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

    # Zaxe X1 baskı hacmi (⚠ üçüncü taraf kaynak: 200×200×220).
    printer_volume: Box3 = Box3(200.0, 200.0, 220.0)
    # Her eksende pay; parça sınırı = yazıcı hacmi − pay = 190×190×210.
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
class IRBreakBeam:
    """5 mm LED'li IR break-beam çifti (verici/alıcı aynı gövde; ⚠ yaklaşık ölçü)."""

    led_diameter: float = 5.0
    # Uç (lens) ile flanşın tabanı arası.
    barrel_length: float = 5.8
    flange_diameter: float = 5.8
    flange_thickness: float = 1.0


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
    # Kablo erişimi: IR LED'lerinin arkasında çerçeve açıklığı; servo penceresi payı; servonun
    # pencereden dışarı çekilebildiği yol.
    ir_opening_diameter: float = 10.0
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
    # Kablonun kubbeden çıktıktan sonra Pi tarafına (#26) kalan en az serbest boyu (⚠ Pi
    # yerleşimi #26'da kesinleşir).
    min_free_length: float = 120.0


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
class Pi5:
    hole_diameter: float = 2.7
    hole_spacing_x: float = 58.0
    hole_spacing_y: float = 49.0
    # 40 pin kenarında IDC şerit kablo için boşluk.
    gpio_edge_clearance: float = 20.0


@dataclass(frozen=True)
class Display:
    """Touch Display 2, 5", yatay (1280×720; dönüş yazılımda).

    Resmi STEP bulunamadı / doğrulanmadı (⚠): `step_path`'te dosya yoksa datasheet ölçülerinden
    kutu vekil model kullanılır (dış 91.46×143.4, aktif alan 62.1×110.4). Aşağıdaki ⚠ ölçüler
    datasheet'te yok; gerçek ekran gelince kumpasla ölçülüp güncellenir.

    Ekran yerel koordinatı: orijin ekranın ön yüzünün merkezi; X genişlik, Z yükseklik, Y
    ekranın içine (arkaya) doğru; ön yüz y=0, arka yüz y=`thickness`.
    """

    outer_width: float = 143.4
    outer_height: float = 91.46
    active_width: float = 110.4
    active_height: float = 62.1
    screw: float = 2.5
    screw_count: int = 8
    # ⚠ Toplam kalınlık (ön yüzden arka yüze, konnektörler hariç).
    thickness: float = 8.0
    # ⚠ Aktif alanın ekran merkezinden kayması (X, Z).
    active_offset_x: float = 0.0
    active_offset_z: float = 0.0
    # ⚠ 8 M2.5 vida deliği (kartın içinden geçen Ø2.7): dış kenardan içeri payı. Delikler dört
    # köşede, uzun kenar ortalarında ve kısa kenar ortalarındadır.
    hole_diameter: float = 2.7
    hole_inset: float = 4.0
    # İsteğe bağlı resmi STEP: depo köküne göre (gitignore'lu `vendor/`) ya da mutlak yol.
    # Ön yüz -Y'ye bakar, genişlik X, yükseklik Z olmalı; ölçüsü bu `outer_*`'dan
    # `step_size_tolerance` kadardan fazla sapıyorsa hata verilir.
    step_path: str = "vendor/touch-display-2-5inch.step"
    step_size_tolerance: float = 1.0
    # ⚠ Konnektörler arka yüzde, bu yan kenardadır; kenardan içeri payı, merkezden dikey
    # kaçıklığı (Z) ve gövdesi (genişlik Z, kenara dik derinlik, arka yüzden yükseklik).
    connector_side: DisplaySide = DisplaySide.RIGHT
    dsi_z: float = 20.0
    dsi_edge_inset: float = 1.0
    dsi_connector_width: float = 17.5
    dsi_connector_depth: float = 5.0
    dsi_connector_height: float = 2.5
    # DSI şerit kablonun (15 pin) genişliği.
    dsi_ribbon_width: float = 16.0
    # ⚠ 5 V / GND besleme konnektörü (klemens kartına gider).
    power_z: float = -20.0
    power_edge_inset: float = 1.0
    power_connector_width: float = 8.0
    power_connector_depth: float = 6.0
    power_connector_height: float = 5.0


@dataclass(frozen=True)
class DisplayFrame:
    """Ekran çerçevesi (tek parça): ön tarafta pencereli ön yüz plakası (ekranın ön yüzünü tutar),
    çevresinde yan duvarlar, yan kenarlarda ön panele bağlanan M3 kulaklar.

    Ekran arkadan yuvaya konur; 8 M2.5 vida ekranın deliklerinden geçip ön yüz plakasındaki somun
    yuvalarına sıkılır. Yerleşim (modül koordinatı): çerçevenin ön yüzü `front_y`'de (ön panelin
    arka yüzü, iskeletin ön yüzüyle aynı düzlem); alt kenarı giriş kapağı plakasının üstünde
    `gap_above_entry` boşlukla durur. Gerçek ön panel (#28) gelince bu iki değer panelin yerine
    göre güncellenir.
    """

    wall: float = 3.0
    # Ön yüz plakasının kalınlığı: somun yuvası + vida ucu rahatlığı + et sığmalıdır.
    bezel_thickness: float = 6.0
    # Duvarın ekranın arka yüzünden bu kadar yukarı uzaması (sertlik).
    rim_above_rear: float = 3.0
    # Pencere, aktif alandan her kenarda bu kadar geniş.
    window_margin: float = 1.5
    # Vida ucunun somunun altına taşan kısmı için delik payı; delik tabanında kalan en az et.
    screw_relief_extra: float = 0.5
    relief_skin: float = 1.0
    # Ön panele bağlanma kulakları (her yanda): genişlik (duvar dışına), yükseklik, ekran
    # merkezinden dikey yerleri, heat-set cebinin dibinde kalan et.
    mount_ear_width: float = 12.0
    mount_ear_height: float = 12.0
    mount_z: tuple[float, ...] = (-28.0, 28.0)
    mount_skin: float = 1.5
    # Konnektör yan duvarındaki kablo geçidi: kablonun iki yanında pay, ekranın arka yüzünün
    # altına inen taban, kablonun duvarın dışında yayına başlamadan önce düz gittiği mesafe.
    relief_margin: float = 1.5
    relief_below_rear: float = 1.0
    cable_exit_gap: float = 2.0
    # DSI kablosu: en küçük bükülme yarıçapı (keskin katlanma yok), kullanılan yarıçap, şerit +
    # kablo yolu kalınlığı, çıkış yayından sonra serbest uç (Pi tarafı #26 buna bağlanır).
    dsi_min_bend_radius: float = 5.0
    dsi_bend_radius: float = 8.0
    dsi_corridor_thickness: float = 1.6
    dsi_exit_length: float = 20.0
    # 5 V / GND besleme kablosu (2 telli), klemens kartına (#26) gider.
    power_min_bend_radius: float = 6.0
    power_bend_radius: float = 10.0
    power_corridor_thickness: float = 3.0
    power_exit_length: float = 20.0
    # Yerleşim.
    front_y: float = 0.0
    gap_above_entry: float = 5.0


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


@dataclass(frozen=True)
class Params:
    print_bounds: PrintBounds = field(default_factory=PrintBounds)
    tolerances: Tolerances = field(default_factory=Tolerances)
    joining: JoiningMethod = JoiningMethod.HEAT_SET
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
    ir: IRBreakBeam = field(default_factory=IRBreakBeam)
    camera: Camera = field(default_factory=Camera)
    dome: Dome = field(default_factory=Dome)
    pi5: Pi5 = field(default_factory=Pi5)
    display: Display = field(default_factory=Display)
    display_frame: DisplayFrame = field(default_factory=DisplayFrame)
    power: Power = field(default_factory=Power)
    return_mouth_light_block: ReturnMouthLightBlock = ReturnMouthLightBlock.BRUSH_SEAL
    texts: Texts = field(default_factory=Texts)
    total_height_max: float = 450.0
    # PLA yoğunluğu (g/cm³), ağırlık merkezi yaklaşımı için (dolu katı varsayımı).
    pla_density: float = 1.24


DEFAULT = Params()
