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
| Ekran | Resmi Raspberry Pi Touch Display 2 **5"** (40 $). 720×1280, doğal yönü dikey, 5 parmak dokunmatik. Görüntü DSI'dan, besleme GPIO'dan. Dış ölçü 91.46×143.4 mm, aktif alan 62.1×110.4 mm. Kutudan 8 adet M2.5 vida çıkıyor. Overlay: `vc4-kms-dsi-ili9881-5inch`. Araştırma raporlarındaki 7" ölçüleri artık geçersiz. **Yatay monte edilir** (1280×720, dönüş yazılımda), klavye tuşları ~9 mm olur. |
| Kabul edilen piller | v1: AA, AAA, C, D, 9V. **Kabul edilmeyenler:** düğme pil (ince, IR ışınından kaçabilir, rayda durabilir), Li-ion hücreler, batarya paketleri (telefon/laptop bataryası, powerbank). Kabul edilmeyenler iade ağzına gider. |
| Kayıt | Kullanım gönüllü, kayıt ekrandan serbest yapılır (okul listesi/CSV yok). |
| 3D yazıcı | **Zaxe X1**. Baskı hacmi 200×200×220 mm (⚠ üçüncü taraf kaynak, Zaxe sitesinde/menüde doğrulanmalı). |
| Kamera | Raspberry Pi kamera; önerilen Camera Module 3, standart sürüm (NoIR değil) |
| Kasa | Her şey 3D modellenip Zaxe yazıcıda basılacak |
| Pil girişi | Yarık ağız, eğimli ray ve üç konumlu devrilen tabla (ayrıntı: 3D tasarım bölümü) |
| Aydınlatma | Pil bölmesi LED ile aydınlatılacak |
| Algılama | IR sensör (break-beam önerildi) |
| Güç | 220 V şebekeye takılı çalışır, pille/powerbank ile çalışmaz. Pi + ekran resmi 27 W USB-C adaptörden, servo + LED ayrı 5 V adaptörden beslenir. |
| Veri | SQLite, SD kartta. Harici disk (NVMe) yok. |
| Dil | Python |

## Öneriler (kesin karar değil)

- **Arayüz:** NiceGUI ve Chromium kiosk modu. Ekran klavyesi uygulamanın içinde yapılacak: okul numarası için rakam tuş takımı, ad soyad için Türkçe harfli klavye.
  - Ekran yatay: 110.4 mm genişlikte 12 tuş → ~9 mm. Dikeyde ~5 mm olurdu, kullanılamazdı.
  - Oturum zaman aşımı: 30–60 sn işlem yoksa ana ekrana döner. Yoksa sıradaki öğrencinin pili öncekine yazılır.
  - Yönetici ekranı (PIN korumalı ya da bakım kapağı anahtarına bağlı): kayıt düzeltme, USB'ye tek tuş yedek, sensör/servo testi, veri toplama modu, "Kapat".
- **Pil tanıma:**
  - Sınıflandırma modeli `yolo26n-cls`; 3 sınıf: `pil` / `pil_degil` / `bos`.
  - Dizüstünde eğitilecek, NCNN formatına çevrilip Pi'de çalışacak.
  - Veri, gerçek kutunun içinde çekilecek. Hedef: `pil` ~300+, `pil_degil` ~300+, `bos` ~100.
  - Karar kuralı: 5 karenin en az 4'ü `pil` ve her birinde güven ≥ %85.
  - `pil_degil` setinin çoğu pil boyutunda, silindirik "zor negatif" olacak: silgi, kalem kapağı, rulo kâğıt, alüminyum folyo, bozuk para, vida.
  - Kabul edilmeyen piller `pil_degil` setine girer: Li-ion hücreler, düğme piller, batarya paketleri.
  - `pil` setinde etiketi soyulmuş, çizik, paslı, farklı marka ve renkte piller olacak.
  - Train/val ayrımı fotoğraf bazlı değil, fiziksel nesne bazlı: her nesneye kimlik verilir, aynı nesnenin fotoğrafları tek tarafa gider. Yoksa doğruluk yanıltıcı yüksek çıkar.
  - İsteğe bağlı ön kontrol: boş tabla fotoğrafıyla piksel farkı. IR1 tetiklendi ama fark yoksa AI çalıştırılmaz.
