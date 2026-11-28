# Pilmatik — Raspberry Pi 5 ile atık pil toplama kutusu: teknik araştırma

> Tarih: 2026-11-25. Kapsam: kamera, cihaz üstü yapay zekâ (AI), sensörler, kullanıcı tanıma, yerel veri, arayüz, kasa (Zaxe) ve yapım planı.
> Kural: Her iddianın yanında birincil kaynak numarası var (örn. `[S12]`). Birincil kaynakla doğrulanamayan iddialar **⚠ DOĞRULANMADI** olarak işaretli. Kaynak listesi en sonda.

## 0. Özet (TL;DR)

- **Kamera:** Pi 5'te kamera yuvası **22 pinli** konnektör; eski 15 pinli kameralar için Pi 5'e uygun "Standard–Mini" kablo gerekir [S1][S5]. Python'da **Picamera2** (libcamera tabanlı) kullanılır; eski `picamera` desteklenmiyor [S2][S3].
- **En basit yapay zekâ yolu:** Kasanın içinde sabit ışık + sabit arka planla çekilen kendi fotoğraflarınızla **görüntü sınıflandırma** (object detection değil) modeli eğitin (`pil` / `pil_degil` / `bos`), Ultralytics `yolo26n-cls` (ya da `yolo11n-cls`) ile eğitip **NCNN** formatına aktarın, Pi 5 CPU'sunda çalıştırın. Ek donanım (AI HAT+) gerekmez [S12][S14].
- **Hile önleme:** Kamera tek başına yetmez. **IR kızılötesi ışın kesici (break-beam)** ile "bir nesne gerçekten düştü" doğrulanır; **servo kapaklı ara hazne** nesneyi yalnızca AI onayından sonra kutuya bırakır, reddedileni geri verir. İsteğe bağlı: indüktif metal sensörü ve/veya HX711 tartı.
- **Pi 5 GPIO:** `RPi.GPIO` Pi 5'te çalışmaz; **gpiozero + lgpio** kullanın [S25].
- **Veri:** SQLite, `school_no TEXT NOT NULL UNIQUE` ile mükerrer kayıt veritabanı seviyesinde engellenir; puanlar olay (event) tablosundan türetilir [S34].
- **KVKK:** Ad-soyad + okul numarası kişisel veridir; amaçla sınırlı işleme, aydınlatma, güvenlik tedbirleri ve gerektiğinde silme zorunludur [S39].
- **Arayüz:** Tek Python süreci (Flask/FastAPI) kamera+GPIO+DB'yi yönetir, `127.0.0.1`'de arayüz sunar; Chromium **kiosk** modunda açılır; servis `systemd` ile otomatik başlar [S40][S41][S42].

---

## 1. Pi 5'te kamera

### 1.1 Yazılım yığını (libcamera / rpicam-apps / Picamera2)

- Raspberry Pi OS Bookworm'dan itibaren komut satırı kamera uygulamalarının adı `rpicam-*` (örn. `rpicam-hello`, `rpicam-still`); bunlar `libcamera` üzerine kuruludur [S2].
- Hızlı test: `rpicam-hello` 5 saniyelik önizleme açar; `--timeout 0` ile süresiz [S2].
- Eski `Picamera` (v1) Python kütüphanesi "yıllardır deprecated ve desteklenmiyor"; eski (legacy) kamera yığını yeni kamera modüllerini hiç desteklemeyecek [S2].
- **Picamera2**, Picamera'nın libcamera tabanlı halefi; kurulum `sudo apt install python3-picamera2` (Lite imajda `--no-install-recommends`). pip yerine apt önerilir çünkü libcamera ile uyumlu sürümü getirir [S3]. Raspberry Pi Imager ile yazılan masaüstü imajlarda önceden kurulu gelir, Lite imajda gelmez [S4].
- **İşletim sistemi sürümü notu:** Raspberry Pi'nin resmi dokümanı en güncel Raspberry Pi OS'un artık **Debian Trixie** tabanlı olduğunu söylüyor; bir önceki sürüm Bookworm [S24]. Hailo/AI HAT+ dokümanı da artık 64-bit **Trixie** istiyor [S9]. Ultralytics rehberi ise Bookworm ile test edilmiş [S12]. Öneri: Imager'ın sunduğu güncel **64-bit** Raspberry Pi OS (Desktop) ile başlayın; Bookworm'a özel talimatlar büyük ölçüde geçerli ama ilk kurulumda doğrulayın. ⚠ Trixie'de tüm adımların birebir aynı çalıştığı tarafımızca test edilmedi.

### 1.2 Konnektör ve kablo (Pi 5'e özel)

- Pi 5 ve Zero serisi **22 pinli** kamera/ekran konnektörü kullanır; Pi 5 öncesi amiral modellerde **15 pinli** konnektör vardı [S1]. Pi 5'te iki adet 4-lane MIPI alıcı-verici var; kamera ya da ekran için kullanılabilir [S44].
- Resmi "Camera Cable": "Raspberry Pi 5 ve tüm Zero modellerindeki 22-way FPC konnektöre CSI kamera bağlamak için", 200/300/500 mm boyları, "Standard–Mini" seçeneği [S5].
- Ultralytics rehberi de açıkça belirtir: Pi 5 "22-pin vs 15-pin" daha küçük CSI konnektör kullanır, **15→22 pin adaptör kablo** gerekir [S12].
- ⚠ DOĞRULANMADI: Kameranın kutusundan hangi kablonun çıktığı satıcıya/partiye göre değişebilir; satın alırken "Pi 5 kamera kablosu (22-pin mini → 15-pin standard)" ayrıca alın.

### 1.3 Kamera modelleri — kısa karşılaştırma [S1][S6][S7]

| Model | Sensör | Çözünürlük | Odak | Odak mesafesi | Not |
|---|---|---|---|---|---|
| Camera Module 2 (v2) | IMX219 (Kasım 2026 sonrası üretimde IMX355) | 8 MP | Elle ayarlı (sabit) | ~10 cm – ∞ | NoIR sürümü var |
| **Camera Module 3** | IMX708 | 12 MP (4608×2592) | **Motorlu otofokus** (PDAF + CDAF) | ~10 cm – ∞ (Wide: ~5 cm – ∞) | Standart 66°×41°, Wide 102°×67°; HDR modu; $25'ten başlayan fiyat |
| HQ Camera | IMX477 | 12.3 MP | Lense bağlı (C/CS lens) | Lense bağlı | Lens ayrıca alınır |
| AI Camera | IMX500 | 12.3 MP | Elle ayarlı | — | Sensör içinde NN hızlandırıcı, $70 |

**Öneri:** Kutunun içi gibi kısa mesafede (10–15 cm) en rahat seçenek **Camera Module 3** (otofokus, ya da `LensPosition` ile elle sabitlenmiş odak). Kamera nesneye 10 cm'den yakın olacaksa **Camera Module 3 Wide** (yaklaşık 5 cm'ye kadar odaklar) [S1]. v2 de iş görür ama odağı elle ayarlamak gerekir. HQ bu proje için gereksiz pahalı/karmaşık.

