# Pilmatik — Donanım eksikleri: ekran, kasa/CAD, ray, aydınlatma, IR sensör, güç, ısı

> Tarih: 2026-11-25. Önceki rapor: [`pi5-pil-geri-donusum.md`](./pi5-pil-geri-donusum.md) (kamera yazılımı, yapay zekâ, SQLite şeması, KVKK, kiosk, systemd, Zaxe baskı hacimleri). Burada o raporun **kapsamadığı** donanım kararları var; tekrar yerine `[S#]` ile o rapora atıf yapılır.
> Bu raporun kaynakları `[T#]` olarak numaralı (liste en sonda). Birincil kaynakla doğrulanamayan iddialar **⚠ DOĞRULANMADI**. "⚠ tasarım önerisi" = mühendislik yargısı, kaynak yok; prototipte test edin.

## 0. Özet (TL;DR)

- **Ekran:** **Touch Display 2 – 7"** alın (720×1280, $60, 5 parmak dokunmatik, 2.4 W, 2030'a kadar üretimde) [T2][T3]. Pi 5 için 22→15 yollu "Standard–Mini" ekran kablosu **kutudan çıkıyor** [T1][T3]. Pi 5'in iki MIPI portu var ve "iki kamera veya ekranın herhangi bir kombinasyonunu" destekliyor → kamera + ekran aynı anda sorunsuz [T8]. Ekran **doğal olarak dikey (portrait)**; kiosk arayüzünü dikey tasarlarsanız döndürmeye gerek kalmaz.
- **CAD:** Resmi **STEP dosyaları var**: Pi 5 [T9] ve Touch Display 2 7" [T4]. Camera Module 3 ve Active Cooler için yalnızca PDF ölçü çizimi var [T10][T12]. Öneri: **Onshape** (tarayıcıda çalışır, eğitim için ücretsiz [T52]) veya **FreeCAD**. OpenSCAD STEP içe aktaramaz [T51].
- **Ray/hazne:** Pil ölçüleri üretici datasheet'lerinden tabloda (§3.1). En büyük kabul edilecek pil (öneri: D, Ø ≤ 34.2 mm [T32]) ağız ölçüsünü belirler. Servo için **MG90S** (metal dişli, 1.8 kg·cm @4.8 V [T28]); D pil 139 g [T32], yük küçük.
- **Servo sürme:** Pi 5'te gpiozero/lgpio servo darbeleri **yazılımla zamanlanıyor**; lgpio'nun yazarı "servo kıpırdar, yalnızca test için kullanırım" diyor [T23]. Kalıcı çözüm: **donanım PWM** (GPIO12, `dtoverlay=pwm-2chan,...`) [T21][T22][T25] veya Pi 5'e özel `pwm-pio` [T21] veya **PCA9685** I²C kartı [T26]. Hareketten sonra `servo.detach()` ile sinyali kesmek titremeyi bitirir [T24].
- **Aydınlatma:** Beyaz LED + **difüzör** (kubbe/dağınık ışık parlak yüzeylerde yansımayı azaltır [T40]); LED'i **PWM ile kısmayın**, sürekli yakın; kamerada pozlama + beyaz dengesini kilitleyin [S4][T39]. LED'i GPIO'dan doğrudan değil **mantık seviyeli MOSFET** (örn. AO3400A, R<sub>DS(on)</sub> < 48 mΩ @ V<sub>GS</sub>=2.5 V [T42]) ile anahtarlayın. Tek GPIO en fazla 16 mA, tümü toplam 50 mA [T13][T15].
- **IR sensör:** Düşen küçük pil için **break-beam** (verici + alıcı karşılıklı) reflektif TCRT5000'den daha uygun; TCRT5000'in en iyi mesafesi **2.5 mm**, menzili 0.2–15 mm [T37]. Adafruit break-beam: tepki < 2 ms, açık kollektör çıkış [T36]. **Pull-up'ı 3.3 V'a yapın, asla 5 V'a değil** (Pi GPIO 5 V toleranslı değil [T15]).
- **Güç:** Pi 5 için resmi **27 W (5.1 V / 5 A)** adaptör [T18]; 3 A'lık kaynakla USB çıkışı 1.6 A yerine **600 mA**'e düşer [T13]. **Servo + LED'leri ayrı 5 V kaynaktan** besleyin, toprakları (GND) birleştirin (§6).
- **Isı/filament:** Pi 5 85 °C'de sert kısma (throttling) yapar; "hava geçirmez kasa" ek soğutma gerektiren durumlardan biri [T43][T44]. Active Cooler + giriş/çıkış havalandırma delikleri. Elektronik bölmesi için **PETG** (HDT 68 °C) PLA'dan (HDT 55 °C) daha güvenli [T45].
- **Diğer:** Offline doğru saat için **RTC pili** (ML2020, şarjlı, JST) + `dtparam=rtc_bbat_vchg=3000000` [T14][T50]. SQLite için `PRAGMA synchronous=FULL` (WAL'de dayanıklı) [T53]; mümkünse **NVMe (M.2 HAT+)** [T49]; SD kartın yazma ömrü sınırlı [T48].

---

## 1. 7" dokunmatik ekran

### 1.1 Seçenek karşılaştırması

| | **Touch Display 2 – 7"** ✅ | Orijinal Touch Display (7") | Üçüncü parti 7" (HDMI veya DSI) |
|---|---|---|---|
| Çözünürlük | 720 × 1280, doğal dikey [T3] | 800 × 480 [T5][T6] | Modele göre |
| Dokunmatik | Kapasitif, 5 parmak; sürücü Raspberry Pi OS'ta hazır [T3] | 10 nokta [T5] | HDMI modellerde genelde USB dokunmatik ⚠ DOĞRULANMADI (Waveshare wiki'sine erişilemedi) |
| Güç | 2.4 W (backlight 5 V @ 450 mA, TFT 3.3 V @ 50 mA); GPIO 5 V pininden [T3][T1] | 200 mA @ 5 V (tipik, tam parlaklık) [T5] | Genelde ayrı USB besleme ⚠ |
| Pi 5 kablosu | 22→15 "Standard–Mini" **kutuda** [T1][T3] | 22→15 kablo **ayrıca alınır** [T5][T7] | HDMI modelde micro-HDMI → HDMI kablo ⚠ |
| Parlaklık | 500 cd/m², anti-glare yüzey [T3] | 250 cd/m² [T5] | — |
| Fiyat / ömür | $60, en az Ocak 2030'a kadar üretim [T2][T3] | ≥ Ocak 2030 [T6] | — |
| CAD | **STEP dosyası var** [T4] | PDF mekanik çizim (RP-008246-DS) [T5] | Üreticiye bağlı |

**Karar:** Touch Display 2 – 7". Kablo kutudan çıkıyor, Raspberry Pi OS otomatik tanıyor ("Raspberry Pi Model B+ ve sonrası ekranı otomatik algılar") [T1], STEP dosyası bezel tasarımını kolaylaştırıyor. Üçüncü parti ekranlar ek sürücü/overlay ve ayrı besleme getirebilir, CAD dosyası da garanti değil.

### 1.2 Bağlantı (Pi 5)

- **Video/dokunma:** FFC şerit kablo; küçük 22 yollu uç Pi'ye, büyük 15 yollu uç ekrana takılır. Ekranda metal kontaklar ekrandan **uzağa** bakar; Pi tarafında kontaklar Ethernet/USB-A portlarına bakar [T1].
- **Güç:** Kutudaki GPIO güç kablosu: kırmızı (5 V) → **pin 2**, siyah (GND) → **pin 6** [T1]. "Güç kablosunu yanlış bağlamak ekrana zarar verebilir" [T1].
- Pi 5, ekranın arkasına M2.5 vida ve köşe ara parçalarıyla doğrudan monte edilebilir; kutuda 8 adet M2.5 vida var [T1][T3]. Kasada Pi'yi ayrı yere koyacaksanız daha uzun kablo gerekir; Standard–Mini **ekran** kablosu 200/300/500 mm boylarında satılıyor [T7].
- ⚠ DOĞRULANMADI: "Camera Cable" [S5] ve "Display Cable" [T7] ayrı ürünler; birbirinin yerine kullanmayın (pin dizilimi farkı birincil kaynakta açıkça yazılı bulunamadı, ama ürünler ayrı satılıyor).

### 1.3 Kamera + ekran aynı anda

- Pi 5'te "iki adet dört hatlı 1.5 Gbps MIPI alıcı-verici ... iki kameraya veya ekrana kadar herhangi bir kombinasyonu destekleyen" yapı var [T8]. Yani **CAM/DISP 0 → kamera, CAM/DISP 1 → ekran** (ya da tersi). Pi 5'te 7" Touch Display 2 çoklu ekran destekli [T1].
- Kamera kendi Standard–Mini **kamera** kablosunu kullanır [S5].

### 1.4 Yazılım: dokunma, döndürme, ekran karartma, klavye