- **Hile önleme:**
  - Nesne raydan devrilen tablaya iner. Tabla 0°'de bekler, IR1 nesneyi görür.
  - Kamera ve AI kararı verir: tabla +45° dönerse nesne haznede, −45° dönerse iade ağzına.
  - Puan ancak IR2 hazneye düşüşü görünce yazılır.
  - Durum makinesinde her aşamanın zaman aşımı var. IR2 süresinde düşüşü görmezse servo 1–2 kez sallanır; yine olmazsa ekranda "Sıkışma" uyarısı, log kaydı, puan yok. Sonsuz bekleme yok.
- **Veritabanı:**
  - `school_no TEXT NOT NULL UNIQUE`
  - `PRAGMA foreign_keys=ON`, WAL modu, `PRAGMA synchronous=FULL`
  - Puan, pil atım (olay) tablosundan hesaplanır.
  - Düzenli olarak USB belleğe yedek alınır.
- **Servo:** MG90S. Donanım PWM ile GPIO12'den ya da PCA9685 kartıyla sürülecek. Yazılımsal PWM servoyu titretiyor.
  - Tork yeterli: tabla ortadan mafsallı, D pil (~140 g) mile ~2 cm → ~0.3 kg·cm, MG90S ~1.8 kg·cm.
  - Asıl risk sıkışma: tabla–duvar boşluğu ≥ 5 mm. Yazılımda zaman aşımı: tabla hedefe varmazsa geri döner, hata gösterir.
  - Servo yuvası MG996R'ye büyütülebilir çizilecek (yedek seçenek).
  - Servo klemensine yakın 470–1000 µF, ≥ 10 V elektrolitik kapasitör (ani akımda voltaj çökmesin).
  - Donanım PWM için `/boot/firmware/config.txt`: `dtoverlay=pwm,pin=12,func=4` (⚠ Pi 5 belgesinden doğrulanmadı, yazılım aşamasında denenecek). PCA9685 kullanılırsa gerekmez.
- **LED:** Işık dağıtılarak verilecek (difüzör/kubbe). PWM ile kısma yapılmayacak, LED tam açık yanacak. Kameranın pozlaması, beyaz ayarı ve odağı sabitlenecek.
  - Anahtarlama: AO3400A MOSFET. SOT-23 (SMD) kılıflı, delikli plakete SOT-23→DIP çevirici kartla takılır. Ya da delikli bacaklı logic-level MOSFET. Hazır modül alınacaksa dikkat: IRF520 modülleri 3.3 V'ta tam açılmaz.
  - Şemada: Gate–GND 10 kΩ pull-down (açılışta LED rastgele yanmasın), GPIO23–Gate 220–330 Ω seri direnç, LED akım sınırlama direnci (dirençli 5 V şerit LED ise gerekmez).
- **Buzzer:** Aktif 5 V buzzer, BC547/2N2222 NPN transistör ve 1 kΩ baz direnciyle GPIO24'ten sürülür. Pinden doğrudan sürülmez.
- **Kablolama:** Vidalı klemensli GPIO genişletme kartı. Ekranın 5 V/GND pinlerini ve Active Cooler'ı kapatmamalı.
- **Elektrik kesintisi:**
  - High Endurance microSD kart.
  - log2ram: loglar RAM'de, SD'ye az yazılır.
  - Güvenli kapatma: arayüzde yönetici "Kapat" düğmesi. Pi 5'in kart üstü güç düğmesi (kısa basış = düzgün kapanma) bakım kapağının arkasından erişilebilir olacak.
  - SQLite WAL + `synchronous=FULL` veritabanını korur, dosya sistemini korumaz. İleride salt-okunur kök (overlayfs) düşünülebilir.