### 1.4 Python'da kare yakalama (Picamera2)

Picamera2 kılavuzundaki API'lere dayalı minimal örnek [S4]:

```python
from picamera2 import Picamera2
from libcamera import controls

picam2 = Picamera2()
config = picam2.create_still_configuration(main={"size": (640, 480), "format": "RGB888"})
picam2.configure(config)
picam2.start()

# Sabit kasa içi: odağı ve pozlamayı sabitle → her kare tutarlı olsun (sınıflandırmayı kolaylaştırır)
picam2.set_controls(
    {"AfMode": controls.AfModeEnum.Manual, "LensPosition": 8.0}
)  # dioptri = 1/metre → ~12.5 cm (Camera Module 3)
picam2.set_controls({"ExposureTime": 10000, "AnalogueGain": 1.0})

frame = picam2.capture_array("main")  # numpy dizisi → modele verilir
```

- `LensPosition` birimi dioptridir (1/metre), 0 = sonsuz [S4]. `ExposureTime`/`AnalogueGain` elle ayarlanabilir [S4].
- ⚠ DOĞRULANMADI: `RGB888` formatının gerçekte BGR bayt sırasıyla geldiği (OpenCV uyumlu) bilgisi kılavuzda yer alıyor olabilir; modele vermeden önce renk kanallarını bir test görüntüsüyle kontrol edin.
- Tasarım notu: Kamerayı **tek bir süreç** açsın (uygulama sunucusu), diğer parçalar ona istek göndersin. ⚠ DOĞRULANMADI: libcamera'nın aynı kamerayı aynı anda iki sürece açtırmadığı yaygın bilgidir ama bu çalışmada birincil kaynakta bulunamadı.

---

## 2. Cihaz üstü pil tespiti

### 2.1 Sınıflandırma mı, nesne tespiti mi?

| | Görüntü sınıflandırma | Nesne tespiti (detection) |
|---|---|---|
| Soru | "Bu karede pil var mı?" | "Pil nerede, kaç tane?" |
| Etiketleme | Klasöre koymak yeterli [S15] | Her görüntüde kutu (bbox) çizmek gerekir |
| Hız (Pi 5 CPU) | Çok hızlı (aşağıya bkz.) | YOLO26n NCNN ≈ 67 ms/kare [S12] |
| Bu proje | **Yeterli**: hazne içinde tek nesne, sabit arka plan | Gereksiz karmaşık; birden fazla nesne atılırsa saymak için faydalı |

Hazne her seferinde **tek** nesne alacak şekilde tasarlanırsa (dar ağız + break-beam), sınıflandırma yeterlidir. Önerilen sınıflar: `pil`, `pil_degil` (yabancı nesne), `bos` (boş hazne — kalibrasyon/hata tespiti için).

### 2.2 Seçenek A — Sadece Pi 5 CPU (ek donanım yok) ✅ önerilen

