# Pilmatik — Proje Notları

Son güncelleme: 2026-11-25

Ayrıntılı araştırmalar ve kaynaklar:
- `docs/research/pi5-pil-geri-donusum.md` — genel mimari, kamera, AI, veritabanı, KVKK
- `docs/research/pi5-donanim-eksikler.md` — ekran, CAD dosyaları, ray, LED, IR, güç, ısı, malzeme listesi, pin planı

## Proje özeti

Öğrenci projesi. Kullanıcı atık pili kutuya atar, kamera ve Pi üzerindeki AI pili doğrular, kullanıcıya puan yazılır.
- Tamamen lokal/offline çalışır, veriler Raspberry Pi 5 üzerinde kalır.
- Kullanıcı okul numarası + ad soyad ile kayıtlı. Okul numarası tekil: aynı numarayla iki kullanıcı olamaz.

## Kesinleşen kararlar

| Konu | Karar |
|---|---|
| Bilgisayar | Raspberry Pi 5 |
| Ekran | Resmi Raspberry Pi Touch Display 2 (7"), DSI. Kablosu kutudan çıkıyor. Doğal yönü dikey. |
| Kamera | Raspberry Pi kamera; önerilen Camera Module 3, standart sürüm (NoIR değil) |
| Kasa | Her şey 3D modellenip Zaxe yazıcıda basılacak |
| Pil girişi | Pil içeri bir ray ile alınacak |
| Aydınlatma | Pil bölmesi LED ile aydınlatılacak |
| Algılama | IR sensör (break-beam önerildi) |
| Veri | SQLite, SD kartta. Harici disk (NVMe) yok. |
| Dil | Python |

## Öneriler (kesin karar değil)

- **Arayüz:** NiceGUI ve Chromium kiosk modu. Ekran klavyesi uygulamanın içinde yapılacak: okul numarası için rakam tuş takımı, ad soyad için Türkçe harfli klavye.
- **Pil tanıma:**
  - Sınıflandırma modeli `yolo26n-cls`; 3 sınıf: `pil` / `pil_degil` / `bos`.
  - Dizüstünde eğitilecek, NCNN formatına çevrilip Pi'de çalışacak.
  - Veri, gerçek kutunun içinde çekilecek. Hedef: `pil` ~300+, `pil_degil` ~300+, `bos` ~100.
  - Karar kuralı: 5 karenin en az 4'ü `pil` ve her birinde güven ≥ %85.
- **Hile önleme:**
  - IR1 nesneyi algılar, kamera ve AI kararı verir.
  - Onay gelirse servo kapak açılır. Gelmezse nesne iade ağzına gider.
  - Puan ancak IR2 kutuya düşüşü görünce yazılır.
- **Veritabanı:**
  - `school_no TEXT NOT NULL UNIQUE`
  - `PRAGMA foreign_keys=ON`, WAL modu, `PRAGMA synchronous=FULL`
  - Puan, pil atım (olay) tablosundan hesaplanır.
  - Düzenli olarak USB belleğe yedek alınır.
- **Servo:** MG90S. Donanım PWM ile GPIO12'den ya da PCA9685 kartıyla sürülecek. Yazılımsal PWM servoyu titretiyor.
- **LED:** Işık dağıtılarak verilecek (difüzör/kubbe). PWM ile kısma yapılmayacak, LED tam açık yanacak. AO3400A MOSFET ile anahtarlanacak. Kameranın pozlaması ve beyaz ayarı sabitlenecek.
- **IR:** Pull-up yalnızca 3.3 V'a bağlanacak, Pi 5'in pinleri 5 V'a dayanıklı değil. Sensör, pilin rayda yavaş kaydığı yere konacak.
- **Güç:**
  - Pi + ekran: resmi 27 W USB-C adaptör.
  - Servo + LED: ayrı 5 V 3 A sigortalı adaptör, Pi ile ortak GND.
- **Isı:** Active Cooler takılacak. Havalandırma altta giriş, üstte çıkış olacak. Elektronik bölmesi PETG, dış parçalar PLA olabilir.
- **Ekstralar:**
  - Saat pili (ML2020): internetsiz çalışırken saat doğru kalsın.
  - Kutu doldu sensörü (IR3)
  - Buzzer
  - Bakım kapağı anahtarı
- **Pin planı:**

  | Parça | GPIO |
  |---|---|
  | IR1 / IR2 / IR3 | 17 / 27 / 22 |
  | Servo | 12 |
  | LED MOSFET | 23 |
  | Buzzer | 24 |
  | Kapak anahtarı | 25 |

## 3D tasarım (şu anki aşama)

Gereken çizimler ve ölçüler:
- **Resmi STEP dosyası olanlar:** Pi 5 ve Touch Display 2. Camera Module 3 ve Active Cooler için yalnızca PDF çizim var.
- **Pi 5 montaj delikleri:** Ø2.7 mm, 58×49 mm aralıklı.
- **Camera Module 3 delik aralığı:** ~21×12.5 mm. PDF'ten okundu (⚠), basmadan önce kumpasla ölçülmeli.
- **CAD aracı:** Onshape veya FreeCAD (ikisi de STEP açıyor).
- **Ray:**
  - Ağız ~Ø36 mm. En büyük D pil 34.2 mm.
  - Uzun nesneler geçemesin diye rayda dirsek olacak.
  - Eğim 30–45° (tahmin ⚠, denenmeli).
- **Parçalar ve bölmeler:**
  - Ekran çerçevesi
  - Kamera ve LED kubbesi
  - Ray ve servo kapak
  - İade ağzı
  - Pil haznesi
  - Elektronik bölmesi (havalandırmalı)
  - Bakım kapağı

## Açık sorular

- [ ] **Zaxe'nin tam modeli** (kullanıcı öğrenecek). Baskı hacmi kasanın parçalara bölünmesini belirler. Resmi hacimler:
  - X3: 220×230×250 mm
  - X4: 250×250×260 mm
  - Z3/Z3S: 400×300×350 mm
  - Z4: 400×350×350 mm
- [ ] Kabul edilecek pil türleri: düğme pil ve Li-ion dahil mi? Ray ölçüsünü değiştirir.
- [ ] Kamera modeli kesin mi (Camera Module 3)?
- [ ] KVKK: veli rızası ve veri sorumlusu. Okul yönetimine sorulacak.
- [ ] Prototipte denenecek: break-beam düşen düğme pili yakalıyor mu?

## Sonraya bırakılanlar

- Yazılım:
  - NiceGUI iskeleti
  - SQLite şeması
  - Sensör ve AI için mock modüller
  - Veri toplama modu
  - `train.py`
