# Pilmatik — Proje Notları

Son güncelleme: 2026-11-26

Terimler: `GLOSSARY.md` (repo kökü).

Ayrıntılı araştırmalar ve kaynaklar:
- `docs/research/pi5-pil-geri-donusum.md` — genel mimari, kamera, AI, veritabanı, KVKK
- `docs/research/pi5-donanim-eksikler.md` — ekran, CAD dosyaları, ray, LED, IR, güç, ısı, malzeme listesi, pin planı

## Proje özeti

Öğrenci projesi. Öğrenci atık pili Pilmatik'e atar, kamera ve Pi üzerindeki AI pili doğrular, öğrenciye puan yazılır.
- Tamamen lokal/offline çalışır, veriler Raspberry Pi 5 üzerinde kalır.
- Öğrenci okul numarası + ad soyad ile kayıtlı. Okul numarası tekil: aynı numarayla iki öğrenci olamaz.

## Kesinleşen kararlar

| Konu | Karar |
|---|---|
| Bilgisayar | Raspberry Pi 5 |
| Ekran | **Waveshare 5inch HDMI LCD** (SKU 10563, Rev3.1; 2026-12-01'de Touch Display 2'nin yerine). 800×480, rezistif dokunmatik (XPT2046, SPI; kalemle de çalışır). Görüntü HDMI'dan: Pi 5'in micro HDMI'sından **HDMI ucu 90° açılı** micro HDMI → HDMI kablo (kutudaki U adaptör ekran Pi'nin üstüne takılırsa işe yarar, burada kullanılmaz). Dokunmatik ve 5 V besleme ekranın arkasındaki 26 pin dişi başlıktan, 8 telli jumper ile klemens kartına. Kart 121.11×89.37 mm, cam 120.70×75.80 mm, aktif alan 108.00×64.80 mm, görüş alanı 110.70×67.40 mm, 4 köşe deliği Ø3 (115.11×83.92). Arka yüzden en yüksek öğe 26 pin başlık: ön yüzden toplam 21.3 mm. Akım 5 V'ta ~235 mA (arka ışık açık). **Yatay** monte edilir, klavye tuşları ~9 mm. ⚠ Waveshare ürün sayfası Pi 5'i uyumlu listesinde saymıyor; HDMI ve `ads7846` overlay'i Pi 5'te kurulumda denenecek. |
| Kabul edilen piller | v1: AA, AAA, C, D, 9V. **Kabul edilmeyenler:** düğme pil (ince, IR ışınından kaçabilir, rayda durabilir), Li-ion hücreler, batarya paketleri (telefon/laptop bataryası, powerbank). Kabul edilmeyenler iade ağzına gider. |
| Kayıt | Kullanım gönüllü, kayıt ekrandan serbest yapılır (okul listesi/CSV yok). |
| 3D yazıcı | **Zaxe X1**. Baskı hacmi 200×200×220 mm (kullanıcı doğruladı, 2026-12-01). |
| Kamera | **Camera Module 3, standart sürüm** (NoIR değil, Wide değil). Kesin. |
| Kasa | Her şey 3D modellenip Zaxe yazıcıda basılacak |
| Pil girişi | Yarık ağız, eğimli ray ve üç konumlu devrilen tabla (ayrıntı: 3D tasarım bölümü) |
| Aydınlatma | Pil bölmesi LED ile aydınlatılacak |
| Algılama | IR sensör: **FC-51 / MH-B IR engel modülü** (yansımalı, LM393, OUT nesne varken LOW), 3 adet: IR1 tabla, IR2 oluk, IR3 hazne dolu. **3.3 V ile beslenir** (OUT kartta VCC'ye çekili; 5 V GPIO'yu yakar). Karar 2026-12-15; break-beam önerisinin yerine. |
| Güç | 220 V şebekeye takılı çalışır, pille/powerbank ile çalışmaz. Pi + ekran resmi 27 W USB-C adaptörden, servo + LED ayrı 5 V adaptörden beslenir. |
| Veri | SQLite, SD kartta. Harici disk (NVMe) yok. |
| Dil | Python |
| Kimler kullanır | Yalnızca öğrenciler puan alır. Öğretmen/personel kaydı yok; onlar anonim atar. |
| Puan | Ödül veya not karşılığı, gerçek değeri var. Her kabul edilen pil 1 puan, pil tipinden bağımsız. Model 3 sınıfta kalır. |
| Anonim atım | Oturum yokken atılan pil iade edilmez: kabul edilir, toplam sayıya girer, puan yazılmaz. Ana ekranda "Puan için önce numaranı gir". |
| Kayıt çakışması | Başkasının numarasıyla açılmış kaydı öğretmen yönetici ekranından düzeltir. Kayıtta öğretmen onayı yok (bilinçli kabul edilen risk). |
| Bakım kapağı | Fiziksel kapak kilidi + yönetici ekranı için ayrıca PIN. Kapak sensörü (mikro anahtar) kilit değildir, yalnızca açık/kapalı algılar. |
| Rapor | Yönetici ekranında "Rapor": USB belleğe CSV (okul no, ad soyad, dönem puanı, toplam puan). |
| Dönem | Öğretmen "Yeni dönem başlat" der. Atımlar silinmez; dönem puanı başlangıç tarihinden itibaren hesaplanır, toplam puan ayrıca tutulur. |
| Günlük sınır | Öğrenci başına günde 30 puan (öğretmen değiştirebilir). Aşılınca pil yine kabul edilir, puan yazılmaz; ekranda "Bugünkü puan sınırına ulaştın, pilin yine de toplandı". Oturum başına ayrı sınır yok. |
| Atım iptali | Kayıt düzeltmede öğretmen o numaradaki atımları iptal edebilir: atım silinmez, iptal işaretlenir, gerekçe yazılır. Puan başka numaraya taşınamaz. |
| Oturum akışı | Numara girilir → ad soyad + dönem puanı + "Pil atabilirsin" → her kabulde "+1" → "Bitir" ya da 45 sn işlem yoksa kapanır. Oturum açıkken numara girilemez, yalnızca "Bitir". Atım sürerken zaman aşımı sayılmaz. |
| Görüntü | Kamera görüntüsü saklanmaz (veri toplama modu hariç), atım fotoğrafı yok. |
| Bakımda | Kapak sensörü "açık" → açık oturum kapanır, tabla 0°'de kilitli, tabladaki nesne işlenmez. Kapak kapanınca IR3 kontrol edilir, hazne boşsa normale döner. |
| Yönetici PIN'i | Tek ortak PIN, ilk açılışta belirlenir, yönetici ekranından değiştirilir. |
| Sıkışma | Kabul sonrası IR2 düşüşü görmezse (servo 1–2 sallama dahil) atım "sıkışma" sonucuyla kaydedilir, puan yazılmaz. Pilmatik kabulü durdurur, ekranda "Öğretmene haber ver"; kapak açılıp kapanana kadar bekler. Öğretmen yönetici ekranından sıkışmayı onaylayıp puana çevirebilir. |
| Şüpheli listesi | Yönetici ekranında numara / zaman / sebep listesi; oradan atım iptaline gidilir. Kurallar (eşikler ayarlanabilir): 5 sn'den kısa arayla 3 kabul; oturum açıkken gelen her beklenmeyen IR2. |
| KVKK rızası | Cihazda aydınlatma metni / onay kutusu yok. Rıza okulda kağıt üzerinde alınır. |
| Veri silme | Öğrenci kaydı ve atımlar silinmez (mezun/ayrılan dahil). ⚠ KVKK saklama süresi okul yönetimine sorulacak. |
| USB yedek | Bakım kapağının içinde sürekli takılı USB bellek. Her gece otomatik yedek; rapor CSV'si de oraya yazılır. Bellek takılı değilse yönetici ekranında uyarı. |
| Cihaz sayısı | Okul başına tek Pilmatik. Birden çok cihaz ve cihazlar arası senkronizasyon kapsam dışı (ADR: `docs/adr/0001-tek-cihaz-offline.md`). |
| Veri toplama modu | Yönetici ekranından açılır: sınıf (`pil`/`pil_degil`/`bos`) ve nesne kimliği seçilir, sonraki atımların 5 karesi `sınıf/nesne_id/` altına kaydedilir. Puan yazılmaz, AI karar vermez: `pil` seçiliyse hazneye, diğerlerinde iade ağzına devrilir. "Bitir" ya da kapak kapanınca biter. |
| Saat | NTP yok. İlk açılışta PIN'den sonra zorunlu "Tarih/saat ayarla" adımı; sonra yönetici ekranından değiştirilebilir. RTC pili saati tutar. |
| Güncelleme | Model ve yazılım güncellemesini geliştirici yapar: dizüstü kablo/hotspot ile bağlanır, SSH. Arayüzde güncelleme ekranı yok. |
| Ana ekran | "Puan için numaranı gir" düğmesi, okulun toplam pil sayısı (anonim atımlar dahil), kabul edilen pil tipleri şeması ("Li-ion ve düğme pil atmayın"). Hazne dolu / Bakımda iken yerine durum mesajı. Sıralama yok. |
| Hazne dolu | IR3 "dolu" derse Pilmatik pil kabulünü durdurur, gelen her nesneyi iade eder; ekranda "Hazne dolu, öğretmene haber ver", buzzer, yönetici ekranında sayaç. |

