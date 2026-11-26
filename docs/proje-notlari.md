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
| Ekran | Resmi Raspberry Pi Touch Display 2 **5"** (40 $). 720×1280, doğal yönü dikey, 5 parmak dokunmatik. Görüntü DSI'dan, besleme 5 V/GND'den (klemens kartı üzerinden). Dış ölçü 91.46×143.4 mm, aktif alan 62.1×110.4 mm. Kutudan 8 adet M2.5 vida çıkıyor. Overlay: `vc4-kms-dsi-ili9881-5inch`. Araştırma raporlarındaki 7" ölçüleri artık geçersiz. **Yatay monte edilir** (1280×720, dönüş yazılımda), klavye tuşları ~9 mm olur. |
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
  - Kayıtta onay adımı: büyük puntoyla "Bilgilerini onayla" (numara + ad soyad). Pil atarken numara girilince kayıtlı ad soyad ekranda görünür, öğrenci başkasının numarasına yazmadığını görür.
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
  - İpe bağlı pil (haznede IR2'yi geçip geri çekilir, yeniden atılır): oturum başına ve günlük pil sınırı, çok hızlı art arda atımlar log'a yazılır. Giriş kapağı bunu durdurmaz, hile önlemi sayılmaz.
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
  - Donanım PWM için `/boot/firmware/config.txt`: `dtoverlay=pwm,pin=12,func=4`. Pi 5 çekirdek kaynağından doğrulandı (rpi-6.12.y): `pinctrl-rp1.c` eski BCM fonksiyon numaralarını çeviriyor, `func=4` (Alt0) GPIO12'de `pwm0` oluyor; `bcm2712-rpi.dtsi` içinde `pwm: &pwm0` → `rp1_pwm0`. `func=0` yanlış olur (pin giriş olur). Donanımda yine denenecek. PCA9685 kullanılırsa gerekmez.
  - Sinyal hattında GPIO12–GND 10 kΩ pull-down (açılışta servo titremesin). Yazılım açılışta servoyu hemen 0°'ye götürür.
- **LED:** Işık dağıtılarak verilecek (difüzör/kubbe). PWM ile kısma yapılmayacak, LED tam açık yanacak. Kameranın pozlaması, beyaz ayarı ve odağı sabitlenecek.
  - Anahtarlama: AO3400A MOSFET. SOT-23 (SMD) kılıflı, delikli plakete SOT-23→DIP çevirici kartla takılır. Ya da delikli bacaklı logic-level MOSFET. Hazır modül alınacaksa dikkat: IRF520 modülleri 3.3 V'ta tam açılmaz.
  - Şemada: Gate–GND 10 kΩ pull-down (açılışta LED rastgele yanmasın), GPIO23–Gate 220–330 Ω seri direnç, LED akım sınırlama direnci (dirençli 5 V şerit LED ise gerekmez).
- **Buzzer:** Aktif 5 V buzzer, BC547/2N2222 NPN transistör ve 1 kΩ baz direnciyle GPIO24'ten sürülür. Pinden doğrudan sürülmez. Buzzer uçlarına ters bağlı 1N4148 geri tepme diyodu (bobinli buzzerda transistörü korur, piezoya zararı yok).
- **Kablolama:** Pi'nin üstüne HAT takılmaz. 40 pin IDC dişi-dişi şerit kablo ile Pi'den çıkılır, kasa iç duvarına vidalı klemens kartına (breakout) gidilir. Active Cooler ve kamera/ekran şerit kabloları serbest kalır. Şerit kablo kısa tutulur (15–20 cm).
  - Şerit kablo 40 pinin hepsini kaplar: ekranın 5 V/GND besleme kablosu GPIO pinlerine değil, klemens kartına bağlanır. Klemens kartında vidalı klemenslerin yanında erkek pin başlıkları da olsun: ekranın dişi Dupont uçlu besleme kablosu kesilmeden takılır.
- **Elektrik kesintisi:**
  - High Endurance microSD kart.
  - log2ram: loglar RAM'de, SD'ye az yazılır.
  - Güvenli kapatma: arayüzde yönetici "Kapat" düğmesi. Pi 5'in kart üstü güç düğmesi (kısa basış = düzgün kapanma) bakım kapağının arkasından erişilebilir olacak.
  - SQLite WAL + `synchronous=FULL` veritabanını korur, dosya sistemini korumaz. İleride salt-okunur kök (overlayfs) düşünülebilir.
- **Kamera odağı:** Standart Camera Module 3 en az 10 cm'den netler (Wide sürüm 5 cm). Otomatik odak kapatılır: `AfMode=Manual`, `LensPosition≈8.0` (dioptri, ~12.5 cm). Yoksa her pilde yeniden odaklanır ve gecikir.
- **Kamera kablosu:** Kameranın kutusundan çıkan 15↔15 kablo Pi 5'e takılmaz. Ayrıca "Raspberry Pi 5 Camera Cable" (Standard–Mini, 22→15) alınacak, kasa içi yola göre 200 veya 300 mm. Ekran kablosu kamera için kullanılmaz; ikisi ayrı ürün (pin farkı birincil kaynakta doğrulanmadı ⚠).
- **IR:** Pull-up yalnızca 3.3 V'a bağlanacak, Pi 5'in pinleri 5 V'a dayanıklı değil. IR1 tablanın üstünü görecek. IR2 haznenin girişinde düşüşü yakalayacak.
  - Her IR alıcı hattına 3.3 V'a harici 4.7–10 kΩ pull-up. Pi'nin iç pull-up'ı zayıf (~50 kΩ), servo paraziti yanlış tetikler.
  - IR vericiler (TX) Pi'nin 5 V'undan beslenir, servo hattından değil (gürültülü). Alıcı çıkışı yine yalnızca 3.3 V'a çekilir.
  - IR1 ışını V-beşiğin dibinden ~5 mm yukarıdan geçer (AAA çapı 10.5 mm). Verici/alıcı tablanın dönüş alanı dışında, sabit duvarda. Servo dönerken IR1 yok sayılır.
  - IR2: pil serbest düşmez, tabladan hazneye dar bir oluktan kayarak iner ve ışını kesin keser (tek ışın bir çizgi, boşlukta AAA yanından geçebilir).
  - Düşüş ~10 ms sürer: yazılımda polling değil, GPIO kenar kesmesi (edge interrupt).
- **Güç ayrıntısı:**
  - Servo + LED adaptörü 5 V 3 A olsun, hatta sigorta + yuva (3–4 A). GND'si Pi ile ortak bağlanır.
  - Hazır, kapalı kasalı adaptör kullanılır. 220 V'luk açık kablo, PLA kasanın içine girmez.
  - 27 W adaptörün kendi USB-C kablosu arka paneldeki iki parçalı kelepçeden geçip doğrudan Pi'ye takılır. Hazır kablo rakoru olmaz: USB-C fiş başlığı (~12–13 mm) geçmez, fiş geçecek büyüklükteki rakorun contası da ~4 mm kabloyu sıkamaz. Panel tipi USB-C uzatma kullanılmaz (voltaj düşer, 5 V / 5 A PD profili bozulabilir). Panel DC jak (5.5×2.1 mm) yalnızca 5 V servo/LED adaptörü için.
  - İki adaptör kasanın dışında, anahtarlı çoklu prizde durur. Priz kasanın arkasına sabitlenir: duvara tek fiş, tek anahtar. Kasaya yalnızca düşük voltajlı kablolar girer (USB-C ve 5 V).
  - Kasa içine AC giriş/dağıtım **konmaz** (PLA kasada 220 V yok kararı).
  - Kablo girişinde kablo tutucu olur: kablo çekilince konnektör yerinden oynamaz.
- **Isı:** Active Cooler takılacak. Havalandırma altta giriş, üstte çıkış olacak. Elektronik bölmesi PETG, dış parçalar PLA olabilir.
- **Ekstralar:**
  - Saat pili (ML2020): elektrik kesilince ve internet yokken saat doğru kalsın. Sistemi beslemez, yalnızca Pi'nin saatini tutar. Resmi "Raspberry Pi RTC Battery" (JST konnektörlü, Pi 5'in RTC yuvasına doğrudan girer) alınır. ML2020 şarj edilebilir ama Pi 5 varsayılan olarak şarj etmez: `/boot/firmware/config.txt` içine `dtparam=rtc_bbat_vchg=3000000`.
  - Kutu doldu sensörü (IR3). Debounce: en az 3–5 sn kesintisiz engel olunca "doldu" der; düşen pilin anlık kesmesi sayılmaz.
    - Metal kova opak: IR3 ışını kova hizasından değil, kova ağzının hemen üstündeki boşluktan geçer.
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
  - Ağzın hemen arkasında üstten menteşeli, içe açılan hafif kapak: öğrenci pili elle iter, kapak kendisi kapanır. Dış ışığı keser (kamera pozlaması sabit). İç yüzeyler mat siyah; LED ortam ışığından çok daha parlak olur.