**Ultralytics YOLO (resmi Pi 5 benchmark'ı var)** [S12]:

| Format (YOLO26n, 640 px, FP32, detection) | ms/kare (Pi 5) |
|---|---|
| PyTorch | 299.09 |
| ONNX | 125.99 |
| OpenVINO | 104.55 |
| LiteRT (TFLite) | 123.30 |
| MNN | 91.87 |
| **NCNN** | **67.03** |

- Ultralytics: "NCNN, Raspberry Pi cihazlarında en iyi çıkarım performansını verir"; dışa aktarma `model.export(format="ncnn")` [S12].
- LiteRT (`format=litert`) dışa aktarma Pi üzerinde çalışmıyor; x86_64 Linux veya macOS'ta yapılıp `.tflite` Pi'ye kopyalanmalı [S12].
- **Sınıflandırma modelleri:** `yolo26n-cls` 224 px'te 0.4 GFLOPs, 2.8 M parametre; ImageNet Top-1 %71.4 [S14]. Detection modeline göre çok daha hafif. ⚠ DOĞRULANMADI: Pi 5 üzerinde `-cls` modelleri için resmi ms ölçümü bulunamadı; FLOPs farkına bakarak detection'dan belirgin şekilde hızlı olması beklenir — kendi Pi'nizde `yolo benchmark` ile ölçün.
- Sınıflandırma veri seti klasör yapısı: `dataset/train/<sınıf>/`, `dataset/val/<sınıf>/`, isteğe bağlı `test/` [S15]. Eğitim: `yolo classify train data=dataset model=yolo26n-cls.pt epochs=... imgsz=224` [S14].
- Kurulum: `pip install ultralytics` (Ultralytics rehberi) veya Docker imajı `ultralytics/ultralytics:latest-arm64` [S12]. Raspberry Pi OS'ta pip sadece **sanal ortam (venv)** içine kurulabilir; apt ile gelen Picamera2'yi venv içinde görmek için `python3 -m venv --system-site-packages .venv` kullanın [S24].
- **Lisans:** Ultralytics AGPL-3.0; öğrenci/araştırma için uygun, ticari ürün için Enterprise lisans gerekir [S16].
- ⚠ DOĞRULANMADI: `-cls` modellerinin NCNN'ye dışa aktarımı ve Ultralytics ile yüklenmesi beklenir (rehber detection için gösteriyor); sorun çıkarsa ONNX'e düşün (125 ms detection seviyesi bile bu kullanım için yeterli).

**Alternatifler (CPU):**

- **Teachable Machine (Google):** Eğitim tarayıcıda TensorFlow.js ile yapılır [S19]. Görüntü modelleri için resmi repo'da `tflite`, `tensorflow` (Keras), `tensorflowjs`, `edgetpu` dışa aktarma kod parçacıkları var [S19]. En kolay başlangıç ama ince ayar imkânı az. ⚠ DOĞRULANMADI: Teachable Machine'in eski Keras `.h5` çıktısının güncel TensorFlow sürümleriyle uyum sorunu yaşattığı topluluk raporları var; TFLite çıktısını tercih edin.
- **LiteRT (eski adıyla TFLite) Python çalıştırıcısı:** Yeni paket `ai-edge-litert` (Linux ARM64 wheel'i var, CPython 3.10–3.14) [S18b]. Eski `tflite-runtime` Debian paketi artık güncellenmiyor [S18a].
- **Edge Impulse:** Pi 5 "tamamen destekleniyor"; CSI kamera `gstreamer1.0-libcamera` ile çalışır; CLI: `sudo npm install edge-impulse-linux -g --unsafe-perm` [S17]. Eğitim bulutta (Edge Impulse Studio) yapılır — görüntüler buluta yüklenir; çıkarım ise Pi'de offline çalışır. ⚠ DOĞRULANMADI: Pi 5 için FPS/ms rakamı sayfada yok.

### 2.3 Seçenek B — AI HAT+ (Hailo-8L 13 TOPS / Hailo-8 26 TOPS)

- AI HAT+ Pi 5 için; Hailo-8L **13 TOPS** veya Hailo-8 **26 TOPS**; fiyat $70'ten başlıyor [S10]. AI Kit üretimden kalktı; yeni tasarımlar için AI HAT+ veya AI HAT+ 2 (Hailo-10H, GenAI destekli) öneriliyor [S9].
- Yazılım: `hailo-all` paketi; rpicam-apps içinde Hailo post-processing demo aşamaları var; 64-bit Raspberry Pi OS **Trixie** gerekiyor [S9].
- **Özel (custom) model** için Hailo **Dataflow Compiler** gerekir; Hailo Developer Zone kaydı ister; eğitim/derleme örnekleri Model Zoo ve hailo-apps reposunda [S11]. `hailo-rpi5-examples` reposu kendini "outdated" ilan ediyor, `hailo-apps`'e yönlendiriyor [S11].
- ⚠ DOĞRULANMADI: Dataflow Compiler'ın x86_64 Linux bilgisayar istediği yaygın bilgidir; bu çalışmada resmi sayfada teyit edilemedi.
- **Değerlendirme:** Saniyede 1 kare bile yeten bir pil kutusu için gereksiz; derleme zinciri öğrenci için en zahmetli yol.

### 2.4 Seçenek C — Raspberry Pi AI Camera (IMX500)

- Sinir ağı kameranın içindeki sensörde çalışır; "harici hızlandırıcıya ya da Pi'nin CPU'da sinir ağı çalıştırmasına gerek yok" [S8]. Fiyat $70 [S7].
- Özel model zinciri: PyTorch/TF modeli → Sony MCT ile quantize (Edge-MDT, güçlü bir bilgisayarda) → `imxconv-pt`/`imxconv-tf` → Pi üzerinde `imx500-package` ile `network.rpk` [S8].
- Ultralytics: `yolo export model=yolo11n.pt format=imx` — yalnızca **YOLOv8n ve YOLO11n**, detect/segment/classify/pose; **YOLO26 desteklenmiyor**; dışa aktarma Linux + Python 3.10–3.12 + Java 17 ister [S13]. Ultralytics ölçümü: YOLO11n-cls 224 px'te 33.31 ms/kare (imx formatı) [S13].
- **Değerlendirme:** CPU'yu boşaltır ama dönüştürme zinciri daha kırılgan. Kamera henüz alınmadıysa ve ekip meraklıysa ikinci aşama seçeneği; ilk prototip için gerek yok.

### 2.5 Öneri (öğrenci için en basit uygulanabilir yol)

1. Camera Module 3 + Pi 5 CPU.
2. Kasayı ve aydınlatmayı **önce** yap, sonra fotoğraf topla (bkz. §3.2).
3. Bir dizüstünde (veya Colab'da) `yolo26n-cls` eğit → `format="ncnn"` → Pi'ye kopyala.
4. Karar kuralı: `top1 == "pil"` **ve** güven ≥ eşik (örn. 0.85; doğrulama setinde ayarlanır) **ve** sensör(ler) nesneyi doğruladı → kabul.

---

## 3. Veri setleri

### 3.1 Hazır açık veri setleri

| Veri seti | İçerik | Lisans | Değerlendirme |
|---|---|---|---|
| **TACO** (pedropro/TACO) | Doğadaki çöp; 1500 görüntü, 4784 anotasyon (repo'daki `annotations.json`) | Repo **MIT** (kod); görüntü/anotasyon lisansı README'de belirtilmemiş | `Battery` kategorisi var ama **yalnızca 2 anotasyon** [S20] → işe yaramaz |
| Roboflow Universe: "Battery Data Set" (thesis-e02gj) | Pil tespiti | CC BY 4.0 | ⚠ DOĞRULANMADI (Universe sayfaları otomatik erişimi 403 ile engelledi; bilgi arama motoru özetinden) [S21] |
| Roboflow Universe: "Batteries" (public-ws) | Pil | Public Domain | ⚠ DOĞRULANMADI [S21] |
| Roboflow Universe: "battery detection" (waste-seregation) | Object detection | CC BY 4.0 | ⚠ DOĞRULANMADI [S21] |
| Roboflow Universe: "Battery_Classification_Dataset" (diss-w44dg) | ~4.818 görüntü | ? | ⚠ DOĞRULANMADI [S21] |
| RecyBat24 (Scientific Data, 2025) | E-atıkta Li-ion (pouch, prizmatik, silindirik) | ? | ⚠ DOĞRULANMADI; ev tipi AA/AAA odaklı değil [S22] |

Kaggle'da AA/AAA/9V/düğme pil için tatmin edici, lisansı net bir set bu araştırmada bulunamadı.

**Sonuç:** Hazır setler (a) farklı ışık/arka plan içerir, (b) lisansları dataset bazında değişir (her birinin sayfasında lisansı tek tek kontrol edin ve atıf yapın). En fazla **ön eğitim / negatif örnek takviyesi** için kullanın. Asıl veri kendi kasanızdan gelmeli.

### 3.2 Kendi veri setini kasanın içinde toplama (önerilen)

Sabit kamera + sabit ışık + sabit, mat, tek renk arka plan = sınıflandırma problemi neredeyse "kolay" hale gelir. Pratik öneriler (mühendislik pratiği, ⚠ birincil kaynakla sayısal doğrulaması yok):

- **Pozlamayı ve beyaz dengesini kilitle** (`ExposureTime`, `AnalogueGain` elle [S4]); otomatik pozlama karelere fark katar.
- **Pil çeşitliliği:** AA, AAA, C, D, 9V, CR2032/düğme piller, farklı markalar, eski/paslı/etiketi soyulmuş, şarjlı NiMH, yönler (yatay/dikey/çapraz), haznede farklı konumlar.
- **Negatifler (`pil_degil`) — en önemli kısım:** silindirik ve metalik "pil kılığına girebilecek" nesneler: kalem, ruj, vida/somun, bozuk para, sigara izmariti, kâğıt rulo, şeker, el, parmak, boyanmış tahta çubuk, pil etiketi yapıştırılmış nesne vs.
- **`bos` sınıfı:** boş hazne, toz, gölge, ışık değişimi.
- Başlangıç hedefi olarak sınıf başına birkaç yüz görüntü makul bir kural-of-thumb'dır (⚠ DOĞRULANMADI — kaynak yok; doğrulama doğruluğuna bakarak artırın).
- **Veri sızıntısını önleyin:** train/val ayrımını rastgele kare bazında değil, **çekim oturumu / fiziksel nesne bazında** yapın (aynı pilin ardışık kareleri iki tarafa düşmesin).
- Uygulamaya "veri toplama modu" ekleyin: break-beam tetiklenince kare kaydet + öğretmen/ekip ekrandan etiketlesin. Sahada reddedilen/kabul edilen tüm kareleri saklamak modeli zamanla iyileştirmenizi sağlar.
- Kamera kasanın **içini** görsün, öğrencilerin yüzünü görmesin (KVKK, §6.3).

---

## 4. Destekleyici sensör / "araç" ve hile önleme

### 4.1 Pi 5 GPIO özellikleri (önemli)

- Pi 5'te GPIO, **RP1** I/O denetleyicisi üzerinden gelir; pad kontrolleri RP1'in parçasıdır [S23][S44].
- GPIO **3.3 V**'tur ve **5 V toleranslı değildir**; GPIO'ya doğrudan 5 V vermek SoC'ye kalıcı hasar verebilir [S23]. Tüm GPIO pinlerinin toplam akımı 50 mA ile sınırlı [S23].
- **Kütüphane:** gpiozero dokümanı: "Only lgpio works on the Pi 5." — `RPi.GPIO` ve `pigpio` Pi 5'i desteklemiyor [S25]. Raspberry Pi OS GPIO Zero ile gelir [S23][S24].
- `RPi.GPIO` API'sine bağımlı eski kodlar için `rpi-lgpio` uyumluluk katmanı var; ikisi aynı ortamda birlikte kurulamaz (ikisi de `RPi.GPIO` modülünü kurar) [S28].
- ⚠ Dikkat: Popüler `mfrc522` PyPI paketi (pimylifeup) `RPi.GPIO`'ya bağımlı [S29] → Pi 5'te ya `rpi-lgpio` ile ya da başka bir RC522 kütüphanesiyle kullanılmalı (⚠ DOĞRULANMADI: `rpi-lgpio` ile çalıştığı test edilmedi).

### 4.2 Sensör seçenekleri

| Sensör | Ne doğrular | Pi 5 bağlantısı | Artı / Eksi |
|---|---|---|---|
| **IR break-beam** (örn. Adafruit 3 mm, #2167) | "Ağızdan bir nesne geçti" | 3.3–5.5 V besleme; alıcı **open-collector** çıkış → pull-up gerekir (Pi'nin dahili pull-up'ı kullanılabilir) [S30]; gpiozero `Button`/`DigitalInputDevice` ile `when_activated` olayı [S26] | Ucuz, basit, hızlı; tetik için ideal. 3 mm sürümün menzili ~25 cm [S30]. **Önerilen.** |
| Ultrasonik HC-SR04 | Haznede nesne var mı / mesafe | ECHO 5 V → **gerilim bölücü şart** (örn. 330 Ω + 470 Ω) veya 3V3 uyumlu HC-SR04P [S26] | Küçük piller (düğme pil) için güvenilmez olabilir (⚠ DOĞRULANMADI). |
| **Yük hücresi + HX711** | Nesnenin ağırlığı | HX711: 24-bit ADC, 10/80 SPS, 2.6–5.5 V besleme, pin tabanlı seri arayüz (PD_SCK + DOUT, I²C değil) [S31] | Sahte nesneleri eler (AA alkalin ≈ 23 g — ⚠ DOĞRULANMADI: Energizer E91 datasheet'ine doğrudan erişilemedi). Mekanik montajı ve kalibrasyonu zahmetli. Python'da bit-banging gerekir. |
| İndüktif yakınlık sensörü (örn. LJ12A3 serisi) | Metal gövde var mı | ⚠ DOĞRULANMADI: yaygın modeller 6–36 V besleme ve NPN çıkış kullanır → optokuplör / seviye dönüştürücü ile 3.3 V'a indirilmeli (Pi 5 V toleranslı değil [S23]) | Pil gövdesi metal olduğu için güçlü bir ikinci doğrulama; plastik/tahta sahte nesneleri eler. ⚠ Menzil birkaç mm olduğundan hazne geometrisi dar olmalı. |
| **Servo kapaklı ara hazne** | — (aktüatör) | gpiozero `Servo`/`AngularServo`, varsayılan 1–2 ms darbe, 20 ms çerçeve [S27]; servoyu **ayrı 5 V kaynaktan** besleyin, yalnızca sinyal ucu GPIO'ya | Hileyi asıl engelleyen mekanizma: nesne AI onayından **önce** kutuya düşmez. |

⚠ DOĞRULANMADI: gpiozero'nun Pi 5'teki lgpio yazılımsal PWM'i servoda titreme (jitter) yapabilir; gpiozero dokümanı bu konuda bir şey söylemiyor [S27]. Titreme olursa harici PWM sürücü (örn. PCA9685, I²C) düşünün.

### 4.3 Önerilen mekanik akış (hile direnci)

```
[Ağız] → IR beam #1 (giriş) → [Ara hazne: kamera + LED + (ops.) indüktif/tartı]
                                        │
                         AI + sensör kararı
                    ┌───────────┴───────────┐
               KABUL: servo kapak       RED: servo ters yön
               → IR beam #2 → [Pil kutusu]   → [İade ağzı]
```

- Puan yalnızca **beam #2** (kutuya düşüş) doğrulandığında yazılır → "pili gösterip geri çekme" hilesi engellenir.
- Ağız tek nesne geçecek ölçüde dar; içeriye el sokulamayacak şekilde dirsekli (⚠ tasarım önerisi).
- Yazılım tarafı limitler: kullanıcı başına dakikada / günde maksimum pil, ardışık hızlı denemelerde kilit, her kabulün fotoğrafının saklanması (denetim izi).
- Kalan risk: Gerçek ama zaten sayılmış bir pili tekrar atmak mümkün değil (kutuya düştü); ama kullanıcı başkasının numarasıyla giriş yapabilir → §5.

---

## 5. Kioskta kullanıcı tanıma (kısa)

| Yöntem | Donanım | Artı | Eksi |
|---|---|---|---|
| **Dokunmatik ekranda okul no girme** | Touch Display 2 (5"/7" 720×1280, 10" 1200×1920; DSI) [S43] | Ek donanım yok; kayıt ile aynı veri | Başkasının numarasını yazmak kolay → isteğe bağlı 4 haneli PIN ekleyin |
| **RFID/NFC öğrenci kartı — RC522** | NXP MFRC522: 13.56 MHz, ISO/IEC 14443 A / MIFARE, SPI/I²C/UART, tipik okuma ~50 mm [S32] | Ucuz, hızlı, kartı olan okul için ideal | Kart UID'si kopyalanabilir (⚠ DOĞRULANMADI detay); Python kütüphanesi Pi 5 uyumluluğu (§4.1) |
| **NFC — PN532** | NXP PN532: 13.56 MHz, 80C51 tabanlı, ISO/IEC 14443 ve NFCIP-1 (ISO 18092), host arayüzü SPI/I²C/HSU (UART) [S33] | Daha geniş protokol desteği | RC522'den pahalı |
| **QR / barkod** | Aynı kamera veya ayrı USB okuyucu | Kartlara barkod basılabilir | Fotokopisi kolay; aynı kamerayı kullanmak akışı karmaşıklaştırır |

**Öneri:** Prototipte **okul no + PIN** (dokunmatik ekran). Okulun MIFARE kartı varsa ikinci aşamada RC522 ekleyin (kart UID'sini `users` tablosuna bağlayın).

---

## 6. Yerel veri depolama (SQLite) ve KVKK

### 6.1 Şema

SQLite notları (birincil kaynak):
- `UNIQUE` kısıtında **NULL değerler birbirinden farklı sayılır** → okul no sütunu mutlaka `NOT NULL` olmalı, yoksa iki NULL kayıt mükerrer sayılmaz [S34].
- Kısıt ihlalinde varsayılan çatışma algoritması `ABORT` [S34]; Python'da `sqlite3.IntegrityError` olarak gelir [S38].
- Foreign key'ler **varsayılan olarak kapalı**; her bağlantıda `PRAGMA foreign_keys = ON;` gerekir [S35].
- `STRICT` tablolar tip denetimi yapar [S34].
- WAL modu: okuyucular yazanı, yazan okuyucuyu bloklamaz; `PRAGMA journal_mode=WAL;` kalıcıdır [S36].

```sql
PRAGMA foreign_keys = ON;      -- her bağlantıda
PRAGMA journal_mode = WAL;     -- bir kez yeterli (kalıcı)

CREATE TABLE users (
  id          INTEGER PRIMARY KEY,
  school_no   TEXT    NOT NULL UNIQUE
              CHECK (length(school_no) BETWEEN 1 AND 12 AND school_no NOT GLOB '*[^0-9]*'),
  full_name   TEXT    NOT NULL CHECK (length(trim(full_name)) > 0),
  pin_hash    TEXT,                       -- isteğe bağlı PIN (düz metin DEĞİL)
  card_uid    TEXT    UNIQUE,             -- isteğe bağlı RFID; NULL olabilir (NULL'lar çakışmaz)
  is_active   INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0,1)),
  created_at  TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
) STRICT;

-- Her atım denemesi (kabul veya red) bir olay
CREATE TABLE deposits (
  id             INTEGER PRIMARY KEY,
  user_id        INTEGER NOT NULL REFERENCES users(id),
  created_at     TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
  outcome        TEXT    NOT NULL CHECK (outcome IN ('accepted','rejected','error')),
  predicted      TEXT    NOT NULL,        -- 'pil' | 'pil_degil' | 'bos'
  confidence     REAL    NOT NULL CHECK (confidence BETWEEN 0 AND 1),
  model_version  TEXT    NOT NULL,
  beam_in_ok     INTEGER NOT NULL CHECK (beam_in_ok IN (0,1)),
  beam_bin_ok    INTEGER NOT NULL CHECK (beam_bin_ok IN (0,1)),
  image_path     TEXT                      -- denetim için hazne fotoğrafı
) STRICT;

-- Puan defteri (ledger): bakiye = SUM(delta). Elle düzeltme de bir satırdır, UPDATE yok.
CREATE TABLE points_ledger (
  id          INTEGER PRIMARY KEY,
  user_id     INTEGER NOT NULL REFERENCES users(id),
  deposit_id  INTEGER UNIQUE REFERENCES deposits(id),   -- bir atım en fazla bir kez puan alır
  delta       INTEGER NOT NULL,
  reason      TEXT    NOT NULL CHECK (reason IN ('deposit','admin_adjust','redeem')),
  created_at  TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
) STRICT;

CREATE INDEX idx_deposits_user ON deposits(user_id, created_at);
CREATE VIEW user_totals AS
  SELECT u.id, u.school_no, u.full_name,
         COALESCE(SUM(p.delta),0) AS points,
         (SELECT COUNT(*) FROM deposits d WHERE d.user_id=u.id AND d.outcome='accepted') AS batteries
  FROM users u LEFT JOIN points_ledger p ON p.user_id = u.id GROUP BY u.id;
```

- Kabul edilen atım: `deposits` + `points_ledger` satırları **tek transaction** içinde yazılır (`with conn:` bloğu Python'da commit/rollback yapar [S38]).
- Uygulama katmanı da okul numarasını normalize etmeli (boşluk kırpma, baştaki sıfır politikası) — veritabanı `UNIQUE` son savunma hattı.
- Kayıt ekranında `IntegrityError` → kullanıcıya "Bu okul numarası zaten kayıtlı" mesajı (sessiz hata yok).

### 6.2 Yedekleme

- Canlı veritabanını kopyalamak için **Online Backup API** (uzun kilit olmadan) veya `VACUUM INTO 'yedek.db'` [S37]. Python'da `sqlite3.Connection.backup()` bu API'yi sarar [S38].
- WAL modunda `-wal` dosyası veritabanının parçasıdır; dosyayı kaba kopyalarken ayrılırsa veri kaybı/bozulma olabilir → dosya kopyası yerine backup API kullanın [S36].
- Öneri: `systemd` timer ile günlük yedek → USB belleğe; son N yedeği tut. microSD bozulmalarına karşı ⚠ DOĞRULANMADI (genel tecrübe): kaliteli kart veya Pi 5 M.2 SSD.

### 6.3 KVKK (6698 sayılı Kanun) temel notlar [S39]

- **Kişisel veri**: "Kimliği belirli veya belirlenebilir gerçek kişiye ilişkin her türlü bilgi" (m.3) → ad-soyad + okul numarası kişisel veridir; puan/atım geçmişi de kişiyle ilişkilendirildiği için öyle.
- **Genel ilkeler (m.4):** hukuka ve dürüstlüğe uygunluk; doğru ve güncel olma; belirli, açık ve meşru amaç; amaçla bağlantılı, sınırlı ve ölçülü olma; gerekli süre kadar muhafaza.
- **İşleme şartları (m.5):** Kural açık rıza; istisnalar arasında "ilgili kişinin temel hak ve özgürlüklerine zarar vermemek kaydıyla, veri sorumlusunun meşru menfaatleri için veri işlenmesinin zorunlu olması" vb.
- **Silme (m.7):** İşleme sebebi ortadan kalkınca veri resen veya talep üzerine silinir, yok edilir ya da anonim hâle getirilir → mezun/ayrılan öğrenci için silme/anonimleştirme fonksiyonu yapın.
- **Aydınlatma (m.10):** Veri elde edilirken veri sorumlusunun kimliği, amaç, aktarım, toplama yöntemi ve hukuki sebep, m.11 hakları bildirilmeli → kayıt ekranında kısa aydınlatma metni + onay kutusu.
- **Veri güvenliği (m.12):** Hukuka aykırı işlemeyi/erişimi önlemek ve muhafaza için teknik ve idari tedbirler → disk şifreleme veya en azından fiziksel kilit, yönetici arayüzünde parola, PIN'lerin hash'lenmesi, yedeklerin korunması, ihlal halinde bildirim (m.12/5).
- **Veri minimizasyonu önerisi:** Yalnızca okul no + ad-soyad; doğum tarihi, telefon vs. toplamayın. Liderlik tablosunda tam ad yerine kısaltma (örn. "Ayşe Y.") gösterin. Kamera kasanın içini görsün; hazne fotoğraflarında insan olmamalı.
- ⚠ DOĞRULANMADI / okul yönetimine sorulacak: Veri sorumlusunun kim olduğu (okul/MEB), **VERBİS** (Veri Sorumluları Sicili, m.16) kayıt yükümlülüğü ve istisnaları, öğrenciler reşit olmadığında rızanın veli tarafından verilmesi gerekip gerekmediği. Bunlar Kurul kararları/ikincil mevzuatla belirlenir; bu çalışmada incelenmedi. (Not: kvkk.gov.tr bu çalışma sırasında TLS sertifika hatası verdi; Kanun metni resmi Mevzuat Bilgi Sistemi'nden alındı.)

---

## 7. Yerel arayüz ve otomatik başlatma

### 7.1 Seçenekler

| Seçenek | Artı | Eksi |
|---|---|---|
| **Flask veya FastAPI + Chromium kiosk** ✅ | HTML/CSS ile kolay, güzel arayüz; aynı sunucu yönetici paneli de sunar; öğrencilerin web bilgisi yeter | İki parça (sunucu + tarayıcı) |
| PyQt / PySide | Tek süreç, tarayıcı yok | Arayüz geliştirmek daha zahmetli; Picamera2 Qt önizleme desteği bonus [S3] |

- Flask'in yerleşik geliştirme sunucusu üretim için **kullanılmamalı** — "secure, stable, efficient" olacak şekilde tasarlanmamış; yerel tek kullanıcı da "production" sayılır. Gunicorn veya Waitress gibi WSGI sunucusu kullanın [S40]. FastAPI tercih edilirse Uvicorn ile çalıştırılır (⚠ birincil kaynak bu çalışmada açılmadı: https://fastapi.tiangolo.com/deployment/).
- Sunucu yalnızca `127.0.0.1`'e bağlansın (ağa açık değil). Yönetici sayfaları parola korumalı olsun (kimlik doğrulamasız yönetim rotası olmasın).
- **Mimari öneri:** Kamera, GPIO ve SQLite'a erişen **tek** arka uç süreci; arayüz bu süreçle HTTP + Server-Sent Events / WebSocket üzerinden haberleşir (durumlar: `idle → identified → waiting_drop → analyzing → accepted/rejected → idle`).

### 7.2 Kiosk modu (resmi Raspberry Pi eğitimi) [S41]

- `~/.config/labwc/autostart` dosyasına (masaüstü yüklenince çalışır):

```sh
chromium http://127.0.0.1:8000 --kiosk --noerrdialogs --disable-infobars --no-first-run --enable-features=OverlayScrollbar --start-maximized &
```

- Aynı eğitim, `raspi-config` → Performance Options → **overlay file system** ile SD kartı salt-okunur yapmayı anlatıyor [S41]. ⚠ Dikkat: Overlay açıkken SQLite yazıları yeniden başlatmada kaybolur → veritabanını overlay dışında (ayrı, yazılabilir bölüm/USB/SSD) tutun ya da overlay kullanmayın. (Bu sonuç overlay'in tanımından çıkarım; ⚠ test edilmedi.)
- ⚠ DOĞRULANMADI: Masaüstü otomatik giriş ve ekran karartmayı kapatma ayarları raspi-config'de mevcut ama bu eğitimde anlatılmıyor.

### 7.3 systemd servisi [S42]

```ini
# /etc/systemd/system/pilmatik.service
[Unit]
Description=Pilmatik backend
After=network.target

[Service]
Type=exec
User=pilmatik
WorkingDirectory=/opt/pilmatik
ExecStart=/opt/pilmatik/.venv/bin/gunicorn -w 1 -b 127.0.0.1:8000 app:app
Restart=on-failure
RestartSec=3

[Install]
WantedBy=multi-user.target
```

- `Restart=on-failure` uzun soluklu servisler için önerilen seçim; `Type=exec`, `simple`'dan genelde daha iyi [S42].
- `-w 1`: Kamera ve GPIO tek süreçte kalmalı (birden çok worker kamerayı paylaşamaz — §1.4 notu).
- Etkinleştirme: `sudo systemctl enable --now pilmatik`.

---

## 8. Kasa (Zaxe) ve güvenlik

### 8.1 Zaxe baskı hacimleri (resmi kaynaklar)

| Model | Baskı hacmi (mm) | Kaynak |
|---|---|---|
| Zaxe X3 | 220 × 230 × 250 | Zaxe X3 kullanım kılavuzu [S45] |
| Zaxe Z3 | 400 × 300 × 350 | Zaxe Z3 kullanım kılavuzu (s. 8) [S46] |
| Zaxe X4 | 250 × 250 × 260 | zaxe.com ürün sayfası [S47] |
| Zaxe Z3S | 400 × 300 × 350 | zaxe.com ürün sayfası [S47] |
| Zaxe Z4 | 400 × 350 × 350 | zaxe.com ürün sayfası [S47] |
| Zaxe xlite / xlite+ | 220 × 230 × 200 (xlite+) | ⚠ DOĞRULANMADI — yalnızca üçüncü taraf (Aniwaa) kaynağı; zaxe.com'da sayfa yok |

Okulun yazıcı modelini öğrenin. X3/xlite sınıfı yazıcıda (≈22 cm) kasa tek parça basılamaz → **modüler tasarım**: alt kutu (pil haznesi, çıkarılabilir), orta modül (ara hazne + kamera + servo), üst panel (ekran + ağız). Parçalar vida + ısıyla gömülen somun ile birleşsin (⚠ tasarım önerisi).

### 8.2 Kamera montajı ve aydınlatma

- Camera Module 3 standart lens ~10 cm, Wide ~5 cm minimum odak mesafesine sahip [S1]; kamera–hazne tabanı mesafesini buna göre sabitleyin ve `LensPosition` ile odağı kilitleyin [S4].
- Kamera haznenin **üstünde**, aşağı bakan; hazne tabanı mat, tek renk (pillerle kontrast için açık gri/beyaz önerilir — ⚠ test edin).
- Aydınlatma: kapalı hazne (dış ışık girmesin) + dağıtıcılı (difüzörlü) LED; LED'leri GPIO'dan doğrudan değil MOSFET/transistör ile sürün (GPIO toplam 50 mA sınırı [S23]).
- Kamera ve kablo yuvası: Pi 5 kablosu 200/300/500 mm [S5] — kasada kablo yolunu buna göre planlayın.
- Pi 5 için resmi 27 W USB-C güç kaynağı önerilir [S44]; servo/LED için ayrı 5 V hat.

### 8.3 Pil güvenliği

- EPA (ABD Çevre Koruma Ajansı): Li-ion piller ezilir veya hasar görürse yangın tehlikesi oluşur; "kullanılmış piller bile yaralanmaya veya yangına yol açacak enerjiye sahip olabilir"; yangını önlemek için **kutup başlarını yalıtkan bantla kaplayın ve/veya ayrı plastik poşetlere koyun** [S48].
- Tasarım sonuçları:
  - Mekanizma pili **ezmemeli, delmemeli, sıkıştırmamalı** (servo kapak yalnızca devirsin/kaydırsın; kesici kenar yok).
  - Toplama kutusu **iletken olmayan** malzemeden (PLA/PETG baskı uygun); içinde açık metal yüzey olmasın ki pillerin kutupları kısa devre olmasın (EPA'nın bant önerisinin gerekçesi kısa devre/yangın [S48]).
  - Elektronik (Pi, güç) pil haznesinden fiziksel olarak ayrı bölmede.
  - Şişmiş/hasarlı Li-ion pil ve büyük Li-ion paketler (laptop/telefon bataryası) kabul edilmemeli; ağız ölçüsü bunu fiziksel olarak engellesin; kutu üstüne uyarı etiketi.
  - Kutuyu dolmadan boşaltın; düğme piller çocuklar için yutma tehlikesi taşır (TAP sitesinde bu konuda içerik var [S49]).
- **Toplanan pillerin teslimi:** Türkiye'de TAP (Taşınabilir Pil Üreticileri ve İthalatçıları Derneği) kurumlara bedelsiz atık pil toplama malzemesi sağlıyor ve okullar arası kampanya düzenliyor [S49]. ⚠ DOĞRULANMADI: Toplanan pillerin okuldan TAP/belediye tarafından nasıl alındığı — okul TAP ile iletişime geçmeli.

---

## 9. Uçtan uca mimari, aşamalı plan, malzeme listesi

### 9.1 Mimari

```
┌──────────── Raspberry Pi 5 (offline) ───────────────────────────────┐
│  Chromium kiosk ──HTTP/SSE──▶  pilmatik backend (tek süreç, systemd) │
│  (Touch Display 2)             ├─ ui/api: Flask+Gunicorn (127.0.0.1)│
│                                ├─ camera: Picamera2 (tek sahip)      │
│                                ├─ vision: yolo26n-cls (NCNN)         │
│                                ├─ io: gpiozero/lgpio                 │
│                                │    beam_in, beam_bin, servo, LED,   │
│                                │    (ops.) indüktif, HX711, RC522     │
│                                ├─ db: SQLite (WAL, FK on)            │
│                                └─ backup: systemd timer → USB        │
└──────────────────────────────────────────────────────────────────────┘
```

**Atım durum makinesi:**
1. `idle` → kullanıcı okul no (+PIN) girer → `identified` (60 sn zaman aşımı).
2. `waiting_drop` → beam_in tetiklenir → kısa bekleme (nesne otursun) → `analyzing`.
3. 3–5 kare yakala, her birini sınıflandır, çoğunluk/ortalama güven (⚠ öneri).
4. Kural: `pil` ∧ güven ≥ eşik ∧ (ops.) metal/ağırlık uygun → servo "kabul" → beam_bin ≤ 2 sn içinde → **transaction**: `deposits(accepted)` + `points_ledger(+1)`.
5. Aksi halde servo "red" → iade ağzı; `deposits(rejected)` (puan yok).
6. beam_bin gelmezse → `error`, puan yok, yönetici uyarısı (sıkışma).

### 9.2 Aşamalı yapım planı

| Faz | Hedef | Bitti kriteri |
|---|---|---|
| 0. Donanım ayağa kaldırma | OS, `rpicam-hello`, Picamera2 kare yakalama, gpiozero ile break-beam + servo | Kamera görüntüsü, beam olayı, servo hareketi terminalde görülüyor |
| 1. Kaba kasa (karton/köpük) + ışık | Kamera mesafesi, ışık, arka plan sabit | Tutarlı görüntüler |
| 2. Veri toplama aracı | beam tetikleyince otomatik kare + etiket klasörleri | Sınıf başına yeterli görüntü |
| 3. Model | `yolo26n-cls` eğit → NCNN → Pi'de ölç | Doğrulama setinde hedef doğruluk; Pi'de ms ölçüldü |
| 4. Mekanik akış | Ara hazne + servo + beam_bin; kabul/red | 100 deneme, sıkışma yok |
| 5. Yazılım | SQLite şema, kayıt (mükerrer engelli), giriş, atım, puan, yönetici paneli, yedek | Tüm durumlar (yükleniyor/hata/boş/başarılı) ekranda; birim testleri geçiyor |
| 6. Zaxe kasa | Modüler parçalar, kablo yolu, servis kapağı | Montaj + 1 gün sürekli çalışma |
| 7. Pilot | Okulda deneme, reddedilen kareleri toplayıp modeli yeniden eğitme | Hile/sıkışma vakaları kayıt altında |

### 9.3 Malzeme listesi (BOM)

Fiyatlar yalnızca resmi sayfada görüldüğü yerde verildi; diğerleri için güncel bayi fiyatına bakın.

| # | Parça | Not / kaynak |
|---|---|---|
| 1 | Raspberry Pi 5 (4 GB yeterli olması beklenir ⚠) | 1–16 GB seçenekleri [S44] |
| 2 | Resmi 27 W USB-C güç kaynağı | [S44] |
| 3 | Active Cooler | ⚠ sürekli çıkarım için önerilir (birincil kaynakla doğrulanmadı) |
| 4 | microSD (veya M.2 HAT + SSD) | |
| 5 | Camera Module 3 (veya Wide) | $25'ten başlıyor [S6] |
| 6 | Pi 5 kamera kablosu (22-pin mini ↔ 15-pin standard), 200/300 mm | [S5] |
| 7 | Touch Display 2 (7": $60) | [S43] |
| 8 | 2× IR break-beam (3 mm) | [S30] |
| 9 | Servo (mikro, metal dişli tercih ⚠) + ayrı 5 V hat | gpiozero Servo [S27] |
| 10 | Beyaz LED şerit/halka + MOSFET modülü + difüzör | |
| 11 | (Ops.) İndüktif yakınlık sensörü + optokuplör | ⚠ |
| 12 | (Ops.) Yük hücresi + HX711 | [S31] |
| 13 | (Ops.) RC522 veya PN532 modülü | [S32][S33] |
| 14 | (Ops., 2. aşama) AI HAT+ 13 TOPS ($70'ten) veya AI Camera ($70) | [S10][S7] |
| 15 | Filament (PLA/PETG), vida, ısıyla gömülen somun, kablo, jumper | |

### 9.4 Açık sorular / bilinmeyenler

1. Okulda hangi kamera modülü var? (v2 ise elle odak; HQ ise lens seçimi.)
2. Okulun Zaxe modeli? (X3/xlite → modüler kasa şart; Z3/Z3S/Z4 → büyük parçalar mümkün.)
3. Kabul edilecek pil türleri: yalnızca AA/AAA mı, düğme pil ve 9V de mi? Li-ion kabul edilecek mi? (Ağız boyutu, sınıflar, güvenlik bunu belirler.)
4. Puanlar neye dönüşecek (ödül, sıralama)? `redeem` akışı gerekiyor mu?
5. Okulun öğrenci kartı var mı, MIFARE mi?
6. KVKK: veri sorumlusu kim, aydınlatma metnini kim onaylar, veli onayı gerekli mi, VERBİS durumu?
7. Tek kutu mu, birden fazla kutu mu? (Birden fazlaysa offline kalmak isteniyorsa veri birleştirme ayrı bir problem.)
8. Pi 5 CPU'da `-cls` modelinin gerçek gecikmesi ve kasadaki ısınma — ölçülmeli.
9. Trixie üzerinde tüm kurulum adımlarının (Ultralytics, NCNN, Picamera2 venv) doğrulanması.
10. Toplanan pillerin TAP/belediye ile teslim süreci.

---

## Kaynaklar (birincil)

- [S1] Raspberry Pi — Camera documentation (hardware specs, 15/22-pin pinout): https://www.raspberrypi.com/documentation/accessories/camera.html
- [S2] Raspberry Pi — Camera software (rpicam-apps, legacy Picamera): https://www.raspberrypi.com/documentation/computers/camera_software.html
- [S3] raspberrypi/picamera2 (GitHub): https://github.com/raspberrypi/picamera2
- [S4] The Picamera2 Library manual (PDF): https://datasheets.raspberrypi.com/camera/picamera2-manual.pdf
- [S5] Raspberry Pi Camera Cable (Pi 5 / Zero, 22-way FPC): https://www.raspberrypi.com/products/camera-cable/
- [S6] Raspberry Pi Camera Module 3 ürün sayfası: https://www.raspberrypi.com/products/camera-module-3/
- [S7] Raspberry Pi AI Camera ürün sayfası: https://www.raspberrypi.com/products/ai-camera/
- [S8] Raspberry Pi AI Camera documentation: https://www.raspberrypi.com/documentation/accessories/ai-camera.html
- [S9] Raspberry Pi — AI (AI Kit / AI HAT+ / AI HAT+ 2) documentation: https://www.raspberrypi.com/documentation/computers/ai.html
- [S10] Raspberry Pi AI HAT+ ürün sayfası: https://www.raspberrypi.com/products/ai-hat/
- [S11] hailo-ai/hailo-rpi5-examples (GitHub): https://github.com/hailo-ai/hailo-rpi5-examples
- [S12] Ultralytics — Raspberry Pi guide (Pi 5 benchmarkları): https://docs.ultralytics.com/guides/raspberry-pi/
- [S13] Ultralytics — Sony IMX500 export: https://docs.ultralytics.com/integrations/sony-imx500/
- [S14] Ultralytics — Image classification task: https://docs.ultralytics.com/tasks/classify/
- [S15] Ultralytics — Classification dataset format: https://docs.ultralytics.com/datasets/classify/
- [S16] ultralytics/ultralytics (LICENSE AGPL-3.0, README lisans bölümü): https://github.com/ultralytics/ultralytics
- [S17] Edge Impulse — Raspberry Pi 5: https://docs.edgeimpulse.com/hardware/boards/raspberry-pi-5
- [S18a] Google — LiteRT Python quickstart (tflite-runtime): https://developers.google.com/edge/litert/microcontrollers/python
- [S18b] PyPI — ai-edge-litert: https://pypi.org/project/ai-edge-litert/
- [S19] googlecreativelab/teachablemachine-community (GitHub; `snippets/markdown/image/{tflite,tensorflow,tensorflowjs,edgetpu}`): https://github.com/googlecreativelab/teachablemachine-community
- [S20] pedropro/TACO (GitHub) ve `data/annotations.json`: https://github.com/pedropro/TACO
- [S21] Roboflow Universe veri setleri (⚠ sayfalar 403 döndü, yalnızca arama özetleri): https://universe.roboflow.com/thesis-e02gj/battery-data-set , https://universe.roboflow.com/public-ws/batteries , https://universe.roboflow.com/waste-seregation/battery-detection-m7onv , https://universe.roboflow.com/diss-w44dg/battery_classification_dataset
- [S22] RecyBat24 (Scientific Data, 2025) — ⚠ yalnızca arama özeti: https://iris.unical.it/retrieve/28ca8864-b216-4aa0-9423-21bd2e699b5c/s41597-025-05211-5.pdf
- [S23] Raspberry Pi hardware documentation (GPIO, RP1, 3.3 V, 50 mA): https://www.raspberrypi.com/documentation/computers/raspberry-pi.html
- [S24] Raspberry Pi OS documentation (Trixie, venv, GPIO Zero): https://www.raspberrypi.com/documentation/computers/os.html
- [S25] gpiozero — API Pins ("Only lgpio works on the Pi 5"): https://gpiozero.readthedocs.io/en/stable/api_pins.html
- [S26] gpiozero — API Input Devices (Button, DistanceSensor): https://gpiozero.readthedocs.io/en/stable/api_input.html
- [S27] gpiozero — API Output Devices (Servo): https://gpiozero.readthedocs.io/en/stable/api_output.html
- [S28] rpi-lgpio documentation: https://rpi-lgpio.readthedocs.io/en/latest/
- [S29] PyPI — mfrc522 (requires RPi.GPIO, spidev): https://pypi.org/project/mfrc522/
- [S30] Adafruit IR Break Beam Sensor 3mm (#2167): https://www.adafruit.com/product/2167
- [S31] Avia Semiconductor HX711 datasheet (SparkFun kopyası): https://cdn.sparkfun.com/datasheets/Sensors/ForceFlex/hx711_english.pdf
- [S32] NXP MFRC522 datasheet: https://www.nxp.com/docs/en/data-sheet/MFRC522.pdf
- [S33] NXP PN532 User Manual UM0701-02: https://www.nxp.com/docs/en/user-guide/141520.pdf
- [S34] SQLite — CREATE TABLE (UNIQUE, NOT NULL, CHECK, STRICT): https://www.sqlite.org/lang_createtable.html
- [S35] SQLite — Foreign Key Support: https://www.sqlite.org/foreignkeys.html
- [S36] SQLite — Write-Ahead Logging: https://www.sqlite.org/wal.html
- [S37] SQLite — Online Backup API: https://www.sqlite.org/backup.html
- [S38] Python — sqlite3 modülü (IntegrityError, context manager transaction, Connection.backup): https://docs.python.org/3/library/sqlite3.html
- [S39] 6698 sayılı Kişisel Verilerin Korunması Kanunu (Mevzuat Bilgi Sistemi): https://www.mevzuat.gov.tr/MevzuatMetin/1.5.6698.pdf
- [S40] Flask — Deploying to Production: https://flask.palletsprojects.com/en/stable/deploying/
- [S41] Raspberry Pi — How to use a Raspberry Pi in kiosk mode: https://www.raspberrypi.com/tutorials/how-to-use-a-raspberry-pi-in-kiosk-mode/
- [S42] systemd.service(5): https://www.freedesktop.org/software/systemd/man/latest/systemd.service.html
- [S43] Raspberry Pi Touch Display 2: https://www.raspberrypi.com/products/touch-display-2/
- [S44] Raspberry Pi 5 ürün sayfası: https://www.raspberrypi.com/products/raspberry-pi-5/
- [S45] Zaxe X3 User Manual (PDF): https://cdn.zaxe.com/knowledge-base/docs/global/zaxe-x3-user-manual.pdf
- [S46] Zaxe Z3 User Manual (PDF, s. 8 "Technical Information"): https://cdn.zaxe.com/knowledge-base/docs/global/zaxe-z3-user-manual.pdf
- [S47] Zaxe ürün sayfaları: https://zaxe.com/3dprinters/zaxe-x4 , https://zaxe.com/3dprinters/zaxe-z3s , https://zaxe.com/3dprinters/zaxe-z4
- [S48] US EPA — Used Lithium-Ion Batteries: https://www.epa.gov/recycle/used-lithium-ion-batteries
- [S49] TAP — Taşınabilir Pil Üreticileri ve İthalatçıları Derneği: https://www.tap.org.tr/