## Öneriler (kesin karar değil)

- **Arayüz:** NiceGUI ve Chromium kiosk modu. Ekran klavyesi uygulamanın içinde yapılacak: okul numarası için rakam tuş takımı, ad soyad için Türkçe harfli klavye.
  - Ekran yatay, 800×480: 108 mm genişlikte 12 tuş → ~9 mm (~66 px). Arayüz 800×480'e göre düzenlenecek (şu an 1280 px genişliğe göre).
  - Dokunmatik rezistif: parmakla basınç ister, çoklu dokunma yok. İlk kurulumda kalibre edilir.
  - Oturum zaman aşımı: 45 sn işlem yoksa ana ekrana döner. Yoksa sıradaki öğrencinin pili öncekine yazılır.
  - Kayıtta onay adımı: büyük puntoyla "Bilgilerini onayla" (numara + ad soyad). Pil atarken numara girilince kayıtlı ad soyad ekranda görünür, öğrenci başkasının numarasına yazmadığını görür.
  - Yönetici ekranı (PIN korumalı; bakım kapağı ayrıca kilitli): kayıt düzeltme ve atım iptali, rapor (CSV), yeni dönem, günlük sınır ayarı, PIN değiştirme, USB'ye tek tuş yedek, sensör/servo testi, veri toplama modu, "Kapat".