- **Kamera odağı:** Standart Camera Module 3 en az 10 cm'den netler (Wide sürüm 5 cm). Otomatik odak kapatılır: `AfMode=Manual`, `LensPosition≈8.0` (dioptri, ~12.5 cm). Yoksa her pilde yeniden odaklanır ve gecikir.
- **Kamera kablosu:** Kameranın kutusundan çıkan 15↔15 kablo Pi 5'e takılmaz. Ayrıca "Raspberry Pi 5 Camera Cable" (Standard–Mini, 22→15) alınacak, kasa içi yola göre 200 veya 300 mm. Ekran kablosu kamera için kullanılmaz; ikisi ayrı ürün (pin farkı birincil kaynakta doğrulanmadı ⚠).
- **IR:** Pull-up yalnızca 3.3 V'a bağlanacak, Pi 5'in pinleri 5 V'a dayanıklı değil. IR1 tablanın üstünü görecek. IR2 haznenin girişinde düşüşü yakalayacak.
- **Güç ayrıntısı:**
  - Servo + LED adaptörü 5 V 3 A olsun, sigortalı. GND'si Pi ile ortak bağlanır.
  - Hazır, kapalı kasalı adaptör kullanılır. 220 V'luk açık kablo, PLA kasanın içine girmez.
  - İki adaptör kasanın dışında, anahtarlı çoklu prizde durur. Priz kasanın arkasına sabitlenir: duvara tek fiş, tek anahtar. Kasaya yalnızca düşük voltajlı kablolar girer (USB-C ve 5 V).
  - Kasa içine AC giriş/dağıtım **konmaz** (PLA kasada 220 V yok kararı).
  - Kablo girişinde kablo tutucu olur: kablo çekilince konnektör yerinden oynamaz.
- **Isı:** Active Cooler takılacak. Havalandırma altta giriş, üstte çıkış olacak. Elektronik bölmesi PETG, dış parçalar PLA olabilir.
- **Ekstralar:**
  - Saat pili (ML2020): elektrik kesilince ve internet yokken saat doğru kalsın. Sistemi beslemez, yalnızca Pi'nin saatini tutar.
  - Kutu doldu sensörü (IR3). Debounce: en az 3–5 sn kesintisiz engel olunca "doldu" der; düşen pilin anlık kesmesi sayılmaz.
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
- **Baskı sınırı:** Zaxe X1, 200×200×220 mm (⚠). 5" ekran (91.46×143.4 mm) tek parçalık bir çerçeveye rahat sığar. Kasanın gövdesi ise bölünmeli.
- **Resmi STEP dosyası olanlar:** Pi 5 ve Touch Display 2. 5" modelin STEP dosyası pip.raspberrypi.com'da olabilir (`raspberry-pi-touch-display-2-step-5inch`, ⚠ doğrulanmadı); 7" için olduğu doğrulandı. Camera Module 3 ve Active Cooler için yalnızca PDF çizim var.
- **Pi 5 montaj delikleri:** Ø2.7 mm, 58×49 mm aralıklı.
- **Camera Module 3 delik aralığı:** ~21×12.5 mm. PDF'ten okundu (⚠), basmadan önce kumpasla ölçülmeli.
- **CAD aracı:** Onshape veya FreeCAD (ikisi de STEP açıyor).
- **Giriş ağzı:**
  - Yuvarlak değil, yarık: ~38 × 66 mm. D pil (Ø34.2 × 61.5 mm) yan yatıp yuvarlanarak girer. 9V pil (48.5 × 26.5 × 17.5 mm) de geçer.
  - Dirsek **yok**. Ø36 mm boruda D pilin boyuna dönebilmesi için ~263 mm bükülme yarıçapı gerekir (61.5² / (8 × 1.8)). Bu kasaya sığmaz.
  - Uzun nesneleri ağız ve tablanın boyu (~70 mm) engeller.