- **Ray:**
  - Eğim 40–45°. PLA'da sürtünme ~0.3–0.5, tan 30° ≈ 0.58: düşük eğimde düz yüzeyli 9V pil durabilir (⚠ denenmeli).
  - Ray yüzeyi yatay basılır, katman çizgileri kaymaya dik olmaz.
  - Rayın son bölümü pili yavaşlatmak için biraz yatıklaşabilir ama en az ~30° kalır; 15–20°'de 9V kesin durur. Değeri prototip belirler.
- **Devrilen tabla (tek servo, 3 konum):**
  - 0°: bekletme ve fotoğraf. Kenar dudağı yerine sığ V-beşik profili: yuvarlak pil ortada durur, 9V iki kenara oturur ve ±45°'de kayar.
  - Raydan gelen D pil sekmesin diye lastik/köpük ped. Ped tablaya değil, tablanın karşısındaki sabit kasa duvarına yapışır (tablada olsa tabla dönünce pili tutar). Pedin altında, tabla döndüğünde pilin sıyrılıp geçeceği boşluk kalır.
  - CAD kesitinde kontrol: rayın bitiş yüksekliği D pilin (Ø34.2 mm) geçişine ve tablanın ±45° dönüşüne izin veriyor mu.
  - +45°: pil haznesine düşürür. −45°: iade ağzına kaydırır.
  - Mafsal ortada, pilin ağırlığı mile yakın, servo az zorlanır.
  - Tabla uzunluğu ~70 mm, en büyük pil (D) sığar, daha uzun nesne oturmaz.