- **Pil tanıma:**
  - Sınıflandırma modeli `yolo26n-cls`; 3 sınıf: `pil` / `pil_degil` / `bos`.
  - Dizüstünde eğitilecek, NCNN formatına çevrilip Pi'de çalışacak.
  - Veri, gerçek Pilmatik'in içinde çekilecek. Hedef: `pil` ~300+, `pil_degil` ~300+, `bos` ~100.
  - Karar kuralı: 5 karenin en az 4'ü `pil` ve her birinde güven ≥ %85.
  - `pil_degil` setinin çoğu pil boyutunda, silindirik "zor negatif" olacak: silgi, kalem kapağı, rulo kâğıt, alüminyum folyo, bozuk para, vida.
  - Kabul edilmeyen piller `pil_degil` setine girer: Li-ion hücreler, düğme piller, batarya paketleri.
  - `pil` setinde etiketi soyulmuş, çizik, paslı, farklı marka ve renkte piller olacak.
  - Train/val ayrımı fotoğraf bazlı değil, fiziksel nesne bazlı: her nesneye kimlik verilir, aynı nesnenin fotoğrafları tek tarafa gider. Yoksa doğruluk yanıltıcı yüksek çıkar.
  - İsteğe bağlı ön kontrol: boş tabla fotoğrafıyla piksel farkı. IR1 tetiklendi ama fark yoksa AI çalıştırılmaz.