- **Ray:**
  - Eğim 40–45°. PLA'da sürtünme ~0.3–0.5, tan 30° ≈ 0.58: düşük eğimde düz yüzeyli 9V pil durabilir (⚠ denenmeli).
  - Ray yüzeyi yatay basılır, katman çizgileri kaymaya dik olmaz.
- **Devrilen tabla (tek servo, 3 konum):**
  - 0°: bekletme ve fotoğraf. Tabla hafif çukur ya da kenar dudaklı, yuvarlak pil yuvarlanmaz.
  - +45°: pil haznesine düşürür. −45°: iade ağzına kaydırır.
  - Mafsal ortada, pilin ağırlığı mile yakın, servo az zorlanır.
  - Tabla uzunluğu ~70 mm, en büyük pil (D) sığar, daha uzun nesne oturmaz.
- **Kamera mesafesi:** Lens ile tabla tabanı arası 11–12 cm. Bu mesafede standart lensin gördüğü genişlik ~15 cm. Kubbe daha kısa olacaksa Camera Module 3 Wide gerekir (kenar bozulması daha fazla).
- **Parçalar ve bölmeler:**
  - Ekran çerçevesi (yatay)
  - Kamera ve LED kubbesi
  - Yarık giriş ağzı ve ray
  - Devrilen tabla ve servo yuvası (MG90S, MG996R'ye büyütülebilir; tabla–duvar boşluğu ≥ 5 mm)
  - İade ağzı
  - Pil haznesi
  - Elektronik bölmesi (havalandırmalı)
  - Arka panelde kablo girişi: USB-C ve 5 V DC jak (ör. 5.5×2.1 mm) yuvası ve kablo tutucu
  - Bakım kapağı
- **Birleştirme:** Bölünen parçalar ve bakım kapağı M3 ısıtmalı pirinç somun (heat-set insert) ya da somun yuvasıyla vidalanır. Doğrudan plastiğe vida, aç-kapa ile yalama olur.

## Açık sorular

- [x] Zaxe modeli: **X1**.
- [ ] X1 baskı hacmini (200×200×220 mm) yazıcının kendi belgesinden doğrula. Hiçbir parça bu ölçüyü aşmamalı; kasa birkaç parçada basılıp vida veya geçme ile birleştirilecek.
- [x] Yazıcı X1+ değil, X1.
- [x] Kabul edilen piller: AA, AAA, C, D, 9V. Düğme pil, Li-ion hücreler ve batarya paketleri kabul edilmez.
- [ ] Kamera modeli kesin mi (Camera Module 3)?
- [ ] KVKK: veli rızası ve veri sorumlusu. Okul yönetimine sorulacak. Metinde vurgula: kamera görüntüsü (veri toplama modu hariç) diske yazılmaz, yalnızca RAM'de işlenip silinir; öğrencinin eli/yüzü kaydedilmez.
- [ ] 5" Touch Display 2 STEP dosyasını pip.raspberrypi.com'dan indir.
- [ ] Prototipte denenecek: break-beam düşen AAA pili yakalıyor mu?
- [ ] Prototipte denenecek: 9V ve AAA 40–45° PLA rayda kayıyor mu? Tabla 0°'de yuvarlak pili tutuyor mu?
- [ ] Satın al: "Raspberry Pi 5 Camera Cable" (22→15, 200 veya 300 mm).
- [ ] Satın al: High Endurance microSD, vidalı klemensli GPIO kartı, 470–1000 µF kapasitör, SOT-23 çevirici (ya da delikli logic-level MOSFET), BC547/2N2222, dirençler (10 kΩ, 220–330 Ω, 1 kΩ), anahtarlı çoklu priz.
- [ ] `dtoverlay=pwm,pin=12,func=4` satırını Pi 5'te doğrula.

## Sonraya bırakılanlar

- Yazılım:
  - NiceGUI iskeleti
  - SQLite şeması
  - Sensör ve AI için mock modüller
  - Veri toplama modu
  - `train.py`