- **Kamera mesafesi:** Lens ile tabla tabanı arası 11–12 cm. Bu mesafede standart lensin gördüğü genişlik ~15 cm. Kubbe daha kısa olacaksa Camera Module 3 Wide gerekir (kenar bozulması daha fazla).
- **Parçalar ve bölmeler:**
  - Ekran çerçevesi (yatay): DSI konnektörü yan kenara gelir, kablonun keskin katlanmadan dönebileceği boşluk bırakılır
  - Kamera ve LED kubbesi
  - Yarık giriş ağzı ve ray
  - Devrilen tabla ve servo yuvası (MG90S, MG996R'ye büyütülebilir; tabla–duvar boşluğu ≥ 5 mm)
    - Boşluk küçültülmez: 1.5–2 mm boşluğa bozuk para dikine sıkışır, PLA ölçü sapması tablayı sürtürür.
    - Tablanın altı kapalı huni: boşluktan düşen bozuk para/vida hazneye ya da iadeye gider, elektronik bölmesine geçemez. Tabla yanlarına kısa etek çizilebilir.
    - Servo gövdesi hazne duvarının dışında; içeri yalnızca mil girer.
  - İade ağzı: sert PLA kapak yok (yerçekimiyle kayan ~11 g AAA birkaç gram iter, kapağı açamaz). Işık kaçağına karşı ince fırça conta ya da yarıklı keçe/EVA perde; ya da kapaksız, oluk aşağı dönüp üstü siperli bir haznede biter. Seçimi prototip yapar.
  - Pil haznesi: içinde çıkarılabilir metal (teneke) kova; PLA yanıcı, 9V kutupları başka pile değerse kısa devre olur, AI bir Li-ion hücreyi yanlışlıkla kabul edebilir. Üstte uyarı: "Li-ion / şişmiş pil atmayın". Kova bakım kapağından çekilirken IR2 oluğuna ve IR3 ceplerine değmeyecek kadar üst boşluk kalır.
  - Hazneye giden dar oluk (IR2 ışını oluğun içinden geçer)
  - IR1, IR2, IR3 verici/alıcı cepleri tam karşılıklı (2–3 mm eksen kayması algılamayı bozar)
  - Elektronik bölmesi (havalandırmalı)
  - Arka panelde kablo girişi: USB-C kablosu için 3D baskı iki parçalı vidalı kelepçe (bölünmüş gromet; kablo yerleştirilir, üst kapak vidalanır; jak yok), 5 V DC jak (5.5×2.1 mm) yuvası, kablo tutucu
  - Bakım kapağı: içinde kısa USB-A uzatma yuvası (USB'ye yedek için)
  - Duvara vidalı klemens kartı yuvası
- **Birleştirme:** Bölünen parçalar ve bakım kapağı M3 ısıtmalı pirinç somun (heat-set insert) ya da somun yuvasıyla vidalanır. Doğrudan plastiğe vida, aç-kapa ile yalama olur.

## Açık sorular

- [x] Zaxe modeli: **X1**.
- [ ] X1 baskı hacmini (200×200×220 mm) yazıcının kendi belgesinden doğrula. Hiçbir parça bu ölçüyü aşmamalı; kasa birkaç parçada basılıp vida veya geçme ile birleştirilecek.
- [x] Yazıcı X1+ değil, X1.
- [x] Kabul edilen piller: AA, AAA, C, D, 9V. Düğme pil, Li-ion hücreler ve batarya paketleri kabul edilmez.
- [ ] Kamera modeli kesin mi (Camera Module 3)?
- [ ] KVKK: veli rızası ve veri sorumlusu. Okul yönetimine sorulacak. Metinde vurgula: kamera görüntüsü (veri toplama modu hariç) diske yazılmaz, yalnızca RAM'de işlenip silinir; öğrencinin eli/yüzü kaydedilmez.
- [ ] 5" Touch Display 2 STEP dosyasını pip.raspberrypi.com'dan indir.
- [ ] Prototipte denenecek: break-beam oluktan kayan AAA pili yakalıyor mu?
- [ ] Prototipte denenecek (ray + tabla): 9V ve AAA 40–45° PLA rayda kayıyor mu? Rayın son bölümü kaç derece olmalı? D pil tablaya çarpınca sekiyor mu (ped sabit duvarda)? Tabla 0°'de yuvarlak pili tutuyor mu? 9V V-beşikten ±45°'de boşalıyor mu?
- [ ] Prototipte denenecek: AAA giriş kapağını itip geçiyor mu? İade ağzında fırça conta / keçe perde / kapaksız siper hangisi AAA'yı takılmadan çıkarıyor?
- [ ] İlk kurulumda: yatay ekranda labwc altında dokunmatik ekseni ekranla birlikte dönüyor mu?
- [ ] Satın al: "Raspberry Pi 5 Camera Cable" (22→15, 200 veya 300 mm).
- [ ] Satın al: High Endurance microSD, 40 pin IDC dişi-dişi şerit kablo (15–20 cm) + duvara vidalı klemens kartı (breakout, erkek pin başlıklı), 470–1000 µF kapasitör, SOT-23 çevirici (ya da delikli logic-level MOSFET), BC547/2N2222, 1N4148 diyot, dirençler (10 kΩ ×10'luk paket — en az 5: MOSFET, servo, 3 IR pull-up; 220–330 Ω, 1 kΩ), kısa USB-A uzatma, haznenin içine metal kova, anahtarlı çoklu priz, Raspberry Pi RTC Battery (ML2020, JST), M3 ısıtmalı pirinç somun + M3 vida, Pi için M2.5 aralayıcı + vida (kutudaki 8 M2.5 yalnızca ekran için), panel DC jak 5.5×2.1 mm, 5 V hattı için sigorta + yuva (3–4 A), bakım kapağı mikro anahtarı.
- [ ] `dtoverlay=pwm,pin=12,func=4` satırını Pi 5 donanımında dene (kaynak koddan doğrulandı).

## Sonraya bırakılanlar

- Yazılım:
  - NiceGUI iskeleti
  - SQLite şeması
  - Sensör ve AI için mock modüller
  - Veri toplama modu
  - `train.py`