- **Dokunmatik sürücü:** Ek kurulum yok; "Raspberry Pi OS dokunmatik sürücüleri sağlar" [T3]. Masaüstünde fare olmadan seçme/sürükleme/kaydırma çalışır [T1].
- **Döndürme:**
  - Masaüstü (Chromium kiosk dahil): *Preferences > Control Centre > Screens* → DSI-1 sağ tık → *Orientation* [T1].
  - Konsol: `/boot/firmware/cmdline.txt` satırına `video=DSI-1:720x1280@60,rotate=<0|90|180|270>`; bu yalnızca metin konsolunu döndürür [T1].
  - Dokunmatik eksen ayarı (`invx`, `invy`, `swapxy`) yalnızca **masaüstü dışı** kullanımda gerekir: `dtoverlay=vc4-kms-dsi-ili9881-7inch,invx,invy` [T1].
  - **Öneri:** Arayüzü dikey (720×1280) tasarlayın; döndürme ve dokunma eksen ayarı derdi ortadan kalkar. Okul no tuş takımı + büyük butonlar dikeyde rahat sığar (⚠ tasarım önerisi).
- **Ekran karartmayı kapatma** (önceki raporda ⚠ kalmıştı, artık doğrulandı): `sudo raspi-config` → `2 Display Options > D2 Screen Blanking` → *No*; ya da *Control Centre > Display* anahtarı [T20]. Metin konsolu için `cmdline.txt`'ye `consoleblank=0` [T20]. Varsayılan karartma süresi 600 sn [T20].
- **Ekran klavyesi:** Raspberry Pi OS'ta Squeekboard var; yazı alanı algılanınca kendiliğinden açılır; *Control Centre > Display* veya `raspi-config` Display bölümünden ayarlanır [T1]. Öneri: okul no ve PIN için HTML içinde kendi sayı tuş takımınızı yapın, `inputmode="none"` ile sistem klavyesinin açılmasını engelleyin; açılırsa raspi-config'ten kapatın (⚠ `inputmode` davranışı Squeekboard ile test edilmedi).
- Açılışta ekranda görüntünün gelmesi bir dakika kadar sürebilir [T1] — kiosk açılış süresini buna göre değerlendirin.
- Kiosk modu ve `labwc` autostart: önceki rapor §7.2 [S41].

### 1.5 Bezel (ön çerçeve) tasarımı için ölçüler (7")

| Ölçü | Değer | Kaynak |
|---|---|---|
| Dış ölçü (unit size) | 120.2 × 189.3 mm (doküman tablosunda 120 × 189.5 mm) | [T3][T1] |
| Kalınlık (derinlik) | 15 mm | [T1] |
| Görüş alanı (viewing area) | 88 × 155.5 mm | [T1] |
| Aktif alan | 86.9 × 154.6 mm | [T3] |
| Yüzey | Anti-glare; "ekran yüzeyi kırılgandır, parçalanabilir" | [T3] |

- Montaj delik konumları dokümanda **yazmıyor** [T1] → **STEP dosyasını** (`RP-009154-DD-3-raspberry-pi-touch-display-2-step-7inch.zip`) CAD'e alıp deliği oradan ölçün [T4].
- ⚠ tasarım önerisi: Bezel penceresi görüş alanından her yönde ~0.5–1 mm büyük; camı önden değil **arkadan** destekleyen bir oturma basamağı; ekran camına baskı yapmayan, kenardan tutan klipsler. Öğrencilerin bastırdığı yüzey olduğundan ekranın arkasında boşluk bırakmayın (camı arkadan destekleyin).
- Güvenlik: Orijinal Touch Display dokümanı, devre kartının çalışırken erişilemez olacağı bir kasaya monte edilmesini şart koşuyor [T5] — aynı ilkeyi TD2 için de uygulayın.

---

## 2. Resmi CAD / mekanik dosyalar

| Parça | Dosya | Önemli ölçüler | Kaynak |
|---|---|---|---|
| **Raspberry Pi 5** | Mekanik çizim PDF + **STEP** (grafikli büyük / grafiksiz küçük) | Kart 85 × 56 mm; montaj delikleri Ø2.7 mm, aralık **58 × 49 mm**, kenardan 3.5 mm | [T9] |
| **Touch Display 2 – 7"** | **STEP** (zip) + ürün broşürü | §1.5 | [T4][T3] |
| **Camera Module 3** | Ürün broşüründe ölçü çizimi (STEP yok) | Kart 25 × 23.862 mm; delikler Ø2.2 mm; yükseklik 11.5 mm (Wide 12.4 mm); "PCB ve montaj delikleri Camera Module 2 ile aynı", Z yüksekliği birkaç mm fazla | [T10][T11] |
| **Active Cooler** | Mekanik çizim PDF + broşür | Çizimde 63.5 × 42.5 mm taban ve 13.7 mm ölçüsü görünüyor | [T12] |
| Orijinal Touch Display | PDF çizim RP-008246-DS | 192.96 × 110.76 mm | [T5] |
| Standart kamera kablosu 200 mm | Referans çizim PDF | — | [T10]* |

\* Camera Module 3 PIP kategorisinde `standard-camera-cable-200mm-reference-drawing.pdf` listeleniyor [T10-kategori].