- **Hile önleme:**
  - Nesne raydan devrilen tablaya iner. Tabla 0°'de bekler, IR1 nesneyi görür.
  - Kamera ve AI kararı verir, her sınıfın ayrı dalı var:
    - `pil` → tabla +45°, nesne hazneye.
    - `pil_degil` → tabla −45°, nesne iade ağzına.
    - `bos` → tabla 0°'de kalır, servo boşuna dönmez. IR1 cisim görürken AI `bos` derse yeniden fotoğraf çekilir; birkaç denemede değişmezse `pil_degil` sayılıp iade edilir.
  - Puan ancak IR2 hazneye düşüşü görünce yazılır, o da yalnızca durum "onay verildi, düşüş bekleniyor" iken. Başka durumda gelen IR2 kesmesi (tabla boşluğundan düşen bozuk para/vida, ipe bağlı pil) log'a yazılır, puan yok.
  - Durum makinesinde her aşamanın zaman aşımı var. IR2 süresinde düşüşü görmezse servo 1–2 kez sallanır; yine olmazsa ekranda "Sıkışma" uyarısı, log kaydı, puan yok. Sonsuz bekleme yok.
  - İpe bağlı pil (haznede IR2'yi geçip geri çekilir, yeniden atılır): günlük puan sınırı (30), çok hızlı art arda atımlar log'a yazılır. Giriş kapağı bunu durdurmaz, hile önlemi sayılmaz.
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
- **Buzzer:** Aktif 5 V buzzer, BC547/2N2222 NPN transistör ve 1 kΩ baz direnciyle GPIO24'ten sürülür. Buzzer'ın 5 V'u Pi'den değil, harici 5 V servo/LED hattından alınır (bobin paraziti Pi'den uzak kalır; GND ortak). Pinden doğrudan sürülmez. Buzzer uçlarına ters bağlı 1N4148 geri tepme diyodu (bobinli buzzerda transistörü korur, piezoya zararı yok).
- **Kablolama:** Pi'nin üstüne HAT takılmaz. 40 pin IDC dişi-dişi şerit kablo ile Pi'den çıkılır, kasa iç duvarına vidalı klemens kartına (breakout) gidilir. Active Cooler, kamera şerit kablosu ve ekranın HDMI kablosu serbest kalır. Şerit kablo kısa tutulur (15–20 cm). Kasa çiziminde Pi'nin 40 pin kenarında ~2 cm boşluk: şerit kablo dışa döner, Active Cooler'ın ve CSI / HDMI kablolarının üstünden geçmez.
  - Şerit kablo 40 pinin hepsini kaplar: ekranın 26 pin başlığı Pi'ye değil, 8 telli dişi-erkek jumper ile klemens kartına bağlanır. Klemens kartında vidalı klemenslerin yanında erkek/dişi pin başlıkları da olsun: jumper uçları kesilmeden takılır.
  - Ekran başlığı → Pi (fiziksel pin / GPIO): 5 V (2 → 2), GND (6 → 6), 3.3 V (1 → 1), TP_SI (19 → 19, GPIO10 MOSI), TP_SO (21 → 21, GPIO9 MISO), TP_SCK (23 → 23, GPIO11 SCLK), TP_CS (26 → 26, GPIO7 CE1), **TP_IRQ (22 → 37, GPIO26)**. Ekran kendi başına GPIO25'i (pin 22) ister, ama GPIO25 kapak sensörü: IRQ teli pin 37'ye gider.
  - `config.txt`: `dtparam=spi=on` ve `dtoverlay=ads7846,cs=1,penirq=26,penirq_pull=2,speed=50000,keep_vref_on=0,swapxy=0,pmax=255,xohms=150,xmin=200,xmax=3900,ymin=200,ymax=3900` (Waveshare wiki'deki satır, penirq 26'ya taşındı; ⚠ Pi 5'te denenmedi). HDMI 800×480 KMS ile kendiliğinden gelmezse `cmdline.txt`'ye `video=HDMI-A-1:800x480@60`.
- **Elektrik kesintisi:**
  - High Endurance microSD kart.
  - log2ram: loglar RAM'de, SD'ye az yazılır.
  - Güvenli kapatma: arayüzde yönetici "Kapat" düğmesi. Pi 5'in kart üstü güç düğmesi (kısa basış = düzgün kapanma) bakım kapağının arkasından erişilebilir olacak.
  - SQLite WAL + `synchronous=FULL` veritabanını korur, dosya sistemini korumaz. İleride salt-okunur kök (overlayfs) düşünülebilir.
- **Kamera odağı:** Standart Camera Module 3 en az 10 cm'den netler (Wide sürüm 5 cm). Otomatik odak kapatılır: `AfMode=Manual`, `LensPosition≈8.0` (dioptri, ~12.5 cm; lens–tabla 14–15 cm iken pil üst yüzeylerinin 10.6–13.5 cm aralığının ortası). Alan derinliği model girişi küçültüldüğü için yeterli olmalı ⚠ prototipte kontrol. Yoksa her pilde yeniden odaklanır ve gecikir.
- **Kamera kablosu:** Kameranın kutusundan çıkan 15↔15 kablo Pi 5'e takılmaz. Ayrıca "Raspberry Pi 5 Camera Cable" (Standard–Mini, 22→15) alınacak, **300 mm** (kubbe 14–15 cm'ye çıkınca 200 mm gergin kalır). Ekran kablosu kamera için kullanılmaz; ikisi ayrı ürün (pin farkı birincil kaynakta doğrulanmadı ⚠).
- **IR:** Pull-up yalnızca 3.3 V'a bağlanacak, Pi 5'in pinleri 5 V'a dayanıklı değil. Kablolu, açık kollektör (open-collector) çıkışlı break-beam çifti alınır (Adafruit tipi). LM393 karşılaştırıcılı PCB modül alınmaz: kendi pull-up'ı VCC'ye (5 V) bağlı olabilir, çıkıştan GPIO'ya 5 V gider. Pi'ye bağlamadan önce alıcı çıkışı multimetreyle ölçülür, boşta ≤ 3.3 V olmalı. IR1 tablanın üstünü görecek. IR2 haznenin girişinde düşüşü yakalayacak.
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
  - Hazne dolu sensörü (IR3). Debounce: en az 3–5 sn kesintisiz engel olunca "doldu" der; düşen pilin anlık kesmesi sayılmaz.
    - Metal kova opak: IR3 ışını kova hizasından değil, kova ağzının hemen üstündeki boşluktan geçer.
  - Buzzer
  - Kapak sensörü (bakım kapağı mikro anahtarı, GPIO25): 3.3 V'a harici 10 kΩ pull-up. Kapak kapalıyken anahtar basılı, NO kontak GND'ye kapanır → LOW. Kapak açık ya da kablo kopuk → HIGH = "açık" (arıza güvenli tarafta).
- **Pin planı:**

  | Parça | GPIO |
  |---|---|
  | IR1 / IR2 / IR3 | 17 / 27 / 22 |
  | Servo | 12 |
  | LED MOSFET | 23 |
  | Buzzer | 24 |
  | Kapak sensörü | 25 |

## 3D tasarım (şu anki aşama)

Gereken çizimler ve ölçüler:
- **Baskı sınırı:** Zaxe X1, 200×200×220 mm. Ekran çerçevesi (151.5×95.8×15 mm) tek parça basılır. Kasanın gövdesi ise bölünmeli.
- **Üretici STEP dosyası olanlar:** Pi 5 (Waveshare wiki: `RaspberryPi5-step.zip`) ve ekran (Waveshare wiki: `5inch_HDMI_LCD_3D_Drawing.zip` → `5inch-hdmi-lcd-sku10563_asm.stp`). İkisi de git'e girmez; `vendor/raspberry-pi-5.step` ve `vendor/waveshare-5inch-hdmi-lcd.step` olarak konur, yoksa aynı ölçülerden vekil model kullanılır. Camera Module 3 ve Active Cooler için yalnızca PDF çizim var.
- **Pi 5 montaj delikleri:** Ø2.7 mm, 58×49 mm aralıklı.
- **Camera Module 3 delik aralığı:** ~21×12.5 mm. PDF'ten okundu (⚠), basmadan önce kumpasla ölçülmeli.
- **CAD aracı:** Kodla modelleme, **build123d** (Python). Ölçüler parametre; ajan STEP/STL üretir. Pi 5 ve ekranın üretici STEP'leri montaja eklenir.
- **Parça baskı sınırı:** 190×190×210 mm (X1'in 200×200×220'sinden her eksende 10 mm pay: etek/brim ve tabla kenarı için).
- **Kurulum yeri:** Masa/dolap üstü. Toplam yükseklik ≤ 45 cm, ekran ~göğüs hizası.
- **Kova:** Hazır, kulpsuz, düz kenarlı ~2–3 L teneke kutu (~150–200 AA). Ölçüsü parametre; kutu alınana dek Ø130×180 mm varsayılır.
- **Yerleşim (kule):** Ön yüzde üstte yatay ekran, altında yarık giriş ağzı, altta iade ağzı. İçeride yukarıdan aşağı: kamera/LED kubbesi → tabla (ray girişten iner) → oluk → hazne + kova. Arkada elektronik bölmesi ve arka panel. Bakım kapağı yanda (Pilmatik duvara dayalıyken de açılır), kova oradan çıkar.
- **Doğrulama:** pytest ile geometrik testler: her parça baskı sınırına sığar; montajda parçalar birbirine ve resmi Pi 5 / ekran modellerine çarpmaz; kritik ölçüler (tabla–duvar ≥ 5 mm, D pil ağızdan ve raydan geçer, ray 40–45°, lens–tabla 14–15 cm, tabla ±45° dönüşte çarpmaz, kova çıkarken IR2 oluğuna / IR3 ceplerine değmez) assert edilir. Gerçek doğrulama baskıdır: parça işi baskıda denenince kapanır.
- **Baskı sırası:** 1) Tolerans kuponu (delik, geçme, heat-set / somun yuvası). 2) Mekanizma düzeneği: ray + tabla + servo yuvası + IR1/IR2 cepleri + oluk, kasasız iskelet; prototip sorularını cevaplar. 3) Kasa.
- **Tolerans kuponu sonucu (2026-12-14):** varsayılan paylar doğrulandı; M3 vida Ø3.2 delikten geçiyor, M3 somun 5.7 mm yuvaya düzgün oturuyor. `Tolerances` değişmedi (delik +0.2, somun +0.2).
- **Birleştirme:** M3 somun yuvası (altıgen cep, DIN 934 somun) + DIN 912 vida. Karar 2026-12-11: heat-set insert pahalı, plastiğe doğrudan vida atılmaz. Heat-set yolu kodda parametre olarak duruyor (`Params.joining`).
- **Kod yeri:** `src` altında ayrı CAD paketi; build123d `cad` bağımlılık grubunda (dizüstünde kurulur, Pi'de değil). ADR: `docs/adr/0002-cad-kodla-build123d.md`.
- **Çıktılar:** STL/STEP git'e girmez; tek komutla üretilir, çıktı klasörü gitignore'da.
- **Bölme:** İç modüller + dış paneller. İşlevsel modüller (ağız+ray, tabla, kamera kubbesi, hazne yuvası, elektronik tablası) iç iskelete vidalanır; dış kabuk düz paneller. Mekanizma düzeneği kasaya aynı iç modül olarak girer.
- **Ön panel (2026-12-28, baskıda denenmedi):** 164 × 379 × 7 mm, baskı sınırı yüzünden iki parça (`on_panel_alt`, `on_panel_ust`), arkadan iki ek levhasıyla birleşir. Alt parça iskelete 4 M3×16, ekran çerçevesi üst parçaya 4 M3×12 ile bağlanır; iki kanca üst parçayı giriş ağzı plakasına tutar (basılmış giriş ağzı gövdesi değişmesin diye). HDMI fişi panelin üst kenarından ~6 mm taşar: üst panel ön kenarda bunu örtmeli. Yan paneller ön panelin arkasına, x = ±82 içine gelir.
- **Desteksiz baskı:** Sarkma ≤ 45°, kısa köprüler, her parçada düz taban. İstisna olursa o parçanın işinde gerekçelenir. Baskıda doğrulanır.
- **Yazılar:** Modelde kabartma/gömme: ön panelde "Pilmatik", giriş ağzının yanında "AA · AAA · C · D · 9V", ağzın altında "Li-ion / şişmiş pil atmayın". Metinler parametre.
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
- **Kamera mesafesi:** Lens ile tabla tabanı arası **14–15 cm**. 11–12 cm'de D pilin (Ø34.2) üst yüzeyi lense ~8 cm kalır, standart lensin 10 cm netleme sınırının içine girer. 14–15 cm'de D üstü ~10.6–11.6 cm, AAA üstü ~13–14 cm. Bu mesafede standart lensin gördüğü genişlik ~19 cm (pil görüntüde küçülür, çözünürlük yine bol). Kubbe ~3 cm uzar; ayrı parça, 220 mm baskı yüksekliğine sığar. Kubbe daha kısa olacaksa Camera Module 3 Wide gerekir (kenar bozulması daha fazla).
- **Parçalar ve bölmeler:**
  - Ekran çerçevesi (yatay): kart köşe bloklarına 4 M2.5 vida + somunla bağlanır; ön plaka rezistif filme basmaz (0.2 mm boşluk), pencere görüş alanını tam açar. Üst duvarda 90° HDMI fişi, sağ duvarda arka ışık anahtarı çentiği.
  - Kamera ve LED kubbesi: Camera Module 3 montaj delikleri M2 (~2.2 mm), kubbedeki delikler M2 çizilir.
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
- **Birleştirme gerekçesi:** Doğrudan plastiğe vida, bakım kapağının aç-kapası ile yalama olur.

## Açık sorular

- [x] Zaxe modeli: **X1**.
- [x] X1 baskı hacmi 200×200×220 mm (kullanıcı doğruladı). Hiçbir parça bu ölçüyü aşmamalı; kasa birkaç parçada basılıp vida veya geçme ile birleştirilecek.
- [x] Yazıcı X1+ değil, X1.
- [x] Kabul edilen piller: AA, AAA, C, D, 9V. Düğme pil, Li-ion hücreler ve batarya paketleri kabul edilmez.
- [x] Kamera: Camera Module 3 standart, kesin.
- [ ] KVKK: veli rızası (kağıt üzerinde, okulda), veri sorumlusu ve saklama süresi (Pilmatik veriyi hiç silmiyor). Okul yönetimine sorulacak. Metinde vurgula: kamera görüntüsü (veri toplama modu hariç) diske yazılmaz, yalnızca RAM'de işlenip silinir; öğrencinin eli/yüzü kaydedilmez.
- [x] Ekran (Waveshare 5inch HDMI LCD) ve Pi 5 STEP'leri Waveshare wiki'den indirildi.
- [ ] Ekran gelince: 90° açılı HDMI fişinin başı (21×15×25 mm zarfı varsayıldı ⚠) çerçevenin üst çentiğine sığıyor mu; arka ışık anahtarı ON.
- [ ] Pi 5'te: HDMI 800×480 görüntü ve `ads7846` dokunmatik (penirq=26) çalışıyor mu, kalibrasyon.
- [ ] Prototipte denenecek: break-beam oluktan kayan AAA pili yakalıyor mu?
- [ ] Prototipte denenecek (ray + tabla): 9V ve AAA 40–45° PLA rayda kayıyor mu? Rayın son bölümü kaç derece olmalı? D pil tablaya çarpınca sekiyor mu (ped sabit duvarda)? Tabla 0°'de yuvarlak pili tutuyor mu? 9V V-beşikten ±45°'de boşalıyor mu?
- [ ] Prototipte denenecek: AAA giriş kapağını itip geçiyor mu? İade ağzında fırça conta / keçe perde / kapaksız siper hangisi AAA'yı takılmadan çıkarıyor?
- [ ] Satın al: "Raspberry Pi 5 Camera Cable" (22→15, 300 mm).
- [ ] Satın al: High Endurance microSD, 40 pin IDC dişi-dişi şerit kablo (15–20 cm) + duvara vidalı klemens kartı (breakout, erkek pin başlıklı), 470–1000 µF kapasitör, SOT-23 çevirici (ya da delikli logic-level MOSFET), BC547/2N2222, 1N4148 diyot, dirençler (10 kΩ ×10'luk paket — en az 6: MOSFET, servo, 3 IR pull-up, kapak sensörü pull-up; 220–330 Ω, 1 kΩ), kısa USB-A uzatma, haznenin içine metal kova, anahtarlı çoklu priz, Raspberry Pi RTC Battery (ML2020, JST), M3 somun (DIN 934) + M3 vida (boylar `liste_*.md`'de), Pi için M2.5 aralayıcı + vida, ekran için 4 × M2.5×6 vida + somun, micro HDMI → HDMI kablo (HDMI ucu 90° açılı, ~30 cm), 8 telli dişi-erkek jumper (~30 cm), kamera için M2 vida + somun (ya da M2 ısıtmalı somun), açık kollektör çıkışlı kablolu IR break-beam çifti ×3, panel DC jak 5.5×2.1 mm, 5 V hattı için sigorta + yuva (3–4 A), bakım kapağı mikro anahtarı (kapak sensörü), bakım kapağı için anahtarlı kamlı kilit (kapak kilidi).
- [ ] `dtoverlay=pwm,pin=12,func=4` satırını Pi 5 donanımında dene (kaynak koddan doğrulandı).

## Sonraya bırakılanlar

- Yazılım:
  - NiceGUI iskeleti
  - SQLite şeması
  - Sensör ve AI için mock modüller
  - Veri toplama modu
  - `train.py`