- ⚠ DOĞRULANMADI (çizimden metin olarak okundu): Camera Module 3 delik merkezleri arası yatayda 21 mm (25 − 2 × 2.0), dikeyde 12.5 mm; lensin kart üzerindeki konumu ve Active Cooler'ın 13.7 mm'lik ölçüsünün yükseklik olduğu. CAD'de modellemeden önce PDF çizimi açıp kumpasla gerçek parçayı ölçün.
- Pi 5'i ekranın arkasına değil kasanın tabanına koyacaksanız: M2.5 vida + ısıyla gömülen M2.5 somun (heat-set insert) ⚠ tasarım önerisi.
- Active Cooler yüksekliği + varsa M.2 HAT+ (Active Cooler'ın altına sığacağı ara parçalarla geliyor [T49]) → Pi bölmesinin iç yüksekliğini STEP + çizimden hesaplayın.

### 2.1 Ücretsiz CAD araçları (kısa)

| Araç | STEP içe aktarma | Not |
|---|---|---|
| **Onshape** ✅ | Var ⚠ (Onshape belgesinde bu çalışmada doğrulanmadı) | Tarayıcıda çalışır, kurulum yok; eğitim için "ücretsiz başlayın" [T52]. Ekip aynı modeli birlikte düzenleyebilir. |
| **FreeCAD** | Var ⚠ (wiki erişimi engellendi) | Açık kaynak, çevrimdışı. Öğrenme eğrisi daha dik. |
| Fusion (Autodesk) | Var ⚠ | Eğitim lisansı ⚠ DOĞRULANMADI (Autodesk sayfası 403 verdi). |
| OpenSCAD | **Yok** — yalnızca STL, OFF, 3MF, DXF, SVG (+ geliştirme sürümünde OBJ) [T51] | Kodla parametrik kutu için iyi; ama Pi/ekran STEP'ini içe alamaz. |

**Öneri:** Onshape veya FreeCAD'de Pi 5 + TD2 STEP'lerini **referans gövde** olarak içe alın, kasayı bunların etrafına çizin, STL/3MF olarak Zaxe dilimleyicisine verin. ⚠ Zaxe dilimleyicisinin (xDesktop) kabul ettiği formatlar bu çalışmada doğrulanmadı.

---

## 3. Ray (oluk), boyut kapısı ve servo kapak

### 3.1 Pil ölçüleri (üretici datasheet'leri)

| Tip (IEC) | Çap / en × boy | Yükseklik | Kütle (tipik) | Kaynak |
|---|---|---|---|---|
| AA (LR6) | Ø 13.5–14.5 mm | 49.5–50.5 mm | 23.0 g | Energizer E91 [T29] |
| AAA (LR03) | Ø 9.5–10.5 mm | 43.3–44.5 mm | 11.5 g | Energizer EN92 [T30] |
| C (LR14) | Ø 24.9–26.2 mm | 48.5–50.0 mm | 66 g | Energizer E93 [T31] |
| D (LR20) | Ø 32.3–34.2 mm | 59.5–61.5 mm | 139 g | Energizer E95 [T32] |
| 9V (6LR61) | 24.5–26.5 × 15.5–17.5 mm | 46.4–48.5 mm (uç dahil) | 45 g | Energizer 522 [T33] |
| CR2032 | Ø ≈ 20.0 mm (alt sınır 19.7–19.8) | ≤ 3.2 mm | — | ⚠ DOĞRULANMADI: Energizer resmi PDF'si indirilemedi; değerler Energizer sayfalarının dağıtıcı kopyalarından/arama özetinden [T34] |
| 18650 (Li-ion) | Ø ≤ 18.5 mm (kılıf dahil) | ≤ 65.3 mm | — | Panasonic NCR-18650BD [T35]; korumalı (protected) hücreler daha uzun olabilir ⚠ |

Ölçü aralıkları IEC ölçü toleranslarıdır ("Industry Standard Dimensions" [T29]–[T33]); IEC 60086 standardının kendisi ücretli olduğundan doğrudan incelenmedi.

### 3.2 Ağız / boyut kapısı (size gate)

- **Önce karar:** Hangi tipler kabul edilecek? (Önceki rapor açık soru #3.) Aşağıdaki öneri "AA, AAA, C, D, 9V, düğme pil" içindir.
- ⚠ tasarım önerisi:
  - **Dairesel ağız Ø 36 mm** (D'nin 34.2 mm üst sınırı + ~2 mm pay). 9V'un köşegeni √(26.5² + 17.5²) ≈ 31.8 mm → geçer. Telefon/laptop bataryası, büyük paketler geçmez.
  - **Uzunluk sınırı:** Ağız sonrası oluğa **dirsek** (L-dönüş) koyun; 65–70 mm'den uzun nesneler dönemez, ağızda kalır. 18650 (≤ 65.3 mm) sınırda; Li-ion kabul edilmeyecekse ve kamera/AI de reddedecekse sorun değil, ama fiziksel olarak da engellemek isteniyorsa dirsek ölçüsü 62–63 mm'ye çekilebilir (D pil 61.5 mm'ye kadar [T32] — çok dar pay, test edin).
  - El girmesine karşı ağız arkasında kıvrım (önceki rapor §4.3).
- Düğme pil (CR2032, 3.2 mm kalınlık) Ø 36 mm ağızdan rahat geçer ama oluk tabanında **dik dönerek** sıkışabilir veya break-beam'i tam kesmeyebilir → düğme piller için ayrı küçük bir yuva (örn. 22 × 5 mm yarık) düşünün ⚠ tasarım önerisi.

### 3.3 Oluk eğimi ve genişliği

- ⚠ DOĞRULANMADI (birincil kaynak yok, temel fizik): Bir cisim, eğim açısı θ için tan θ > μ<sub>s</sub> (statik sürtünme katsayısı) ise kayar. Baskılı PLA/PETG yüzeyde alkalin pil çeliği için μ ölçülmedi → **30–45° arası** başlayın, katman çizgileri akış yönünde olacak şekilde basın, gerekirse yüzeyi zımparalayın. Silindirik piller yuvarlanarak hızlanır → kamera haznesine girmeden önce **yavaşlatıcı** (düz kısım veya hafif yukarı kıvrım) koyun ki pil kamera altında dursun.
- Genişlik: Pilin oluğa **yatay** girmesi isteniyorsa genişlik ≥ en uzun pil (D ≈ 61.5 mm) + pay; dar oluk (≈ 36 mm) pili uzunlamasına gönderir ve kameraya hep aynı yönde gelmesini sağlar (sınıflandırmayı kolaylaştırır) ⚠ tasarım önerisi.
- Kamera haznesinin tabanı: önceki rapor §8.2 (mat, tek renk).

### 3.4 Servo seçimi

| | SG90 | **MG90S** ✅ |
|---|---|---|
| Tork (stall) | 1.8 kg·cm @ 4.8 V | 1.8 kg·cm @ 4.8 V; 2.2 kg·cm @ 6.6 V |
| Hız | 0.1 s/60° @ 4.8 V | 0.10 s/60° @ 4.8 V |
| Dişli | POM (plastik) | Alüminyum 6061-T6 ("metal servo") |
| Kütle / ölçü | 9 g; 23 × 12.2 × 29 mm | 13.4 g; 22.8 × 12.2 × 28.5 mm |
| Ölü bant | 1 µs | 1 µs |
| Sıcaklık | 0–55 °C | 0–55 °C |
| Kaynak | [T27] | [T28] |

- Yük kontrolü: D pil 139 g [T32]; menteşeden 20 mm'deki kapakta ≈ 0.139 kg × 2 cm ≈ **0.28 kg·cm** → MG90S'in 1.8 kg·cm'sinin altında. Kapak kütlesi ve sürtünme eklenince yine rahat ⚠ (hesap; kapak kendi ağırlığını da ekleyin).
- Metal dişli öneri gerekçesi: kapak sıkışınca plastik dişli kırılabilir ⚠ DOĞRULANMADI (genel tecrübe).
- **Akım:** TowerPro sayfaları **stall akımını vermiyor** [T27][T28] → ⚠ DOĞRULANMADI: mikro servolar için yaygın tahmin ~0.5–0.7 A tepe; bütçede servo başına **1 A** ayırın.
- Pil ezilmemeli (önceki rapor §8.3): kapak "devirme/kaydırma" yapsın, pil ile kapak arasında sıkışma noktası olmasın.

### 3.5 Servoyu Pi 5'ten sürme

| Yöntem | Nasıl | Artı / eksi |
|---|---|---|
| gpiozero `AngularServo` (lgpio, yazılım PWM) | `AngularServo(12, min_pulse_width=0.0005, max_pulse_width=0.0025)` | En kolay. Ama lgpio'da servo darbeleri "yazılımla zamanlanır"; lgpio yazarı: "zamanlama titremesi servonun kıpırdamasına yol açar", "yalnızca test için kullanırım"; aşırı ısınma/erken aşınma uyarısı [T23]. |
| ↳ titreme azaltma | Kapağı hareket ettir, ~0.5 s bekle, `servo.detach()` | `detach()` = `value=None`, "kontrol sinyali gönderilmez", servo konumunu korur ama elle oynatılabilir [T24]. Kapak yerçekimiyle açılmıyorsa yeterli olabilir ⚠ test edin. |
| **Donanım PWM (RP1)** ✅ | `/boot/firmware/config.txt`: `dtoverlay=pwm-2chan,pin=12,func=4,pin2=13,func2=4` → Python'da `rpi-hardware-pwm` (Pi 5'te kanal 0 = GPIO12, 1 = GPIO13; 2/3 = GPIO18/19) | RP1'de PWM0 kanalları GPIO12/13 (fonksiyon 0) ve 18/19'da [T22]; overlay sözdizimi [T21][T25]. Titreşimsiz. ⚠ `chip=` numarası çekirdek sürümüne göre değişebilir: `ls /sys/class/pwm/` ile kontrol edin. |
| `pwm-pio` overlay | `dtoverlay=pwm-pio,gpio=<0-27>` | "Pi 5 only"; 0–27 arası herhangi bir GPIO; en fazla 4 kanal [T21]. sysfs PWM olarak görünmesi beklenir ⚠ test edilmedi. |
| **PCA9685** I²C kartı | I²C (GPIO2/3) | 16 kanal, 12 bit, 24–1526 Hz, 2.3–5.5 V besleme, çıkışlar 5.5 V toleranslı [T26]. Birden çok servo/LED kanalı gerekiyorsa en temiz yol. Ek kart + kütüphane. |

**Öneri:** Tek servo için **GPIO12 + donanım PWM** (50 Hz, 0.5–2.5 ms darbe; lgpio'nun servo aralığı da 500–2500 µs [T23]). Prototipte gpiozero ile başlayıp titreme görülürse donanım PWM'e geçin.

- **Besleme:** Servo + (ve) Pi aynı 5 V hattan beslenirse servo akım darbesi Pi'yi 4.63 V altına düşürebilir; Pi bu durumu algılayıp kısma yapar [T13][T44]. → Servoyu **ayrı 5 V kaynaktan** besleyin, **GND'leri ortak** bağlayın (sinyal referansı için şart). Servo besleme hattına 470–1000 µF elektrolitik kondansatör ⚠ tasarım önerisi.
- Servo sinyal girişi 3.3 V seviyesini genelde kabul eder ⚠ DOĞRULANMADI (TowerPro sinyal eşiği yayınlamıyor); kabul etmezse 74AHCT125 gibi bir seviye yükseltici kullanın.

---

## 4. Kamera haznesi aydınlatması (LED)

### 4.1 Işık geometrisi

- Keyence: kubbe (dome) aydınlatma "parlak, pürüzlü veya kavisli yüzeyler için mükemmel, ama etkili olması için hedefe yakın olmalı"; çok açıdan gelen düzgün ışıkla parlamayı önler [T40]. Halka ve bar ışıklar "montaj mesafesi ayarlanarak çeşitli amaçlarla" kullanılır [T40].
- Pillerin metal gövdesi ve parlak etiketi → noktasal LED **sıcak nokta/yansıma** yapar. ⚠ tasarım önerisi (Keyence ilkesinden türetildi):
  - **Mini kubbe:** Hazne tavanını beyaz, mat iç yüzeyli yarım küre/tonoz olarak basın; LED şeridi kubbenin **alt kenarına**, yukarı (kubbeye) bakacak şekilde yerleştirin → pil yalnızca kubbeden sekip gelen dağınık ışığı görür. Kamera kubbenin tepesindeki delikten bakar.
  - Alternatif: LED halka + önünde opal/yarı saydam difüzör (ince beyaz PETG/PLA 0.6–1 mm baskı ya da opal akrilik).
  - Kubbe iç çapı ≈ nesneden %50 büyük kuralı bir üretici notunda geçiyor ⚠ DOĞRULANMADI (Edmund Optics sayfası 403 verdi, yalnızca arama özetinden).
- **Renk:** Renkli kamera ile beyaz ışık olağan başlangıç [T40]. Renk sıcaklığı (4000–6500 K) kritik değil; **sabit** olması kritik: beyaz dengesini `AwbEnable=False` + sabit `ColourGains` ile kilitleyin [T39]. Yüksek CRI şart değil ⚠ (kaynak yok).

### 4.2 PWM titremesi ve rolling shutter

- Camera Module 3 (IMX708) **rolling shutter** sensör: Raspberry Pi'nin GS kamera dışındaki modülleri görüntüyü "satır satır tarar" [T38].
- ⚠ DOĞRULANMADI (ilke olarak bilinen, birincil kaynakta LED için yazılı değil): LED'i PWM ile kısarsanız, satırlar farklı anlarda pozlandığı için görüntüde **yatay bantlar** oluşabilir. Picamera2'nin `AeFlickerMode`/`AeFlickerPeriod` kontrolü şebeke ışığı titremesi için tasarlanmış [T39].
- **Öneri:** LED'leri **kısmadan, tam açık** (DC) sürün; parlaklığı direnç/LED sayısı/difüzör ile ayarlayın. MOSFET yalnızca açma-kapama yapsın (yakalama öncesi aç, ~100 ms otursun, kareleri al, kapat). Pozlamayı ve kazancı elle sabitleyin [S4]. Kısma şartsa PWM frekansını çok yüksek tutun ve bantlanmayı test edin.

### 4.3 LED'i GPIO'dan anahtarlama

- **Sınır:** Tek GPIO "16 mA'e kadar", tüm GPIO'lar toplam **50 mA** [T13][T15]. RP1'de sürücü ayarı nominal değerin birkaç katı akım verebilir — yani pin akımı sınırlamaz, **siz sınırlamalısınız** [T15]. LED şerit ⇒ mutlaka transistör/MOSFET.
- **Mantık seviyeli N-MOSFET (low-side):** AO3400A: 30 V, 5.7 A, R<sub>DS(on)</sub> < 48 mΩ @ V<sub>GS</sub>=2.5 V, < 32 mΩ @ 4.5 V; SOT-23 kılıf [T42] → 3.3 V GPIO ile tam açılır. SOT-23 lehimlemesi zorsa hazır "breakout" kart veya hazır MOSFET modülü kullanın; **modüldeki MOSFET'in 3.3 V'ta tam açıldığını datasheet'ten kontrol edin** (V<sub>GS(th)</sub> değil, düşük V<sub>GS</sub>'deki R<sub>DS(on)</sub> önemlidir).
- Bağlantı (⚠ standart uygulama, tasarım önerisi):

```
 +5V (yardımcı kaynak) ──► LED şerit (+)
 LED şerit (−) ─────────► MOSFET Drain
 MOSFET Source ─────────► GND (ortak)
 GPIO23 ──[100 Ω]──────► MOSFET Gate
 Gate ──[100 kΩ]───────► GND   (açılışta LED'in kendiliğinden yanmaması için pull-down)
```

- 5 V LED şerit kullanın (12 V şerit ayrı 12 V kaynak ister). Akımı **ölçün** (multimetre) ve yardımcı kaynağın bütçesine ekleyin (§6).
- Yazılım: gpiozero `DigitalOutputDevice(23)` veya `LED(23)` (açma-kapama); `PWMLED` kullanmayın (bkz. §4.2).

---

## 5. IR sensör

### 5.1 Break-beam mi, reflektif mi?

| | **IR break-beam** (Adafruit 3 mm #2167 / 5 mm #2168) ✅ | Reflektif (Vishay TCRT5000; FC-51 benzeri modüller) |
|---|---|---|
| Prensip | Verici ↔ alıcı karşılıklı; nesne ışını keser | Verici + fototransistör aynı yönde; yansıyan ışığı algılar |
| Menzil | ~25 cm (3 mm), ~50 cm (5 mm) [T36] | En iyi **2.5 mm**; > %20 sinyal için 0.2–15 mm [T37] |
| Tepki | < 2 ms [T36] | Fototransistör; modül karşılaştırıcı (LM393 vb.) ⚠ |
| Çıkış | Açık kollektör, 100 mA sink; pull-up gerekli [T36] | Modüle göre ⚠ |
| Besleme | 3.3–5.5 V; verici 10 mA @ 3.3 V, 20 mA @ 5 V [T36] | Emitter 950 nm, gün ışığı engelleyici filtre [T37] |
| Işın açısı | 10° [T36] | — |
| Düşen pil için | **Uygun**: oluğun karşılıklı duvarlarına gömülür, rengi/yüzeyi önemsiz | Zayıf: pilin sensöre birkaç mm'ye kadar yaklaşması gerekir; parlak metal/koyu etiket farklı yansır |

FC-51 gibi modüllerin üretici datasheet'i bulunamadı ⚠ DOĞRULANMADI.

**Karar:** Break-beam (önceki rapordaki öneriyi destekliyor [S30]). 3 mm sürüm yeterli; oluk genişliği birkaç cm.

### 5.2 Küçük ve hızlı pil sorunu

- ⚠ hesap (fizik, kaynak yok): 10 cm serbest düşüşte hız ≈ √(2·9.81·0.1) ≈ 1.4 m/s. 3.2 mm kalınlığındaki düğme pil ışını ≈ 2.3 ms keser — Adafruit'in < 2 ms tepki süresine [T36] çok yakın, **kaçırılabilir**. AAA (Ø ~10 mm) ≈ 7 ms.
- Ayrıca 3 mm LED'in ışını düğme pilden geniş olabilir; ışın tam kesilmeyebilir ⚠.
- **Öneri:** Sensörleri pilin **serbest düştüğü yere değil**, eğimli oluk üzerinde **yavaş kaydığı / durduğu** yere koyun (kamera haznesinin girişi, kapak önü). Işını oluk tabanının 2–3 mm üstünden geçirin ki yatık düğme pil de kessin. Gerekirse iki ışın (üst üste) ⚠ tasarım önerisi.
- Yazılım: gpiozero `DigitalInputDevice(17, pull_up=True)` + `when_activated` olayları [S26]; ⚠ lgpio'nun ms altı darbeleri kaçırıp kaçırmadığı bu çalışmada ölçülmedi → düğme pil ile deneyin.

### 5.3 Gerilim seviyeleri (kritik)

- Pi GPIO 3.3 V, **5 V toleranslı değil**; 5 V vermek SoC'ye kalıcı zarar verebilir [T15].
- Adafruit sayfası pull-up için "beyaz kablo ile **kırmızı** kablo arasına 10 kΩ" diyor [T36]. Alıcıyı 5 V ile beslerseniz bu 10 kΩ GPIO'ya 5 V taşır → **yapmayın**. Doğru bağlantı:
  - Verici (emitter): 5 V (daha uzun menzil [T36]) veya 3.3 V.
  - Alıcı: kırmızı → **3.3 V** (pin 1/17) *veya* 5 V; beyaz (çıkış) → GPIO; pull-up **yalnızca 3.3 V'a** (Pi'nin dahili pull-up'ı ya da 10 kΩ → 3.3 V). Açık kollektör çıkış hiçbir zaman kendi başına 5 V vermez; tehlike yalnızca pull-up'ın 5 V'a bağlanmasıdır.
- Uzun kablolarda gürültüye karşı GPIO girişine seri 1 kΩ ve 100 nF ⚠ tasarım önerisi.

### 5.4 Girişim (LED ve kamera)

- Camera Module 3 **standart** sürümünde IR-cut filtre tümleşik; **NoIR** sürümünde yok [T10] → standart sürümü alın; break-beam'in IR'si görüntüye girmez. NoIR alınırsa break-beam ışığı ve kırmızımsı renk sapması görülebilir ⚠.
- ⚠ DOĞRULANMADI: Beyaz LED'lerin yakın-IR yayımı düşük kabul edilir; Adafruit alıcısının modülasyonlu olup olmadığı ve güneş ışığı duyarlılığı sayfada yok [T36]. Kasa kapalı ve içi karanlık olduğundan risk düşük; yine de LED açıkken ve kapalıyken ışın durumunu test edin.

---

## 6. Güç bütçesi

### 6.1 Pi 5 güç gereksinimleri

- Önerilen: **27 W USB-C** adaptör; 5.1 V / 5.0 A (25.5 W), ek PD profilleri 9 V/3 A, 12 V/2.25 A, 15 V/1.8 A [T18]. Pi yalnızca 5 V profilleri ister; PPS desteklenmez [T19][T13].
- Pi 5, 5 A kaynakta aşağı akış USB cihazlarına **1.6 A**, diğer kaynaklarda **600 mA** verir [T13]. Kontrol: `vcgencmd get_config usb_max_current_enable` [T13]. `usb_max_current_enable=1` (config.txt) yüksek sınırı zorlar [T17]; EEPROM'da `PSU_MAX_CURRENT=5000` PD müzakeresini atlayıp 5 A varsayar [T17]. ⚠ Bu ayarlar kaynağınız gerçekten 5 A veremiyorsa düşük gerilime ve SD bozulmasına yol açabilir [T13] — resmi adaptörü kullanın.
- Düşük gerilim algılama: 4.63 V (±%5) altı çekirdek günlüğüne yazılır; "düşük kaliteli güç kaynakları depolamayı bozabilir" [T13]. Kontrol: `vcgencmd get_throttled` [T44], `vcgencmd pmic_read_adc` (EXT5V_V) [T13].

### 6.2 Tahmini bütçe

| Tüketici | Hat | Değer | Kaynak |
|---|---|---|---|
| Pi 5 kartı | Pi | 4–5 W (minimum), yükte "10 W'ın üstüne" çıkabilir | [T44] |
| Touch Display 2 – 7" | Pi 5 V pini (GPIO) | 2.4 W | [T3] |
| Camera Module | Pi (CSI) | 250 mA tipik | [T13] |
| Active Cooler | Pi fan konnektörü | ⚠ yayınlanmamış; resmi kasa fanı 60 mA @ 5 V; fan konnektörü USB ile aynı akım sınırından çeker | [T12][T13] |
| 2–3 × IR break-beam vericisi | Pi 5 V veya yardımcı | 20 mA @ 5 V her biri | [T36] |
| Buzzer (aktif) | Yardımcı / Pi 5 V | ⚠ ~30 mA (modele göre) | — |
| **Servo (MG90S)** | **Yardımcı 5 V** | ⚠ tepe ~1 A ayırın | [T28] akım vermiyor |
| **LED şerit** | **Yardımcı 5 V** | Ölçün; ⚠ küçük difüzörlü hazne için 0.3–1 A tahmini | — |

- **Pi hattı toplamı (tahmin):** ≈ 10 W (Pi yükte) + 2.4 W (ekran) + ~1.3 W (kamera) + ~0.3 W (fan) + ~0.3 W (sensörler) ≈ **14–15 W** → 25.5 W'lık resmi adaptörün içinde. ⚠ hesap; gerçek değeri USB-C ölçer ile ölçün.
- ⚠ DOĞRULANMADI: GPIO 5 V pinlerinden çekilen akımın (ekran) USB 1.6 A/600 mA sınırına dahil olup olmadığı birincil kaynakta açık değil; dokümanda fan konnektörünün USB sınırından çektiği yazıyor [T13]. Resmi 5 A adaptörle sorun beklenmez.
- **Yardımcı hat:** Servo + LED için **ayrı 5 V 3 A (15 W) adaptör** veya 12 V adaptör + 5 V buck dönüştürücü ⚠ tasarım önerisi. Gerekçe: servo akım darbeleri Pi'yi 4.63 V altına çekip kısma/bozulma riski yaratmasın [T13].
  - **GND'ler ortak** (Pi GND ↔ yardımcı GND) — aksi halde GPIO sinyali referanssız kalır.
  - Yardımcı kaynaktan Pi'nin 5 V pinine **besleme vermeyin** (geri besleme, koruma devresini atlar — USB hub için verilen benzer uyarı [T13]).
  - Yardımcı hatta sigorta (örn. 2 A, cam sigorta veya PTC) ⚠ tasarım önerisi.
- Kasada tek fiş istenirse: 2 çıkışlı tek bir adaptör yerine iki ayrı adaptör + priz şerit daha basit; resmi adaptör Pi'ye ayrılsın ⚠.

---

## 7. Isı, kasa havalandırması ve filament

### 7.1 Pi 5 ısıl davranışı

- Kısma sınırı: 80 °C yumuşak, 85 °C sert [T44] (Pi 5 için 85 °C [T43]). Ek soğutma gereken durumlar arasında "**hava geçirmez kasalar**" ve "yüksek, sürekli iş yükleri" sayılıyor [T43]. Ürün broşürü: "kasa içinde kullanılıyorsa kasa örtülmemeli", iyi havalandırılmış ortam [T8]. Çalışma sıcaklığı 0–70 °C [T8].
- Tipik sıcaklıklar: soğutmasız yükte 80–85 °C, soğutucu (heatsink) 70–75 °C, fan 55–65 °C [T44]. Örnek: Pi 5 + Active Cooler + M.2 HAT+ (kapak açık) 120 s stres testinde maks. 71.4 °C, kısma yok; soğutmasız Pi 5 30 s'de 83.4 °C ve kısma [T44].
- **Active Cooler:** PWM + takometreli üfleyici (blower) fan, maks. 8000 rpm, 1.09 CFM; yaylı itme pimleriyle takılır; **söküldükten sonra pimler ve termal pedler bozulur** → bir kez takın [T12]. Fan eğrisi firmware'de otomatik ⚠ (eşikler broşürde yok).

### 7.2 Kapalı baskı kutuda havalandırma (⚠ tasarım önerileri)

- Elektronik bölmesini pil bölmesinden ayırın (önceki rapor §8.3).
- **Alttan giriş, üstten çıkış** ızgaraları (sıcak hava yükselir); giriş ızgarası Active Cooler fanının emiş tarafına yakın, Active Cooler'ın üfleme çıkışının önünü 10 mm boş bırakın.
- Izgara delikleri ≤ 3–4 mm veya labirent yapı (parmak/kalem sokulmasın; ekran ve Pi kartı "çalışma sırasında erişilemez" olmalı [T5]).
- Ekran arkası da ısınır (2.4 W [T3]); Pi'yi ekranın arkasına doğrudan monte ediyorsanız ikisi arasında hava yolu bırakın.
- Doğrulama: `vcgencmd measure_temp` [T43] ve `vcgencmd get_throttled` [T44] ile 1 gün sürekli çalışmada sıcaklık kaydı alın (önceki rapor Faz 6).

### 7.3 Filament seçimi

Zaxe kendi filamentleri: **ABS, PLA, PETG, FLEX** (+ BASF malzemeleri) — sayfada sıcaklık/TDS verisi **yok** [T46]. Zaxe X3 kılavuzu PLA, FLEX, PETG, ABS ve ASA baskısından bahsediyor (ABS/ASA'da HEPA filtre kapalı) [T47]. Zaxe TDS'si olmadığından referans olarak Prusament TDS değerleri (ISO 75):

| Malzeme | HDT @ 0.45 MPa | Bu projede |
|---|---|---|
| PLA | 55 °C [T45] | Dış panel, pil kutusu, oluk, bezel — **güneş/ısı kaynağından uzak** iç mekânda yeterli |
| **PETG** | 68 °C [T45] | **Elektronik bölmesi, Pi/kamera/LED montajları, servo braketi** ✅ |
| ASA | 93 °C (86 °C @ 1.80 MPa) [T45] | Güneş alan/ısıl yükü yüksek yer; kapalı kabinli yazıcı ve havalandırma ister (X3'te HEPA kapalı [T47]) |
| ABS | Zaxe TDS yok ⚠ | ASA'ya benzer kullanım; koku/çekme sorunu ⚠ |

- Not: Farklı markaların HDT değerleri farklıdır; Zaxe filamenti için değer ⚠ DOĞRULANMADI.
- Kubbe/difüzör için beyaz PLA/PETG ince duvar; LED'e değmesin.
- Yangın: PLA/PETG yanıcı; pil bölmesi önceki rapor §8.3 kurallarına uysun. Alev geciktirici (V-0) filament seçeneği ⚠ (Prusament PETG V0 TDS'si arama sonucunda görüldü, doğrudan incelenmedi).

---

## 8. Diğer eksikler

### 8.1 RTC + pil (offline doğru zaman damgası)

- Pi 5'te RTC tümleşik; J5 (BAT) konnektöründen pille beslenir; konnektör USB-C güç girişinin sağında [T14]. Pil yokken de RTC çalışır ama güç kesilince zamanı kaybeder [T14].
- Resmi pil: şarjlı **lityum-mangan (ML2020)**, hazır 2 pinli JST-SH fiş ve yapışkan ped [T14][T50]. **Şarjsız lityum (örn. CR2032) önerilmez**, **Li-ion asla** [T14]. Kapalıyken çekiş tek haneli µA → aylarca saklama [T14].
- Şarj varsayılan **kapalı**; açmak için `config.txt`: `dtparam=rtc_bbat_vchg=3000000` + yeniden başlat; `grep . /sys/class/rtc/rtc0/charging_voltage*` ile kontrol [T14].
- Offline ilk kurulum: `sudo timedatectl set-time "2026-11-25 10:00:00"` — "RTC zamanını da buna göre günceller" [T54]. Açılışta saat RTC'den gelir (`dmesg`'te `rpi-rtc ... setting system clock`) [T14]. Yönetici panelinde "saat ayarla" ekranı olsun (dönem başında kontrol).
- Bonus: RTC uyandırma alarmı ile gece kapanıp sabah açılma mümkün (`/sys/class/rtc/rtc0/wakealarm`, `POWER_OFF_ON_HALT=1`) [T14].

### 8.2 Kutu dolu algılama

- ⚠ tasarım önerileri:
  1. **Yazılım sayacı:** Kabul edilen pil sayısı zaten `deposits` tablosunda (önceki rapor §6.1). Boşaltmada sıfırlanan "kutu sayacı" + eşik (örn. kutu hacmi / ortalama pil hacmi × 0.7). Pil hacimleri: C 27 cm³, D 56 cm³, 9V 21 cm³ [T31][T32][T33].
  2. **Fiziksel:** Kutunun dolum sınırının biraz altına **ikinci bir break-beam** (aynı Adafruit sensörü [T36]); ışın sürekli kesik kalırsa "dolu" → kabul durur, ekranda "Kutu dolu, görevliye haber verin".
  3. Mesafe sensörü (ToF, örn. VL53L0X, I²C) — ⚠ DOĞRULANMADI (ST sayfası zaman aşımına uğradı).
- Pil haznesinin hep yaklaşık aynı yere yığılmasını sağlayan bir huni ağzı, ışının anlamlı olması için önemli.

### 8.3 Kullanıcı geri bildirimi (ses)

- Pi 5'te 3.5 mm ses çıkışı yok ⚠ DOĞRULANMADI (ürün broşüründeki özellik listesinde yer almıyor [T8]; ses dokümanı jak'ı "varsa" diye anıyor [T20]). Touch Display 2'de hoparlör yok [T3].
- Seçenekler:
  - **Aktif buzzer** (5 V) + NPN transistör/MOSFET (GPIO24): bip sesleri; gpiozero `Buzzer` [S27]. Pasif buzzer + `TonalBuzzer` ile basit melodiler [S27] (⚠ yazılım PWM ile ton kalitesi test edilmedi).
  - USB hoparlör: kayıtlı Türkçe sesli yönlendirme ("Pili atın", "Teşekkürler, +1 puan") — USB akım bütçesine dahil [T13].
  - I²S DAC/amplifikatör: GPIO18/19/21'i kullanır → donanım PWM'i GPIO12/13'te tutmak bu yüzden de doğru (RP1 PWM0 alternatif olarak 18/19'da da var [T22]) ⚠.
- Görsel geri bildirim zaten ekranda; ses ek motivasyon.

### 8.4 Kablolama ve konnektörler (⚠ tasarım önerileri)

- Pi GPIO başlığına doğrudan lehim yapmayın; **40 pinli dişi IDC kablo veya GPIO terminal blok HAT'i** kullanın (sökülebilir bakım).
- Sensör/servo/LED kabloları için **JST-XH (2.54 mm)** veya JST-PH konnektörler: kilitli, ters takılmaz. Dupont jumper'lar prototipte iyi, ama titreşimde gevşer.
- 5 V yardımcı hat dağıtımı için **vidalı terminal blok** veya WAGO tipi yaylı klemens; GND yıldız noktası.
- Kablo renk kodu: kırmızı 5 V, turuncu 3.3 V, siyah GND, diğerleri sinyal; her konnektöre etiket.
- Kasa içinde kablo kanalları ve FFC kabloları için kıvrım yarıçapı ("şerit kabloyu katlamayın veya zorlamayın" [T3]).
- Pi 5'in **J2** pedlerine harici bir "normalde açık" buton bağlanarak kasa dışından güç butonu eklenebilir [T16] — öğretmenin güvenli kapatma yapabilmesi için faydalı.

### 8.5 Bakım / acil erişim kapağı (⚠ tasarım önerileri)

- **Pil kutusu kapağı:** kilitli (anahtarlı dolap kilidi) ön kapak; kutu çekmece gibi çıkarılabilir.
- **Elektronik kapağı:** ayrı, vidalı (öğrenciler açamasın); arka tarafta.
- Kapak anahtarı (mikro switch veya reed + mıknatıs) → GPIO25: kapak açıkken servo/LED pasif, ekranda "Bakım modu", sayaç sıfırlama yalnızca yönetici PIN'i ile.
- Sıkışma durumu için oluğa elle erişim: kamera haznesinin üst kapağı 2 vida ile açılsın.

### 8.6 SD kart mı, NVMe mi?

- SD kartların yazma döngüsü sınırlı; aşınma dengelemeye rağmen "aylar ile yıllar" arasında arızalanabilir; arıza genelde rastgele dosya bozulması olarak görünür [T48]. Ani güç kesintisi de bozulma nedeni; çözümler arasında UPS ve düzenli kart değişimi [T48].
- Raspberry Pi'nin önerileri: ext4 günlüklemesi, `commit=` aralığı ayarı, journald'u RAM'de tutma (`Storage=volatile`) gibi yazma azaltma yöntemleri [T48].
- **NVMe:** M.2 HAT+ 2230/2242 SSD destekler, M.2 cihazına 3 A'e kadar besleme, **16 mm GPIO yükseltme başlığı** dahil, Active Cooler altına sığar [T49]; NVMe'den açılış desteklenir [T49]. M.2 HAT+ **Compact** ise Active Cooler'la birlikte kullanılamaz ve GPIO başlığı içermez [T49].
- **SQLite tarafı:** WAL + `synchronous=NORMAL` tutarlıdır ama "güç kaybında son işlem geri alınabilir"; `synchronous=FULL` WAL modunda **ACID (dayanıklı)** [T53]. Puan kaydı için `PRAGMA synchronous=FULL;` kullanın (WAL ayarları önceki rapor §6.1).
- **Öneri:** Prototipte kaliteli SD kart + günlük yedek (önceki rapor §6.2). Kalıcı kurulumda **M.2 HAT+ + küçük NVMe SSD** (GPIO başlığı yükseltilmiş olarak erişilebilir kalır) ⚠ maliyete göre. İsteğe bağlı: küçük bir UPS HAT ⚠ (ürün seçimi bu çalışmada yapılmadı).

---

## 9. Güncellenmiş malzeme listesi ve GPIO planı

### 9.1 BOM

Önceki raporun BOM'u (§9.3) temel alındı; yeni kararlarla güncellendi. Fiyat yalnızca resmi sayfada görülen yerde verildi.

| # | Parça | Adet | Amaç | Not / kaynak |
|---|---|---|---|---|
| 1 | Raspberry Pi 5 (4 GB) | 1 | Ana bilgisayar | $110 (4 GB) [T8]; 4 GB yeterliliği ⚠ |
| 2 | Resmi 27 W USB-C adaptör | 1 | Pi + ekran + kamera beslemesi | 5.1 V/5 A [T18] |
| 3 | Active Cooler | 1 | Kapalı kasada soğutma | [T12] |
| 4 | microSD (A2, 32 GB+) **veya** M.2 HAT+ + 2230/2242 NVMe | 1 | Depolama | [T48][T49] |
| 5 | RTC pili (ML2020, JST) | 1 | Offline doğru saat | [T14][T50] |
| 6 | Touch Display 2 – 7" | 1 | Kiosk arayüzü | $60; kablo + 8 vida dahil [T2][T3] |
| 7 | Camera Module 3 (**standart**, NoIR değil) | 1 | Pil görüntüsü | IR-cut filtreli [T10]; önceki rapor §1.3 |
| 8 | Standard–Mini **kamera** kablosu (200/300 mm) | 1 | Kamera ↔ Pi | [S5] |
| 9 | (Gerekirse) Standard–Mini **ekran** kablosu 300/500 mm | 0–1 | Pi ekranın arkasında değilse | [T7] |
| 10 | IR break-beam 3 mm (Adafruit #2167) | 3 | Giriş, kutuya düşüş, kutu dolu | [T36] |
| 11 | MG90S servo | 1 (+1 yedek) | Kabul/red kapağı | [T28] |
| 12 | 5 V beyaz LED şerit (kısa parça) | 1 | Hazne aydınlatma | Akımı ölçün |
| 13 | Mantık seviyeli N-MOSFET (AO3400A breakout veya eşdeğeri) + 100 Ω + 100 kΩ | 2 | LED ve buzzer anahtarlama | [T42] |
| 14 | Aktif buzzer 5 V (veya USB hoparlör) | 1 | Ses geri bildirimi | ⚠ |
| 15 | Yardımcı 5 V 3 A adaptör + DC jak | 1 | Servo + LED | ⚠ tasarım önerisi |
| 16 | 1000 µF/10 V kondansatör, sigorta (2 A) + yuva | 1+1 | Servo hattı | ⚠ |
| 17 | (Ops.) PCA9685 servo/PWM kartı | 0–1 | Titreşimsiz çoklu PWM | [T26] |
| 18 | Mikro switch veya reed + mıknatıs | 1 | Bakım kapağı algılama | ⚠ |
| 19 | Harici buton (J2 güç butonu) | 1 | Güvenli kapatma | [T16] |
| 20 | 40 pin IDC kablo / GPIO terminal HAT, JST-XH seti, terminal blok, kablo | — | Kablolama | ⚠ |
| 21 | M2.5 vida/ara parça, M2.5 + M3 ısıyla gömülen somun | — | Montaj | Pi 5 delikleri Ø2.7 mm [T9] |
| 22 | Filament: PETG (elektronik/montaj), PLA (dış/kutu), beyaz ince difüzör | — | Kasa | [T45][T46] |
| 23 | Dolap kilidi | 1–2 | Pil kutusu kapağı | ⚠ |
| 24 | Opsiyonel (önceki rapor): indüktif sensör, HX711, RC522 | — | — | [S31][S32] |

### 9.2 GPIO pin planı (öneri)

Kurallar: GPIO2/3 (I²C, sabit 1.8 kΩ pull-up [T15]) → PCA9685/ToF için ayrılır; GPIO14/15 (UART) boş; GPIO18–21 olası I²S ses için boş; donanım PWM GPIO12/13 [T21][T22]. Pin numaraları resmi tablodan [T15].

| İşlev | GPIO | Fiziksel pin | Yön / ayar | Not |
|---|---|---|---|---|
| Touch Display 2 güç 5 V | — | **2** | Güç | [T1] |
| Touch Display 2 GND | — | **6** | GND | [T1] |
| IR beam_in (hazne girişi) | **GPIO17** | 11 | Giriş, dahili pull-up (3.3 V) | Açık kollektör [T36] |
| IR beam_bin (kutuya düşüş) | **GPIO27** | 13 | Giriş, pull-up | Puan yalnızca bu tetiklenince |
| IR bin_full (kutu dolu) | **GPIO22** | 15 | Giriş, pull-up | §8.2 |
| Servo sinyali | **GPIO12** | 32 | Donanım PWM0 kanal 0, 50 Hz | `dtoverlay=pwm-2chan,pin=12,func=4,pin2=13,func2=4` [T21][T25] |
| (Yedek servo / 2. kapak) | GPIO13 | 33 | Donanım PWM0 kanal 1 | |
| LED MOSFET gate | **GPIO23** | 16 | Çıkış (açık/kapalı) | §4.3 |
| Buzzer transistör | **GPIO24** | 18 | Çıkış | §8.3 |
| Bakım kapağı anahtarı | **GPIO25** | 22 | Giriş, pull-up | §8.5 |
| (Ops.) indüktif sensör (optokuplör çıkışı) | GPIO5 | 29 | Giriş | Önceki rapor §4.2 |
| (Ops.) HX711 DOUT / SCK | GPIO6 / GPIO16 | 31 / 36 | Giriş / çıkış | Önceki rapor §4.2 |
| (Ops.) PCA9685 / ToF | GPIO2 (SDA) / GPIO3 (SCL) | 3 / 5 | I²C | [T26] |
| Sensör beslemesi 3.3 V | — | 1, 17 | | Pull-up'lar buraya |
| Sensör beslemesi 5 V (emitter) | — | 4 | | Ekran pin 2'yi kullanıyor |
| GND | — | 9, 14, 20, 25, 30, 34, 39 | | Yardımcı kaynak GND'si de buraya (ortak) |

Fan, RTC pili ve güç butonu GPIO başlığını kullanmaz (kendi konnektörleri: FAN, J5, J2) [T13][T14][T16]. M.2 HAT+ kullanılırsa başlık 16 mm yükseltme ile erişilebilir kalır [T49].

```
                      ┌──────── Raspberry Pi 5 ────────┐
 27W USB-C ─────────► │ USB-C          CAM/DISP0 ◄─────┼── Camera Module 3 (Std–Mini kamera kablosu)
                      │                CAM/DISP1 ◄─────┼── Touch Display 2 7" (Std–Mini, kutuda)
                      │ FAN ◄── Active Cooler   J5 ◄───┼── ML2020 RTC pili
                      │ GPIO: 2(5V),6(GND) ────────────┼── Ekran gücü
                      │ GPIO17/27/22 ◄─────────────────┼── 3× IR break-beam alıcı (pull-up → 3.3V)
                      │ GPIO12 (HW PWM) ───────────────┼──► Servo sinyal
                      │ GPIO23 ──► MOSFET ─────────────┼──► LED şerit (−)
                      │ GPIO24 ──► MOSFET/NPN ─────────┼──► Buzzer (−)
                      │ GND ◄──────────────────────────┼──┐
                      └────────────────────────────────┘  │ ortak GND
 Yardımcı 5V 3A ──[sigorta]──┬── Servo V+ (+1000µF) ───────┤
                             ├── LED şerit (+) ────────────┤
                             └── Buzzer (+) ───────────────┘
```

### 9.3 Açık sorular

1. Kabul edilecek pil tipleri kesinleşti mi? (Ağız Ø36 mm önerisi D dahil her şeyi kapsıyor; Li-ion ve düğme pil kararı ağız/oluk tasarımını değiştirir.)
2. Okulun Zaxe modeli ve elindeki filamentler (PETG var mı)? X3/X4 sınıfında kasa modüler olmak zorunda (önceki rapor §8.1).
3. Kiosk ekranı dikey mi yatay mı kullanılacak? (Dikey = ayar yok.)
4. Pi ekranın arkasında mı (kısa kablo, kompakt) yoksa kasanın tabanında mı (daha iyi hava akışı, uzun kablo)?
5. Kutu nerede duracak: güneş alan koridor mu? (PLA → PETG/ASA kararı.)
6. Ses gerekli mi; buzzer mı sesli yönlendirme mi?
7. Bütçe NVMe'ye izin veriyor mu?
8. **Ölçülmesi gerekenler:** LED şerit akımı; servo tepe akımı; gpiozero yazılım PWM'inde titreme var mı; break-beam düğme pili yakalıyor mu; kapalı kutuda 1 gün sıcaklık; oluk eğiminde pillerin kayması/takılması; Camera Module 3 montaj deliği ve lens konumu (gerçek parçadan).
9. Servo 3.3 V sinyali güvenilir kabul ediyor mu (MG90S için yayınlanmış eşik yok)?
10. ⚠ Doğrulanmamış diğer noktalar: Squeekboard + `inputmode="none"`; `pwm-pio` overlay'in sysfs davranışı; `rpi-hardware-pwm` için Pi 5 `chip` numarası; Zaxe dilimleyici formatları; CR2032 resmi datasheet ölçüleri.

---

## Kaynaklar

Önceki rapordaki `[S#]` kaynakları için bkz. [`pi5-pil-geri-donusum.md`](./pi5-pil-geri-donusum.md#kaynaklar-birincil).

- [T1] Raspberry Pi — Touch Display 2 dokümanı (boyutlar, kablolar, güç pinleri, döndürme, overlay parametreleri, ekran klavyesi): https://www.raspberrypi.com/documentation/accessories/touch-display-2.html
- [T2] Raspberry Pi — Touch Display 2 ürün sayfası (fiyatlar, üretim ömrü): https://www.raspberrypi.com/products/touch-display-2/
- [T3] Touch Display 2 – 7″ Portrait Product Brief (Ekim 2026; 2.4 W, 500 cd/m², 120.2×189.3 mm, dokunma tepki 35 ms): https://pip-assets.raspberrypi.com/categories/1083-raspberry-pi-touch-display-2/documents/RP-010429-MM-3-touch-display-2-7-inch-product-brief.pdf
- [T4] Raspberry Pi Product Information Portal — Touch Display 2 (STEP dosyaları 5"/7"/10"): https://pip.raspberrypi.com/categories/1083-raspberry-pi-touch-display-2 — 7" STEP: https://pip-assets.raspberrypi.com/categories/1083-raspberry-pi-touch-display-2/documents/RP-009154-DD-3-raspberry-pi-touch-display-2-step-7inch.zip
- [T5] Raspberry Pi — (orijinal) Touch Display dokümanı (800×480, 200 mA, 192.96×110.76 mm, Pi 5 için 22→15 kablo ayrı satılır, kasa uyarısı): https://www.raspberrypi.com/documentation/accessories/display.html
- [T6] Raspberry Pi Touch Display ürün sayfası: https://www.raspberrypi.com/products/raspberry-pi-touch-display/
- [T7] Raspberry Pi Display Cable (Standard–Mini 200/300/500 mm): https://www.raspberrypi.com/products/display-cable/
- [T8] Raspberry Pi 5 Product Brief (Kasım 2026; 2× 4-lane MIPI, 0–70 °C, fiyatlar, güvenlik uyarıları): https://pip-assets.raspberrypi.com/categories/892-raspberry-pi-5/documents/RP-008348-DS-10-raspberry-pi-5-product-brief.pdf
- [T9] PIP — Raspberry Pi 5 (mekanik çizim + STEP): https://pip.raspberrypi.com/categories/892-raspberry-pi-5 — çizim: https://pip-assets.raspberrypi.com/categories/892-raspberry-pi-5/documents/RP-008347-DS-1-raspberry-pi-5-mechanical-drawing.pdf — STEP (küçük): https://pip-assets.raspberrypi.com/categories/892-raspberry-pi-5/documents/RP-010083-CA-1-rpi-5%203D%20STEP%20-%20No%20Graphics%20small%20file.zip
- [T10] Camera Module 3 Product Brief (ölçü çizimi, varyantlar, IR-cut filtre): https://pip-assets.raspberrypi.com/categories/786-raspberry-pi-camera-module-3/documents/RP-008151-DS-1-camera-module-3-product-brief.pdf — PIP kategori: https://pip.raspberrypi.com/categories/786-raspberry-pi-camera-module-3
- [T11] Raspberry Pi — Camera dokümanı, "Mechanical drawings" ve "Hardware specifications" bölümleri: https://www.raspberrypi.com/documentation/accessories/camera.html
- [T12] Active Cooler: ürün sayfası https://www.raspberrypi.com/products/active-cooler/ ; broşür https://pip.raspberrypi.com/documents/RP-008188-DS-active-cooler-product-brief.pdf ; mekanik çizim https://datasheets.raspberrypi.com/cooling/raspberry-pi-active-cooler-mechanical-drawing.pdf
- [T13] Raspberry Pi — Power supply bölümü (5 A, 1.6 A/600 mA USB, 16 mA/50 mA GPIO, kamera 250 mA, 4.63 V düşük gerilim, back-powering): https://www.raspberrypi.com/documentation/computers/raspberry-pi.html#power-supply (kaynak: github.com/raspberrypi/documentation `computers/raspberry-pi/power-supplies.adoc`)
- [T14] Raspberry Pi — Real Time Clock (RTC) bölümü: https://www.raspberrypi.com/documentation/computers/raspberry-pi.html#real-time-clock-rtc
- [T15] Raspberry Pi — GPIO bölümü (3.3 V, 5 V toleranslı değil, pin tablosu, RP1 sürücü akımları): https://www.raspberrypi.com/documentation/computers/raspberry-pi.html#gpio
- [T16] Raspberry Pi — Power button bölümü (J2): https://www.raspberrypi.com/documentation/computers/raspberry-pi.html#power-button
- [T17] Raspberry Pi — `usb_max_current_enable` (configuration reference, device-tree `chosen/power`) ve EEPROM `PSU_MAX_CURRENT`: https://www.raspberrypi.com/documentation/computers/configuration.html , https://www.raspberrypi.com/documentation/computers/raspberry-pi.html#PSU_MAX_CURRENT
- [T18] Raspberry Pi 27 W USB-C Power Supply ürün sayfası: https://www.raspberrypi.com/products/27w-power-supply/
- [T19] White paper — USB Power Delivery on Raspberry Pi 5 (RP-009856-WP): https://pip-assets.raspberrypi.com/categories/685-app-notes-guides-whitepapers/documents/RP-009856-WP-1-USB%20Power%20delivery%20on%20Raspberry%20Pi%205.pdf
- [T20] Raspberry Pi — Configuration: Audio & display (screen blanking, consoleblank, ses çıkışı): https://www.raspberrypi.com/documentation/computers/configuration.html#screen-blanking
- [T21] raspberrypi/firmware — `boot/overlays/README` (`pwm`, `pwm-2chan`, `pwm-pio` "Pi 5 only"): https://github.com/raspberrypi/firmware/blob/master/boot/overlays/README
- [T22] RP1 Peripherals datasheet (GPIO fonksiyon tablosu, PWM0 kanalları): https://pip-assets.raspberrypi.com/categories/892-raspberry-pi-5/documents/RP-008370-DS-1-rp1-peripherals.pdf
- [T23] lgpio Python dokümanı (`tx_pwm`, `tx_servo` yazılım zamanlı; titreme uyarısı): https://abyz.me.uk/lg/py_lgpio.html
- [T24] gpiozero `Servo.detach()` / `value=None` (kaynak kod docstring): https://github.com/gpiozero/gpiozero/blob/main/gpiozero/output_devices.py — dokümanı: https://gpiozero.readthedocs.io/en/stable/api_output.html
- [T25] Pioreactor/rpi_hardware_pwm README (Pi 5 kanal eşlemesi): https://github.com/Pioreactor/rpi_hardware_pwm
- [T26] NXP PCA9685 datasheet: https://www.nxp.com/docs/en/data-sheet/PCA9685.pdf
- [T27] TowerPro SG90: https://www.towerpro.com.tw/product/sg90-7/
- [T28] TowerPro MG90S: https://www.towerpro.com.tw/product/mg90s-3/
- [T29] Energizer E91 (AA) datasheet — resmi URL'e erişilemedi; Energizer belgesinin üniversite kopyası: https://courses.egr.uh.edu/ECE/ECE2100/Archive/Spring%202024%20Honors/E91.pdf
- [T30] Energizer EN92 (AAA) datasheet: https://data.energizer.com/pdfs/EN92EU0126.pdf
- [T31] Energizer E93 (C) datasheet: https://data.energizer.com/pdfs/E93_Max_NA.pdf
- [T32] Energizer E95 (D) datasheet: https://data.energizer.com/pdfs/E95_Max_NA.pdf
- [T33] Energizer 522 (9V) datasheet: https://data.energizer.com/pdfs/522.pdf
- [T34] Energizer CR2032 — ⚠ resmi PDF indirilemedi (https://data.energizer.com/pdfs/cr2032.pdf); değerler dağıtıcı kopyası/arama özetinden: https://cdn.shopify.com/s/files/1/2778/4524/files/ecrn2032-industrial-gl0920.pdf
- [T35] Panasonic NCR-18650BD ürün sayfası (Ø 18.5 / 65.3 mm maks., kılıf dahil): https://industry.panasonic.eu/energy-and-building/batteries/secondary-batteries/lithium-ion-batteries-europe/aci4001/ncr-18650bd-ncr-18650bd
- [T36] Adafruit IR Break Beam 3 mm (#2167) ve 5 mm (#2168): https://www.adafruit.com/product/2167 , https://www.adafruit.com/product/2168
- [T37] Vishay TCRT5000 datasheet (Doc. 83760): https://www.vishay.com/docs/83760/tcrt5000.pdf
- [T38] Raspberry Pi — Global Shutter Camera, "Rolling or global shutter?": https://www.raspberrypi.com/documentation/accessories/camera.html#global-shutter-camera
- [T39] The Picamera2 Library manual (`AeFlickerMode`, `AwbEnable`, `ColourGains`): https://pip-assets.raspberrypi.com/categories/786-raspberry-pi-camera-module-3/documents/RP-008156-DS-7-picamera2-manual.pdf
- [T40] Keyence — Basics of lighting selection (machine vision): https://www.keyence.com/products/vision/vision-sys/resources/vision-sys-resources/basics-of-lighting-selection.jsp
- [T41] (kullanılmadı; Edmund Optics dome light notu 403 verdi) https://www.edmundoptics.com/knowledge-center/application-notes/illumination/brightfield-illumination-with-dome-lights-for-machine-vision/
- [T42] Alpha & Omega AO3400A datasheet: https://www.aosmd.com/sites/default/files/res/datasheets/AO3400A.pdf
- [T43] White paper — Cooling a Raspberry Pi device (RP-003608-WP): https://pip-assets.raspberrypi.com/categories/685-app-notes-guides-whitepapers/documents/RP-003608-WP-3-Cooling%20a%20Raspberry%20Pi%20device.pdf
- [T44] White paper — Use-case-specific thermal performance of Raspberry Pi SBCs (RP-010139-WP): https://pip-assets.raspberrypi.com/categories/685-app-notes-guides-whitepapers/documents/RP-010139-WP-1-Use-case-specific%20thermal%20performance%20of%20Raspberry%20Pi%20SBCs.pdf
- [T45] Prusament TDS (ISO 75 HDT): PLA https://prusament.com/wp-content/uploads/2022/10/PLA_Prusament_TDS_2021_10_EN.pdf ; PETG https://prusament.com/wp-content/uploads/2022/10/PETG_Prusament_TDS_2021_10_EN.pdf ; ASA https://prusament.com/wp-content/uploads/2022/10/ASA_Prusament_TDS_2022_16_EN.pdf
- [T46] Zaxe filamentler sayfası: https://zaxe.com/filaments
- [T47] Zaxe X3 User Manual (malzemeler, HEPA notu) — önceki rapordaki [S45]: https://cdn.zaxe.com/knowledge-base/docs/global/zaxe-x3-user-manual.pdf
- [T48] White paper — Making a more resilient file system (RP-003610-WP): https://pip-assets.raspberrypi.com/categories/685-app-notes-guides-whitepapers/documents/RP-003610-WP-3-Making%20a%20more%20resilient%20file%20system.pdf
- [T49] Raspberry Pi — M.2 HAT+ dokümanı: https://www.raspberrypi.com/documentation/accessories/m2-hat-plus.html
- [T50] Raspberry Pi RTC Battery ürün sayfası: https://www.raspberrypi.com/products/rtc-battery/
- [T51] OpenSCAD User Manual — Importing Geometry: https://en.wikibooks.org/wiki/OpenSCAD_User_Manual/Importing_Geometry
- [T52] Onshape Education: https://www.onshape.com/en/education/
- [T53] SQLite — PRAGMA synchronous: https://www.sqlite.org/pragma.html#pragma_synchronous
- [T54] systemd — timedatectl(1) (`set-time` RTC'yi de günceller): https://www.freedesktop.org/software/systemd/man/latest/timedatectl.html
