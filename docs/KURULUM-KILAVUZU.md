# Pilmatik — Kurulum Kılavuzu (3D baskı, Raspberry Pi 5, uygulama)

Bu kılavuz `muratti32/pilmatik` deposundan derlendi (2026-12-08; birleştirme heat-set'ten M3 somun yuvasına geçirildi, 2026-12-11; tolerans kuponu doğrulandı ve M2/M2.5 vida uyarısı eklendi, 2026-12-14; elektronik tablası `main`'e birleştirildi ve somun yuvasıyla yeniden üretildi, 2026-12-15; IR sensörü olarak FC-51 / MH-B modülü seçildi, tutucusu ve iskelet pencereleri eklendi, 2026-12-15). Kaynaklar:

- **`main` dalı** (GitHub'a gönderilmiş): yazılım v1 (`src/pilmatik`), CAD paketi (`src/pilmatik_cad`),
  `README.md`, `docs/proje-notlari.md`, `docs/research/`, `GLOSSARY.md`, `pyproject.toml`.
- Elektronik tablası (`src/pilmatik_cad/parts/electronics.py`) ve `kasa_ic` montajı: önce yerel
  `wip/26-elektronik-tablasi` dalındaydı, 2026-12-15'te `main`'e birleştirildi.
- **`feat/yazilim-v1` dalı** (yerel, birleştirilmemiş): paralel, alternatif bir yazılım denemesi.

Kılavuzdaki işaretler:

- **öneri (repoda yok):** Depoda yazmayan, makul olduğu için önerilen değer/adım.
- **varsayım:** Depoda doğrulanmamış, genel bilgiye dayanan iddia.
- **⚠** Depodaki notlarda da "doğrulanmadı / denenecek" diye geçen konu.

> **En önemli uyarı:** Şu anki yazılım **yalnızca sahte (mock) donanımla** çalışır. Gerçek IR
> sensörleri, servo, kamera, LED, buzzer ve kapak sensörü yazılıma **henüz bağlanmadı**
> (ayrıntı: Bölüm 3.1). Pi'yi kurup uygulamayı açabilirsiniz, ama pil atınca hiçbir şey olmaz;
> olaylar klavyeden taklit edilir.

---

## Bölüm 1 — 3D baskı

### 1.1 Gerekenler

- Dizüstü/masaüstü bilgisayar (CAD Pi'de kurulmaz).
- [uv](https://docs.astral.sh/uv/) (Python paket yöneticisi). Projede Python sürümü `.python-version`
  dosyasında **3.12**; uv gerekirse kendisi indirir.
- 3D yazıcı: **Zaxe X1**, baskı hacmi **200×200×220 mm** (kullanıcı doğruladı, 2026-12-01).
  Kod, her parçanın **190×190×210 mm** içine sığdığını test eder (her eksende 10 mm pay: etek/brim
  ve tabla kenarı için, `params.py` → `PrintBounds`).

### 1.2 STL/STEP dosyalarını üretmek

1. Depoyu klonlayın ve klasöre girin:
   ```bash
   git clone https://github.com/muratti32/pilmatik.git
   cd pilmatik
   ```
2. Bağımlılıkları kurun (dizüstünde varsayılan gruplar `dev` + `cad`, build123d dahil):
   ```bash
   uv sync
   ```
3. Parçaları üretin:
   ```bash
   uv run python -m pilmatik_cad              # çıktı: build/cad/
   uv run python -m pilmatik_cad --out KLASOR # başka klasöre
   ```
4. Çıktı (`build/cad/`):
   - Her parça için `<parça>.stl` + `<parça>.step` — **baskı yönünde, tabanı tablada** üretilir;
     dilimleyicide döndürmeyin.
   - Her montaj için `montaj_<ad>.step` (yalnızca görüntüleme/kontrol için, basılmaz).
   - Baskı ve montaj listeleri: `liste_<montaj>.csv` ve `liste_<montaj>.md`.
   - Komut sonunda `ekran modeli: kutu vekil model` yazarsa: Waveshare ekranın üretici STEP'i
     yok demektir, montajda kutu biçimli vekil kullanılır. Gerçek modeli görmek için
     `vendor/waveshare-5inch-hdmi-lcd.step` (Waveshare wiki: `5inch_HDMI_LCD_3D_Drawing.zip` →
     `5inch-hdmi-lcd-sku10563_asm.stp`) ve `vendor/raspberry-pi-5.step` (Waveshare wiki:
     `RaspberryPi5-step.zip`) dosyalarını koyun. `vendor/` ve `build/` git'e girmez.

Bu kılavuz hazırlanırken komut `main` dalında çalıştırıldı ve **51 dosya** üretti; elektronik tablası birleştirildikten sonra **56 dosya**, IR sensör tutucusu eklendikten sonra **58 dosya**, ön panel eklendikten sonra **69 dosya** üretir
(`elektronik_tablasi.stl/.step`, `montaj_kasa_ic.step`, `liste_kasa_ic.csv/.md`, `ir_sensor_tutucu.stl/.step` eklendi).

**3D animasyon:** `docs/pilmatik-atim-animasyonu.html` dosyasını tarayıcıda açın (internet
gerekmez). Pilin yolunu, ön paneli ve elektronik tablasını gösterir; "Ön panel" ve "yarı saydam"
kutularıyla içini görebilirsiniz. Model değişince sahneyi yenilemek için:

```bash
uv run --group cad python scripts/animasyon_guncelle.py
```

### 1.3 Basılacak parçalar

#### `main` dalı (güncel, birleştirilmiş)

Kaynak: `src/pilmatik_cad/parts/__init__.py` (`PARTS`), adetler/malzeme/renk `liste_*.md`
çıktısından, baskı yönü notları her parça modülünün açıklamasından.

| # | Dosya adı (`.stl`) | Ne | Adet | Malzeme / renk | M3 somun yuvası | Baskı yönü / destek |
|---|---|---|---:|---|---:|---|
| 1 | `tolerans_kuponu` | Tolerans deneme plakası (delik, geçme, heat-set, somun yuvası) | 1 | PLA / serbest | – | Desteksiz. **İlk basılacak parça.** |
| 2 | `tolerans_kuponu_dil` | Kuponun geçme dili | 1 | PLA / serbest | – | Kuponla aynı tablada, desteksiz. |
| 3 | `giris_agzi_govde` | Yarık giriş ağzı plakası + menteşe kulakları + rayı taşıyan yanaklar | 1 | PLA / serbest | 13 | Ön yüz tablada, yanaklar yukarı. Desteksiz. |
| 4 | `giris_kapagi` | Üstten menteşeli, içe açılan hafif ışık kapağı | 1 | PLA / serbest | 0 | Arka yüz tablada. Desteksiz. |
| 5 | `ray_ust` | Rayın üst bölümü (U kanal) | 1 | PLA / serbest | 0 | Ray yüzeyi tablada yatay (katman çizgileri kayma yönüne paralel). Desteksiz. |
| 6 | `ray_son` | Rayın son, daha yatık bölümü | 1 | PLA / serbest | 0 | `ray_ust` ile aynı. |
| 7 | `tabla` | V-beşikli devrilen tabla | 1 | PLA / **mat siyah** | 3 | Düz taban tablada, beşik yukarı. Desteksiz. |
| 8 | `tabla_yatagi` | Yan plakalar + ped duvarı + kapalı huni + servo oturağı (tek parça); sol plakada IR1'in iki LED deliği | 1 | PLA / **mat siyah** | 8 | **Ters** basılır (montajın üstü tablada). Desteksiz. |
| 9 | `servo_kelepcesi` | Servo flanşına bastıran plaka (2 × M3) | 1 | PLA / serbest | 0 | Desteksiz. |
| 10 | `oluk` | Tabladan hazneye inen dar oluk; sol duvarda IR2'nin iki LED deliği (sağdakiler ışık tuzağı) | 1 | PLA / serbest | 4 | Taban tablada, duvarlar dik. Desteksiz. |
| 11 | `iade_kanali` | İade ağzına inen kanal | 1 | PLA / serbest | 8 | Taban tablada, duvarlar dik. Desteksiz. |
| 12 | `iade_kanali_tavani` | İade kanalının tünel tavanı | 1 | PLA / serbest | 0 | Düz yatar, iç yüzü yukarı. Desteksiz. |
| 13 | `ekran_cercevesi` | Waveshare 5" HDMI LCD'yi yatay tutan çerçeve | 1 | PLA / serbest | 4 | Ön yüz tablada, arka yüz yukarı. Desteksiz. |
| 14 | `iskelet_sol_on` | İç iskelet, sol ön çerçeve | 1 | PLA / serbest | 6 | Dış yüz tablada. Desteksiz. |
| 15 | `iskelet_sag_on` | İç iskelet, sağ ön çerçeve | 1 | PLA / serbest | 6 | Dış yüz tablada. Desteksiz. |
| 16 | `iskelet_sol_arka` | İç iskelet, sol arka çerçeve (IR1 ve IR2 kart pencereleri + tutucu pedleri) | 1 | PLA / serbest | 14 | Dış yüz tablada. Desteksiz. |
| 17 | `iskelet_sag_arka` | İç iskelet, sağ arka çerçeve (servo penceresi) | 1 | PLA / serbest | 10 | Dış yüz tablada. Desteksiz. |
| 18 | `iskelet_kirisi` | Sol ve sağ çerçeveyi bağlayan kiriş | **2** | PLA / serbest | 16 (toplam) | Gövde tablada, flanşlar dik. Desteksiz. |
| 19 | `iskelet_ek_levhasi` | Ön ve arka çerçeveyi birleştiren ek levhası | **2** | PLA / serbest | 0 | Havşalı yüz yukarı. Desteksiz. |
| 20 | `kamera_kubbesi` | Camera Module 3 + LED kubbesi | 1 | PLA / **mat siyah** | 0 (M2 somun yuvaları var) | **Ters** basılır (kamera plakası tablada, açık yüz üstte). Desteksiz. LED teli yan kabartmadaki Ø3 delikten çıkar; difüzörü yapıştırmadan önce geçirin. |
| 21 | `kubbe_difuzoru` | LED önündeki ince ışık dağıtıcı plaka (0.8 mm) | **2** | PLA / **beyaz** | 0 | Düz yatar. İnce ve beyaz basılmalı; kubbedeki oyuğa yapıştırılır. |
| 22 | `ir_sensor_tutucu` | FC-51 IR modülünü iskeletin sol dış yüzünde tutan L braket (IR1 ve IR2 için aynı parça) | **2** (+1 IR3 için, öneri) | PLA / serbest | 1 (kart somunu, kanalda) | Yatağın alt yüzü tablada, flanş dik. Somun kanalı alttan açık. Desteksiz. |
| 23 | `on_panel_alt` | Ön panelin alt parçası: iade ağzı çentiği, "Pilmatik", okul, alan ve isim yazıları; iskeletin ön kenarına bağlanır | 1 | PLA / serbest | 0 | Arka yüz tablada, yazı yukarı. Desteksiz. |
| 24 | `on_panel_ust` | Ön panelin üst parçası: ekran penceresi, giriş ağzı, pil ve uyarı yazıları; ekran çerçevesini taşır | 1 | PLA / serbest | 0 | Arka yüz tablada, yazı yukarı. Desteksiz. |
| 25 | `on_panel_ek_levhasi` | Ön panelin alt ve üst parçasını arkadan birleştiren levha | **2** | PLA / serbest | 8 (toplam) | Somun yuvaları tablada. Desteksiz. |
| 26 | `on_panel_kancasi` | Ön paneli giriş ağzı plakasının arkasına tutan kanca | **2** | PLA / serbest | 2 (toplam) | Somun yuvası tablada. Desteksiz. |

Notlar:

- Kod ve notlara göre **bütün parçalar desteksiz basılacak şekilde** tasarlandı (sarkma ≤ 45°, kısa
  köprüler, düz taban; her modülde "İstisna yok" yazıyor). Dilimleyicide **destek kapalı** başlayın;
  doğrulama baskıda yapılacak.
- Mat siyah parçalar kameranın gördüğü yüzeylerdir (yansımayı azaltmak için).
- Ön panel dışındaki kasa panelleri (yan/üst/alt/arka panel, bakım kapağı, hazne, arka panel kelepçesi) **henüz
  modellenmedi** (notlarda #28/#29 olarak geçiyor); bu listede yoklar.

#### Elektronik tablası (`main`, 2026-12-15'te birleştirildi)

Yerel `wip/26-elektronik-tablasi` dalı güncel `main`'e birleştirildi; tabla artık birleştirme
yöntemini (`Params.joining`, varsayılan somun yuvası) izler. Ek olarak şunu üretir:

| Dosya adı (`.stl`) | Ne | Adet | Malzeme | M3 somun yuvası | Baskı yönü / destek |
|---|---|---:|---|---:|---|
| `elektronik_tablasi` | Pi 5, 40 pin klemens kartı, sigorta yuvası ve servo kapasitörünü taşıyan havalandırmalı dikey levha; iskeletin arka kenarına M3 ile bağlanır | 1 | **PETG** (ısıya dayansın diye) | 4 | Arka yüz tablada, her şey yukarı büyür. Klemens kartının 4 somun yuvası arka yüzden (tabla tarafından) açılır; somun baskıdan sonra arkadan takılır. Desteksiz (yalnız kısa köprüler). |

Elektronik tablasıyla ilgili uyarılar:

- **Somun yuvasına geçince vida boyları değişti:** klemens kartı vidaları **M3×8 → M3×14**,
  tablayı iskelete bağlayan vidalar **M3×10 → M3×18** (somundan tam geçen en kısa standart boy).
  Klemens vidasının ucu levhanın arka yüzünden ~0.9 mm taşar; arkada parça yok, sorun değil.
  Somun sayısı değişmedi (klemens için 4).
- **Klemens kartı = delikli plaket (karar 2026-12-15).** Hazır kart yerine 3×7 cm çift yüzlü
  delikli plaket kullanılır: plaketi **63.5 × 30 mm**'ye kesin (2.54 mm adımla 25 sütun × ~12
  sıra), dört köşesine kenarlardan **3.5 mm** içeride **Ø3.2** delik delin (delik merkezleri
  arası **56.5 × 23 mm**; plaketin kendi köşe delikleri genelde M3'e küçüktür). 2×20 erkek pin
  başlığı Pi'ye bakan uzun kenara, kenardan 11 mm (başlık ortası) içeriye, sol kenardan 32 mm
  ortalanacak şekilde lehimleyin; vidalı klemensleri karşı uzun kenara dizin (~50 mm, 5.08 mm
  adımla ~10 kutup: 5 V, 3.3 V, GND, servo, LED, buzzer, kapak sensörü, IR1/IR2/IR3 `OUT`; IR
  modüllerinin `VCC`'si 3.3 V kutbuna, `GND`'si GND kutbuna). Daha geniş/yüksek
  kart tabloya sığmaz: sol uç iskeletin arka çubuğuna, sağ uç sigorta yuvasına dayanır.
- Tablanın kodu eski ekrana (Touch Display 2) göre yazılmıştı: `electronics.py` hâlâ bir DSI kablo
  çıkışı (boş tutulan hacim) tanımlıyor. Bu yalnız boş hacimdir, levhanın şeklini değiştirmez;
  Waveshare ekran micro-HDMI ile bağlanır (ekran çerçevesi bölümü).
- `ekran_cercevesi` montajının yanında `montaj_kasa_ic.step` ve `liste_kasa_ic.*` de üretilir.
- `docs/proje-notlari.md` elektronik yerleşimini anlatmıyor; yerleşim yalnızca `electronics.py`
  açıklamasında ve `params.py` → `Electronics`/`Pi5` sınıflarında.

Elektronik yerleşimi (`electronics.py` açıklamasından, özet):

- Pi 5 yatay durur, bağlantı kenarı (USB-C, micro-HDMI, CSI) yukarıda, 40 pin başlık aşağıda.
- Pi, **4 × M2.5 dişi–dişi altıgen aralayıcı (8 mm)** üzerine oturur; aralayıcılar levhaya arkadan
  havşalı M2.5 vidayla, Pi aralayıcılara üstten M2.5 vidayla bağlanır (8 × M2.5×5).
- 40 pin başlığın altında **2 cm boşluk**: IDC şerit kablo aşağı/dışa çıkar, klemens kartının erkek
  başlığına iner; Active Cooler ve kamera/HDMI kablolarının üstünden geçmez.
- Klemens kartı Pi'nin altında, 4 M3 taşıyıcıya vidalanır. Servo kapasitörü klemens kartının
  yanında, sigorta yuvası Pi'nin sağ altında; kablo bağıyla sabitlenir.
- Havalandırma: altta giriş yarıkları (9 yarık, ≥ 400 mm²), çıkış üstte arka panelde.
- Kamera kablosu kubbeden çıkıp levhanın üstünden yayla CSI konnektörüne iner. Hesaplanan kablo
  yolu **≈ 181 mm** (konnektöre giriş payları dahil) → 200 mm kablo gergin kalır, **300 mm** alınır.

#### IR sensörleri: FC-51 / MH-B modülü (2026-12-15)

Seçilen sensör, fotoğraftaki **FC-51 / MH-B IR engel sensörü modülü** (LM393 karşılaştırıcı, mavi
trimpot, 3 pin `OUT GND VCC`, şeffaf IR LED + siyah alıcı). **3 adet gerekir:**

| Sensör | Yeri | Ne algılar | CAD'de |
|---|---|---|---|
| **IR1** | Tabla yatağının sol plakası | Tablaya nesne geldi (AI'ı başlatır) | Var |
| **IR2** | Oluğun sol duvarı | Pil hazneye düştü (puan bunu görünce yazılır) | Var |
| **IR3** | Hazne (kova ağzının üstü) | Hazne dolu (3–5 sn kesintisiz engel) | Hazne (#25) modellenince |

Yedek olarak 1 tane fazla alın (**öneri**): toplam **4**. Bu modüller genelde 5'li/10'lu paketle satılır.

Nasıl takılır (`src/pilmatik_cad/parts/ir_sensor.py`):

- Modül yansımalıdır (break-beam değil): iki LED de aynı kartta, kanalın **sol (−X) duvarındaki iki
  Ø5.2 delikten** içeri bakar. Deliklerin arası ~1.2 mm duvar etidir; vericinin ışığı duvarın
  içinden alıcıya sızmasın diye **iki ayrı delik** bırakıldı (tek oval delik açmayın).
- Kart LED'lere paraleldir; duvardan dışarı, iskeletin sol arka çerçevesindeki **dikdörtgen
  pencereden** geçer ve iskeletin dış yüzüne **2 × M3×12** ile bağlanan `ir_sensor_tutucu`'da
  durur (somunlar çerçevenin iç yüzündeki yuvalarda).
- Kart, tutucunun iki rayına oturur (alttaki lehim uçları yatağa değmez) ve kendi montaj
  deliğinden **M3×8** vidayla bağlanır; vida yataktaki **yarıktan** geçer, **M3 somun** yatağın
  altındaki altıgen kanala girer (kanalda kayar ama dönmez). Yarık sayesinde aynı tutucu IR1'de ve
  IR2'de kartı farklı derinlikte tutar: **kartı yarıkta, LED uçları duvar deliğinin içinde ve iç
  yüzden ~1 mm geride kalacak şekilde ileri itin**, sonra vidayı sıkın. LED'ler iç yüze taşarsa
  tabla onlara çarpar.
- **Ölçüler kumpasla ölçüldü (2026-12-15):** kart **32 × 14.5 mm**, LED'ler ve pinlerle toplam
  **45 mm**; LED ucu kart kenarından **9 mm**; montaj deliği LED tarafındaki kenardan **24.3 mm**,
  genişlikte ortada; iki LED gövdesi arası **2 mm** (merkezden merkeze 7 mm, duvardaki iki delik
  arasında ~1.8 mm et kalır). Bileşen yüksekliği (6.6 mm) satıcı ölçüsü. Başka bir partiden modül
  alırsanız ölçüleri `params.py` → `IRModule`'de düzeltip yeniden üretin.
- **Karşı duvar:** tabla yatağı zaten mat siyah. Oluğu mümkünse **mat siyah** basın (öneri):
  beyaz/parlak karşı duvar yansıyıp sensörü sürekli tetikleyebilir. Karşı duvardaki delikler
  ışık tuzağıdır, kapatmayın.
- **Kasa için not:** modülün pinleri ve dişi jumper başlığı iskeletin sol dış yüzünden ~**44 mm**
  dışarı taşar (IR1'de x ≈ −101 mm'ye kadar; iskelet dış yüzü x = −57). Sol yan panel (#28) bu
  boşluğu bırakmalı. Yer darsa pinleri 90° bükün ya da 90° açılı jumper kullanın (öneri).
- **IR3** için aynı tutucudan bir tane daha basın; yeri ve bağlantı delikleri hazne (#25)
  modellenince belirlenecek (öneri: kova ağzının üstünde, aşağı bakan; trimpotla ~3–4 cm eşik).

Ayar (trimpot, kurulumda; **öneri**): modülü 3.3 V'la besleyin, kanal boşken trimpotu yeşil "çıkış"
LED'i sönene kadar çevirin, sonra biraz daha geri alın. Tabladaki/oluktaki en küçük pil (AAA) ve
**siyah gövdeli bir pil** ile deneyin: ikisinde de yeşil LED yanmalı. Siyah pil yakalanmıyorsa
eşiği hassaslaştırın; boş kanalda yanıyorsa karşı duvar yansıyordur (siyah boya/bant).

#### Ön panel ve LCD'nin sabitlenmesi

Ön panel iki parçadır (birlikte 164 × 379 × 7 mm) ve daha önce basılmış hiçbir parçayı değiştirmez.
**Baskıda denenmedi.** Panel parçaları tablada 164 × 189.5 mm yer kaplar; etek/brim en çok 5 mm
olsun. Kabartma yazılar en üstteki 0.6 mm'dir: dilimleyicide **7.0 mm yükseklikte filament
değiştirirseniz** yazılar farklı renkte çıkar. Yazı metinleri `params.py` → `Texts` içindedir.

Montaj sırası (iç mekanizma toplanmış, yan paneller takılmamışken; bütün vidalar önden girer):

1. LCD'yi çerçeveye arkadan 4 × M2.5×6 vida + somunla bağlayın.
2. Alt ve üst paneli yüzüstü yan yana koyun; iki ek levhasını birleşim yerinin arkasına 8 × M3×12
   vida + somunla bağlayın.
3. Çerçeveyi üst panelin arkasına koyun, 4 × M3×12 vidayı önden geçirip çerçevenin kulaklarındaki
   4 somuna sıkın.
4. Paneli mekanizmanın önüne dayayın, iskeletin ön kenarındaki 4 somuna 4 × M3×16 vidayla bağlayın.
5. İki kancayı giriş ağzı plakasının iki yanından arkaya geçirip önden birer M3×12 vida + somunla
   sıkın. Kancalar ekrana dokunurken ve panel çekilirken üst parçayı sabit tutar.

HDMI fişinin başı panelin üst kenarından ~6 mm yukarıda kalır; üst panel bunu örtecek şekilde
çizilecek.

#### Kamera kubbesi düzeltmesi (2026-12-28)

Önceki sürümde LED cebi kubbenin iki yan duvarını deliyordu. Güncel `kamera_kubbesi` dosyasında cebin
arkası dıştan kabartmayla kapalı (2 mm et) ve LED teli için Ø3 mm delik var. Kubbeyi eski dosyadan
bastıysanız dışarıdan ışık girmesin diye deliği opak bantla kapatın ya da kubbeyi yeniden basın.
5–8 mm, yalnız dış brim kullanın (**öneri**; yeni sürüm baskıda denenmedi).

### 1.4 Önce tolerans kuponu, sonuçları `params.py`'ye işlemek

Notlardaki baskı sırası: **1) Tolerans kuponu → 2) Mekanizma düzeneği (ray + tabla + servo yuvası +
IR cepleri + oluk, kasasız iskelet) → 3) Kasa.**

1. `tolerans_kuponu.stl` ve `tolerans_kuponu_dil.stl` dosyalarını **aynı tablada, desteksiz**,
   asıl parçalarda kullanacağınız filament ve ayarlarla basın.
2. Plakadaki her deneme kabartma etiketlidir:
   - **M2 / M2.5 / M3:** vida geçiş delikleri, nominal + `+0.0 … +0.4` mm.
   - **HS:** M3 heat-set delikleri, Ø3.8 / 4.0 / 4.2 / 4.4 mm.
   - **SOMUN:** M3 somun yuvaları, anahtar ağzı 5.5 + `+0.0 … +0.4` mm.
   - **GEÇME:** dil kenardan yuvaya sürülür; yuva = dil genişliği + `+0.0 … +0.4` mm.
3. Deneyin: vidalar zorlamadan geçiyor mu, heat-set insert havya ile düz ve sağlam oturuyor mu,
   somun yuvaya sıkı ama elle giriyor mu, dil yuvada boşluksuz ama zorlamadan kayıyor mu.
4. Seçtiğiniz değerleri `src/pilmatik_cad/params.py` içine yazın:
   ```python
   @dataclass(frozen=True)
   class Tolerances:
       hole_clearance: float = 0.2          # vida deliği payı (mm)
       fit_clearance: float = 0.2           # geçme payı (mm)
       heat_set_hole_diameter: float = 4.0  # M3 heat-set delik çapı (mm)
       nut_clearance: float = 0.2           # somun yuvası payı (mm)
   ```
   Birleştirme yöntemi `Params.joining` alanındadır. **Karar (2026-12-11): somun yuvası**
   (`JoiningMethod.NUT_TRAP`, varsayılan). Heat-set insert kullanılmıyor; HS satırını denemeniz
   gerekmez. Plastiğe doğrudan vida da atılmaz.
5. Parçaları yeniden üretin (`uv run python -m pilmatik_cad`), kontrolleri çalıştırın
   (Bölüm 3.10) ve seçilen değerleri `docs/proje-notlari.md`'ye yazın.

> **Kupon sonucu (2026-12-14): varsayılan paylar doğrulandı.** Kupon basıldı; M3 vidalar
> **Ø3.2** deliklerden (M3 + 0.2) rahat geçti, M3 somunlar **5.7 mm** anahtar ağızlı yuvalara
> (5.5 + 0.2) düzgün ve sıkı oturdu. `Tolerances` varsayılanları (`hole_clearance = 0.2`,
> `nut_clearance = 0.2`) olduğu gibi kalır; `params.py`'yi değiştirmeye ve parçaları yeniden
> üretmeye gerek yok. Başka bir yazıcı veya filamentle basarsanız kuponu yeniden deneyin.

### 1.5 Baskı ayarları

| Ayar | Değer | Kaynak |
|---|---|---|
| Yazıcı | Zaxe X1 (200×200×220 mm) | `proje-notlari.md`, `params.py` |
| Malzeme | **PLA** (mekanizma, iskelet, çerçeve, kubbe); **PETG** elektronik tablası (elektronik bölmesi) | `parts/__init__.py`, `proje-notlari.md` ("Elektronik bölmesi PETG, dış parçalar PLA olabilir") |
| Renk | Mat siyah: `tabla`, `tabla_yatagi`, `kamera_kubbesi`. Beyaz: `kubbe_difuzoru`. Diğerleri serbest. | `parts/__init__.py` |
| Destek | **Kapalı** (parçalar desteksiz tasarlandı) | Parça modülleri, `proje-notlari.md` |
| Yön | STL'deki yön (taban z=0); döndürmeyin | `README.md` |
| Nozul | 0.4 mm | **öneri (repoda yok)** |
| Katman yüksekliği | 0.2 mm; `kubbe_difuzoru` (0.8 mm) için 0.1–0.2 mm (0.8 mm'ye tam bölünsün) | **öneri (repoda yok)** |
| Duvar (çevre) | 3–4 çevre (≥ 1.2 mm); somun yuvalarının etrafı dolu olsun | **öneri (repoda yok)** |
| Üst/alt katman | 4–5 katman | **öneri (repoda yok)** |
| Doluluk (infill) | %25–30 (gyroid/grid); iskelet ve tabla yatağı gibi taşıyıcı parçalarda %30–40 | **öneri (repoda yok)** |
| Tabla yapışması | Etek (skirt); gerekirse brim (kod 10 mm pay bırakıyor) | Pay: `params.py`; brim kararı **öneri** |
| Sıcaklık | PLA ~200–215 °C nozul / 60 °C tabla; PETG ~230–245 °C / 70–80 °C (filament etiketine bakın) | **öneri (repoda yok)** |
| Difüzör | Beyaz, ince (0.8 mm), ışığı geçirsin; doluluk %100 | Kalınlık/renk: `params.py`; %100 **öneri** |

### 1.6 Satın alınacak bağlantı elemanları ve parçalar (BOM)

Aşağıdaki listeler `uv run python -m pilmatik_cad` çıktısındaki `liste_*.md` dosyalarından alındı.

**Mekanizma düzeneği (`liste_mekanizma_duzenegi.md`, `main`):**

| Öğe | Adet |
|---|---:|
| M3 somun (DIN 934, anahtar ağzı 5.5 mm, kalınlık 2.4 mm) | 90 |
| M3×8 vida (DIN 912) — IR kartı → tutucu | 2 |
| M3×12 vida (DIN 912, silindir başlı imbus) | 8 |
| M3×14 vida (DIN 912) | 8 |
| M3×16 vida (DIN 912) | 22 |
| M3×18 vida (DIN 912) | 16 |
| M3×20 vida (DIN 912) | 1 |
| M3×22 vida (DIN 912) | 8 |
| M3×50 vida (DIN 912) | 4 |
| M3×90 vida (DIN 912) — giriş kapağı menteşe mili | 1 |
| M2×6 vida (DIN 912) + M2 somun (DIN 934) — kamera | 4 + 4 |
| MG90S servo | 1 |
| Raspberry Pi Camera Module 3 (standart) | 1 |
| Raspberry Pi 5 kamera kablosu (Standard–Mini, 22→15 pin, **300 mm**) | 1 |
| IR engel sensörü modülü (FC-51 / MH-B, LM393, 3.3–5 V) | 2 (IR1, IR2; IR3 hazneyle +1) |
| 5 V LED şerit (8 mm geniş, 50 mm'ye kesilir) | 2 |
| Fırça conta şeridi (iade ağzı) | 1 |
| Köpük ped (EVA, 60×22×3 mm) | 1 |

**Ekran çerçevesi (`liste_ekran_cercevesi.md`, `main`):**

| Öğe | Adet |
|---|---:|
| Waveshare 5inch HDMI LCD (800×480, rezistif dokunmatik) | 1 |
| micro HDMI → HDMI kablo (HDMI ucu 90° açılı, kablo arkaya) | 1 |
| Dişi-erkek jumper kablo, 8 tel (ekran 26 pin başlık → klemens kartı) | 1 |
| M2.5×6 vida (DIN 912) + M2.5 somun (DIN 934) | 4 + 4 |
| M3 somun (DIN 934) | 4 |

**Ön panel (`liste_on_panel.md`; bu liste ekran çerçevesinin öğelerini de içerir):**

| Öğe | Adet |
|---|---:|
| M3×12 vida (DIN 912): 4 ekran çerçevesi, 8 ek levhası, 2 kanca | 14 |
| M3×16 vida (DIN 912): iskelet | 4 |
| Ek M3 somun (DIN 934): 8 ek levhası, 2 kanca | 10 |

**Elektronik tablası ile gelen ekler (`liste_kasa_ic.md` ile `liste_mekanizma_duzenegi.md` farkı):**

| Öğe | Adet |
|---|---:|
| Raspberry Pi 5 + Raspberry Pi Active Cooler | 1 + 1 |
| GPIO klemens kartı: 3×7 cm çift yüzlü delikli plaket (pertinaks) + 2×20 erkek pin başlık + 5.08 mm adımlı vidalı klemens (~10 kutup) | 1 + 1 + ~5 adet 2'li klemens |
| 40 pin IDC şerit kablo, dişi–dişi (15 cm) | 1 |
| M2.5 altıgen aralayıcı (dişi–dişi, 8 mm) + M2.5×5 vida | 4 + 8 |
| Ek M3 somun | +4 (toplam 94, ekran çerçevesi hariç) |
| Ek M3×14 vida (klemens kartı → tabla) / ek M3×18 vida (tabla → iskelet) | +4 / +4 |
| Elektrolitik kapasitör (470–1000 µF, ≥ 10 V, Ø10×20 mm) | 1 |
| Sigorta yuvası (3–4 A, 5×20 mm) ve sigorta | 1 |

Toplam M3 somun (mekanizma + ekran çerçevesi + ön panel + elektronik tablası): **108**; IR3 tutucusuyla
~111 olur. 100'lük paket yetmez, yedekle birlikte ~125 somun alın (**öneri**). Somunlar parçanın öbür yüzündeki altıgen yuvaya elle (gerekirse
vidayla çekerek) oturtulur; havya gerekmez. Vida boyları somundan tam geçecek en kısa standart
boydur. Elektronik tablası somun yuvasına göre yeniden üretildi (2026-12-15): heat-set'teki
M3×8 / M3×10 vidalar M3×14 / M3×18 oldu.

#### Vida ve somun alışveriş listesi (boy boy)

Her boy ayrı satırdadır; alışverişte bu tabloyu kullanın. Vidalar DIN 912 (silindir başlı imbus),
somunlar DIN 934 (altıgen).

| Ölçü | Nerede | Mekanizma + ekran çerçevesi + ön panel | + elektronik tablası | Toplam |
|---|---|---:|---:|---:|
| **M3×8** vida | IR kartı → tutucu (IR1, IR2) | 2 | – | **2** |
| **M3×12** vida | Mekanizma (8); IR tutucu → iskelet dahil (4); ön panel (14) | 22 | – | **22** |
| **M3×14** vida | Mekanizma; klemens kartı → elektronik tablası | 8 | 4 | **12** |
| **M3×16** vida | Mekanizma (22); ön panel → iskelet (4) | 26 | – | **26** |
| **M3×18** vida | Mekanizma; elektronik tablası → iskelet | 16 | 4 | **20** |
| **M3×20** vida | Mekanizma | 1 | – | **1** |
| **M3×22** vida | Mekanizma | 8 | – | **8** |
| **M3×50** vida | İade kanalı tavanı | 4 | – | **4** |
| **M3×90** vida | Giriş kapağı menteşe mili | 1 | – | **1** |
| *M3 vida toplamı* | | *88* | *8* | ***96*** |
| **M3 somun** (anahtar ağzı 5.5 mm, 2.4 mm kalın) | Mekanizma 90 (IR tutucu 6 dahil) + ekran çerçevesi 4 + ön panel 10 | 104 | 4 | **108** |
| **M2.5×5** vida | Pi 5 → aralayıcı (havşalı, levha arkasından) | – | 8 | **8** |
| **M2.5×6** vida | Ekran (Waveshare) → çerçeve | 4 | – | **4** |
| **M2.5 somun** | Ekran (Waveshare) | 4 | – | **4** |
| **M2.5 altıgen aralayıcı**, dişi–dişi, **8 mm** | Pi 5 altı | – | 4 | **4** |
| **M2×6** vida | Camera Module 3 → kamera kubbesi | 4 | – | **4** |
| **M2 somun** | Camera Module 3 | 4 | – | **4** |

Ekran çerçevesini ön panele bağlayan 4 vida **M3×12**'dir (önceki "16–20 mm" tahmini geçersiz). IR3 tutucusu (hazneyle gelecek) için ayrıca 1 × M3×8 + ~2 × M3×12 +
3 somun ayırın (**öneri**; hazneye bağlanan vidaların boyu hazne modellenince belli olur).
Her kalemden %10 yedek almanız önerilir.

> **M2 ve M2.5 vidaların yerine M3 kullanılamaz.** Sorun basılan parçada değil, kartların kendi
> montaj deliklerinde:
>
> - **Raspberry Pi 5** montaj delikleri yaklaşık **Ø2.7 mm**: M3 (3 mm) geçmez, **M2.5 şart**.
> - **Camera Module 3** montaj delikleri yaklaşık **Ø2.2 mm**: M3 hiç girmez, **M2 şart**.
>
> Kartların deliklerini matkapla büyütmeyin; bakır yollara ve bileşenlere zarar verebilir.
> Tek tek vida bulmak zorsa hazır kit alın (**öneri**): **"Raspberry Pi M2.5 aralayıcı seti"**
> (aralayıcı, vida ve somun birlikte gelir; 8 mm dişi–dişi aralayıcı ve M2.5×5 / M2.5×6 vida
> içerdiğinden emin olun) ve **"M2 vida somun seti"** (M2×6 vida + M2 somun). Robotistan,
> Direnc.net ve Trendyol'da bulunur.

**Notlardaki diğer satın alma listesi (`docs/proje-notlari.md`, "Açık sorular"):** High Endurance
microSD, 470–1000 µF kapasitör, AO3400A MOSFET + SOT-23→DIP çevirici (ya da delikli logic-level
MOSFET), BC547/2N2222 NPN, 1N4148 diyot, dirençler (10 kΩ en az 6 adet; 220–330 Ω; 1 kΩ), kısa
USB-A uzatma, metal kova (Ø130×180 mm varsayıldı ⚠), anahtarlı çoklu priz, Raspberry Pi RTC
Battery (ML2020, JST), **FC-51 / MH-B IR engel sensörü modülü ×3** (IR1, IR2, IR3; 2026-12-15 kararı, break-beam'in
yerine; CAD listesinde 2 tane var çünkü IR3 hazneyle gelecek) + her biri için **3 telli dişi–dişi
jumper** (klemens kartına; uzunluk kablo yoluna göre, ~20–30 cm **öneri**), panel DC jak 5.5×2.1 mm,
5 V hattı için sigorta + yuva (3–4 A), aktif 5 V buzzer, bakım kapağı mikro anahtarı, anahtarlı
kamlı kilit, resmi 27 W USB-C adaptör, 5 V 3 A yardımcı adaptör.

---

## Bölüm 2 — Raspberry Pi 5 kurulumu

### 2.1 İşletim sistemini yazmak

1. Bilgisayara **Raspberry Pi Imager** kurun.
2. Cihaz: **Raspberry Pi 5**. İşletim sistemi: **Raspberry Pi OS (64-bit)** — Bookworm, masaüstlü
   sürüm (kiosk tarayıcı için masaüstü gerekir). Depolama: **High Endurance microSD** (notlardaki karar).
3. "Ayarları düzenle" (OS customisation) ekranında (**öneri**):
   - Kullanıcı adı/şifre (örn. `pilmatik`), makine adı (örn. `pilmatik`).
   - **SSH'yi açın** (notlar: güncellemeyi geliştirici dizüstünden SSH ile yapar).
   - Kurulum sırasında internet için Wi-Fi bilgisi; saat dilimi `Europe/Istanbul`, klavye `tr`.
4. Kartı yazın, Pi'ye takın.

### 2.2 İlk açılış ve güncelleme

1. İlk açılışta ekran henüz çalışmayabilir (Bölüm 2.4). İlk kurulumu normal bir HDMI monitörle ya da
   SSH ile yapmak en kolayıdır (**öneri**).
2. Güncelleyin:
   ```bash
   sudo apt update
   sudo apt full-upgrade -y
   sudo reboot
   ```
3. Saat: Pilmatik okulda **offline** çalışır, NTP yok. Pi 5'in RTC yuvasına **Raspberry Pi RTC Battery
   (ML2020)** takılır. ML2020'yi şarj ettirmek için `config.txt`'ye `dtparam=rtc_bbat_vchg=3000000`
   eklenir (Bölüm 2.3). İnternet varken saat NTP ile doğru gelir; sonra RTC tutar. Elle ayar için
   (**öneri**): `sudo date -s "2026-12-08 10:00:00"` ve `sudo hwclock --systohc`.
4. Notlardaki öneriler (kesin karar değil): `log2ram` (logları RAM'de tutup SD'yi korumak),
   ileride salt-okunur kök (overlayfs).

### 2.3 `/boot/firmware/config.txt`

Dosyayı açın: `sudo nano /boot/firmware/config.txt`. En sondaki `[all]` bölümüne ekleyin:

```ini
[all]
# Kamera (Camera Module 3) — Raspberry Pi OS'ta zaten varsayılan
camera_auto_detect=1

# Waveshare 5" HDMI LCD dokunmatiği (XPT2046 / ADS7846, SPI)
# penirq=26: Waveshare'in varsayılanı 25'tir; GPIO25 kapak sensörüne ayrıldığı için 26'ya taşındı
dtparam=spi=on
dtoverlay=ads7846,cs=1,penirq=26,penirq_pull=2,speed=50000,keep_vref_on=0,swapxy=0,pmax=255,xohms=150,xmin=200,xmax=3900,ymin=200,ymax=3900

# Servo için donanım PWM, GPIO12 (PCA9685 kullanılırsa gerekmez)
dtoverlay=pwm,pin=12,func=4

# RTC pili (ML2020) şarjı
dtparam=rtc_bbat_vchg=3000000
```

Açıklamalar:

- `ads7846` satırı Waveshare wiki'sindeki satırdır; tek fark `penirq=25` yerine **`penirq=26`**
  (proje kararı). Parametreler Waveshare'in yayımladığı satırla aynıdır (varsayım: bu kılavuz
  Waveshare belgesine çevrimdışı karşılaştırıldı). ⚠ Pi 5'te denenmedi.
- `dtoverlay=pwm,pin=12,func=4`: notlara göre Pi 5 çekirdek kaynağından doğrulandı (`func=4` GPIO12'de
  `pwm0` olur; `func=0` yanlıştır). ⚠ Donanımda denenmedi. Not: `docs/research/` dosyasında eski bir
  öneri olarak `dtoverlay=pwm-2chan,...` geçer; güncel karar `proje-notlari.md`'deki `pwm` satırıdır.
- Değişiklikten sonra `sudo reboot`.

### 2.4 Ekran: Waveshare 5inch HDMI LCD — **HENÜZ TEST EDİLMEDİ (Pi 5'te)**

> ⚠ Waveshare ürün sayfası Pi 5'i uyumlu listesinde saymıyor. HDMI görüntüsü ve `ads7846`
> dokunmatiği Pi 5'te kurulumda denenecek. Aşağıdaki adımlar plandır.

Kesinleşen donanım (notlar ve `params.py`):

- Waveshare 5inch HDMI LCD (SKU 10563, Rev3.1), **800×480**, rezistif dokunmatik (XPT2046, SPI),
  **yatay** monte edilir. Arka ışık açıkken 5 V'ta ~235 mA.
- **Görüntü:** HDMI üzerinden. Pi 5'te tam boy HDMI yok, **micro-HDMI** var: **micro HDMI → HDMI kablo,
  HDMI ucu 90° açılı, ~30 cm**. Kutudan çıkan U adaptör kullanılmaz (ekran Pi'nin üstüne takılmıyor).
  Kabloyu Pi'nin **HDMI0** portuna (USB-C'ye yakın olan) takın (**öneri**; `HDMI-A-1` adı bu porta karşılık gelir — varsayım).
- **Dokunmatik + 5 V besleme:** ekranın arkasındaki 26 pin dişi başlıktan.

#### Neden ekran Pi'nin üstüne takılmıyor ve IRQ teli neden taşınıyor?

Waveshare ekran normalde Pi'nin GPIO başlığına doğrudan takılır ve dokunmatik kesme (TP_IRQ) hattı
için **fiziksel pin 22 = GPIO25**'i kullanır. Pilmatik'te:

1. Pi'nin 40 pin başlığına **40 pin IDC dişi–dişi şerit kablo** takılır; kablo tüm pinleri kaplar ve
   kasa duvarındaki **vidalı klemens kartına (breakout)** gider. Pi'nin üstüne HAT/ekran takılmaz.
2. Ekran klemens kartına **8 telli dişi–erkek jumper** ile bağlanır (yalnızca gereken 8 tel).
3. **GPIO25 kapak sensörüne ayrıldı.** Bu yüzden ekranın TP_IRQ teli klemens kartında pin 22'ye değil,
   **fiziksel pin 37 = GPIO26**'ya bağlanır; `config.txt`'de de `penirq=26` yazılır.

Ekran başlığı → klemens kartı (Pi'nin fiziksel pini):

| Ekran sinyali | Ekran başlığı pini | Pi fiziksel pin | Pi GPIO |
|---|---:|---:|---|
| 5 V | 2 | 2 | — |
| GND | 6 | 6 | — |
| 3.3 V | 1 | 1 | — |
| TP_SI (MOSI) | 19 | 19 | GPIO10 (SPI0 MOSI) |
| TP_SO (MISO) | 21 | 21 | GPIO9 (SPI0 MISO) |
| TP_SCK | 23 | 23 | GPIO11 (SPI0 SCLK) |
| TP_CS | 26 | 26 | GPIO7 (SPI0 CE1) — `cs=1` |
| **TP_IRQ** | **22** | **37** | **GPIO26** (Waveshare varsayılanı GPIO25/pin 22 — kullanılmaz) |

#### Çözünürlük gelmezse

Bookworm'da Pi 5 KMS sürücüsü kullanır; ekran 800×480'i kendiliğinden bildirmezse
`/boot/firmware/cmdline.txt` dosyasına (tek satırlık dosyadır, **aynı satırın sonuna**, boşlukla) ekleyin:

```
video=HDMI-A-1:800x480@60
```

Waveshare wiki'sindeki eski `hdmi_group=2`, `hdmi_mode=87`, `hdmi_cvt 800 480 60 6 0 0 0`,
`hdmi_drive=1` satırları eski (KMS öncesi) yöntem içindir; Pi 5 + Bookworm'da etkili olmayabilir
(**varsayım**, repoda yok). Önce `cmdline.txt` yöntemini deneyin.

#### Dokunmatik testi ve kalibrasyon (öneri, repoda yok)

```bash
ls /dev/spidev0.*                         # SPI açık mı
dmesg | grep -i ads7846                   # sürücü yüklendi mi
sudo apt install -y evtest
sudo evtest                               # "ADS7846 Touchscreen" seçin, ekrana dokunun
```

- Eksenler ters/kaymışsa önce `ads7846` satırındaki `swapxy`, `xmin/xmax/ymin/ymax` değerleriyle
  oynayın. Notlar: "İlk kurulumda kalibre edilir"; rezistif ekran parmakla basınç ister, çoklu
  dokunma yoktur.
- Arka ışık anahtarı ekranın yan tarafında, **ON** konumunda olmalı.

### 2.5 Kamera: Raspberry Pi Camera Module 3 (standart)

- Kamera: **Camera Module 3, standart sürüm** (NoIR değil, Wide değil).
- Kablo: kamera kutusundan çıkan 15↔15 kablo Pi 5'e **takılmaz**. Ayrıca alınır: **"Raspberry Pi 5
  Camera Cable", Standard–Mini, 22 pin → 15 pin, 300 mm**. Proje, kubbeden Pi'nin CSI konnektörüne
  kablo yolunu **≈ 181 mm** hesapladı; 200 mm kablo gergin kalır.
- Ekran kablosu (DSI) kamera için kullanılmaz.
- `config.txt`: `camera_auto_detect=1` (varsayılan).

Test:

```bash
rpicam-hello --list-cameras          # imx708 görünmeli (varsayım: CM3 sensör adı)
rpicam-hello -t 5000                 # 5 sn önizleme
rpicam-still -o test.jpg             # fotoğraf
# Notlardaki sabit odak (öneri değerleri: AfMode=Manual, LensPosition≈8.0 ≈ 12.5 cm):
rpicam-still --autofocus-mode manual --lens-position 8.0 -o odak.jpg
```

Kamera odağı notlara göre otomatik odak kapalı, `LensPosition≈8.0` dioptri; lens–tabla mesafesi
14–15 cm. Pozlama ve beyaz dengesi de sabitlenecek. ⚠ Prototipte kontrol edilecek.

### 2.6 GPIO / kablolama

Kaynaklar: LED (GPIO23), buzzer (GPIO24), servo (GPIO12), kapak sensörü (GPIO25) ve ekran pinleri
`main` dalındaki `docs/proje-notlari.md`'den. **IR1/IR2/IR3 için GPIO17/27/22 yalnızca
`docs/research/pi5-donanim-eksikler.md` §9.2 tablosunda geçiyor**; notlarda IR pin numarası
yazmıyor, bu yüzden bu üç pin araştırma önerisi olarak kabul edilmeli (⚠ kesin karar değil).
IR sensörü 2026-12-15'te **FC-51 / MH-B modülü** oldu (break-beam değil); aşağıdaki IR satırları
buna göre. `wip/26-elektronik-tablasi`
dalından gelen elektronik tablası pin planını değiştirmedi. **Yazılımda hiçbir pin sabiti yok**
(gerçek donanım adaptörü yazılmadı).

| Sinyal | GPIO | Fiziksel pin | Yön | Notlar |
|---|---|---:|---|---|
| IR1 — tablanın üstü (nesne geldi) | GPIO17 | 11 | Giriş | FC-51 `OUT`. Nesne varken **LOW**. Modülün kendi 10 kΩ pull-up'ı VCC'ye (3.3 V) bağlı: **harici pull-up gerekmez.** Servo dönerken yok sayılır. |
| IR2 — hazneye düşüş | GPIO27 | 13 | Giriş | FC-51 `OUT`, nesne varken LOW. ~10 ms düşüş: yazılımda polling değil **kenar kesmesi** (düşen kenar). Puan yalnızca bunu görünce. |
| IR3 — hazne dolu | GPIO22 | 15 | Giriş | FC-51 `OUT`, nesne varken LOW. 3–5 sn kesintisiz LOW = "dolu" (yazılımda varsayılan 4 sn; düşen pilin anlık geçişi sayılmaz). |
| Servo sinyali (MG90S) | GPIO12 | 32 | Çıkış, donanım PWM0 | `dtoverlay=pwm,pin=12,func=4`. GPIO12–GND arası **10 kΩ pull-down**. Servo besleme yardımcı 5 V'tan; klemens yanında 470–1000 µF ≥ 10 V kapasitör. |
| LED MOSFET gate (AO3400A) | GPIO23 | 16 | Çıkış | GPIO23–Gate **220–330 Ω** seri, Gate–GND **10 kΩ** pull-down. LED tam açık, PWM ile kısılmaz. |
| Buzzer (aktif 5 V) | GPIO24 | 18 | Çıkış | BC547/2N2222 NPN + **1 kΩ** baz direnci. Buzzer 5 V'u yardımcı 5 V hattından; uçlarına ters 1N4148. |
| Kapak sensörü (mikro anahtar) | GPIO25 | 22 | Giriş | **3.3 V'a harici 10 kΩ pull-up.** Kapak kapalı = basılı, NO kontak GND'ye → LOW. Açık/kablo kopuk → HIGH (arıza güvenli). |
| Ekran dokunmatik IRQ | GPIO26 | 37 | Giriş | `penirq=26`, `penirq_pull=2` (overlay iç pull-up). |
| Ekran dokunmatik SPI | GPIO10 / 9 / 11 / 7 | 19 / 21 / 23 / 26 | SPI0 | MOSI / MISO / SCLK / CE1. |
| Ekran 5 V / GND / 3.3 V | — | 2 / 6 / 1 | Güç | Jumper ile klemens kartından. |
| IR modülleri `VCC` | — | **3.3 V** (pin 17) | Güç | Üç modülün VCC'si klemens kartında 3.3 V kutbunda birleşir. **Asla 5 V'a bağlamayın** (OUT da 5 V olur, GPIO yanar). `GND` ortak GND'ye. |
| 3.3 V (pull-up'lar, IR modülleri) | — | 1 / 17 | Güç | Pin 1 ekranla paylaşılır; IR modülleri pin 17'den (öneri). |
| GND | — | 9, 14, 20, 25, 30, 34, 39 | — | Yardımcı 5 V adaptörün GND'si Pi GND'sine **ortak** bağlanır. |

Önemli kurallar:

- **Pi 5 GPIO pinleri 5 V'a dayanıklı değil.** FC-51'in `OUT` ucu kendi kartındaki 10 kΩ ile
  `VCC`'ye çekilir; bu yüzden modül **yalnız 3.3 V ile beslenir** (modül 3.3–5 V çalışır). Önceki
  "LM393'lü modül alınmaz" uyarısının yerine geçer: 3.3 V beslemeyle güvenlidir. Bağlamadan önce
  `OUT`'u multimetreyle ölçün: boşta ≈ 3.3 V, elinizi yaklaştırınca ≈ 0 V olmalı; 3.3 V'u aşarsa
  bağlamayın.
- Akım: modül başına ~10–20 mA (IR LED + iki gösterge LED'i; **varsayım**, ölçün). Üçü birlikte
  ~60 mA'in altında kalır.
- Ayrılan diğer pinler (araştırma dosyası, öneri): GPIO2/3 (I²C, olası PCA9685), GPIO13 (yedek PWM),
  GPIO18–21 (olası I²S ses) boş bırakılır. SPI0 açılınca GPIO8 (pin 24, CE0) de SPI'ye geçer; planda
  kullanılmıyor.

Bulunan çelişkiler / dikkat:

1. **GPIO25 çakışması:** Waveshare varsayılan TP_IRQ = GPIO25 = kapak sensörü. Çözüm: IRQ teli pin 37
   (GPIO26), `penirq=26`. Ekran Pi'ye doğrudan takılırsa bu çakışma geri gelir — takılmamalı.
2. **Pull-up:** `docs/research/` §9.2 IR girişleri için "dahili pull-up", eski notlar **harici
   4.7–10 kΩ** diyordu (break-beam için). FC-51'in kartında 10 kΩ pull-up zaten var; IR girişlerine
   ayrıca direnç takmayın. Pi'nin iç pull-up'ını kapalı (ya da açık, fark etmez) bırakabilirsiniz.
3. **LED gate direnci:** araştırma dosyası 100 Ω / 100 kΩ, güncel notlar 220–330 Ω / 10 kΩ. Notları uygulayın.
4. **Buzzer sürücüsü:** araştırma dosyası MOSFET, güncel notlar NPN (BC547/2N2222). Notları uygulayın.
5. **Servo sigortası:** araştırma dosyası 2 A, güncel notlar 3–4 A (adaptör 5 V 3 A). Notları uygulayın.
6. **PWM overlay:** araştırma `pwm-2chan`, güncel notlar `pwm,pin=12,func=4`.
7. **Pin 1 (3.3 V)** hem ekrana hem pull-up'lara gidiyor; klemens kartında 3.3 V'u pin 17'den de alın (öneri).
8. **CAD listesi 2 IR modülü** (IR1, IR2) sayıyor; notlar 3 istiyor — IR3 hazne modeliyle gelecek.
9. **Algılama türü:** araştırma dosyası (§5) düşen küçük pil için break-beam önermişti; FC-51
   yansımalıdır. Siyah gövdeli piller daha az yansıtır, trimpot ayarı ve mat siyah karşı duvar
   önemlidir. Prototipte AAA ve siyah pil ile denenecek (⚠).

### 2.7 Güç

Notlardaki karar: Pilmatik **220 V şebekeye takılı** çalışır, pil/powerbank ile çalışmaz.
Kasanın içine 220 V girmez.

| Hat | Kaynak | Ne besler |
|---|---|---|
| Pi hattı | **Resmi Raspberry Pi 27 W USB-C adaptör (5.1 V / 5 A)** | Pi 5, ekran (GPIO 5 V'tan, ~235 mA), kamera, IR modülleri (3.3 V'tan), USB bellek |
| Yardımcı hat | **5 V 3 A** hazır kapalı kasalı adaptör, panel DC jak 5.5×2.1 mm, **3–4 A sigorta** | Servo, LED şerit, buzzer |

- "Pi 5 için 5 V 5 A USB-C" gereksinimi ile notlar uyumlu: resmi 27 W adaptör tam olarak 5.1 V 5 A
  verir. Başka bir USB-C adaptör (5 A PD profili olmayan) kullanılırsa Pi USB akımını kısar
  (varsayım; Raspberry Pi'nin genel davranışı).
- USB-C kablosu panel uzatması olmadan, arka paneldeki iki parçalı kelepçeden geçip **doğrudan
  Pi'ye** takılır (panel tipi USB-C uzatma voltaj düşürür, 5 A profilini bozabilir).
- İki adaptör kasanın **dışında**, kasanın arkasına sabitlenmiş anahtarlı çoklu prizde durur.
- Yardımcı adaptörün GND'si Pi GND'si ile ortak.
- Güvenli kapatma: yönetici ekranındaki "Kapat" (şu an mock'ta yalnız uygulamayı durdurur, Bölüm 3) ve
  Pi 5'in kart üstü güç düğmesi (kısa basış = düzgün kapanma), bakım kapağının arkasından erişilir.
- Isı: **Active Cooler** takılır.

---

## Bölüm 3 — Uygulamayı kurma ve çalıştırma

### 3.1 Önce bilin: yazılım şu an yalnızca sahte (mock) donanımla çalışır

`main` dalındaki yazılımda donanım adaptörü olarak **yalnızca** `src/pilmatik/adapters/mock.py` var:

- `MockHardware`: tabla konumunu ve buzzer'ı yalnızca bellekte tutar (servo sürmez).
- `MockCamera`: kamera açmaz, AI çalıştırmaz; klavyeden seçilen etiketi 5 kare için döndürür.
- `MockSistem`: "Kapat" Pi'yi kapatmaz, **yalnızca uygulamayı durdurur**.
- `MockUsb`: bir klasörü USB bellek gibi kullanır.
- `SystemClock`: saat ayarını yalnız uygulama içinde (fark olarak) tutar; **işletim sistemi saatini
  ve RTC'yi değiştirmez**, uygulama yeniden başlayınca ayar kaybolur.

Kodda GPIO, `gpiozero`/`lgpio`, `picamera2`, servo/PWM, LED, NCNN çıkarımı **yok**. LED için bir
port bile tanımlı değil. Yani **gerçek IR sensörleri, kamera, servo, LED, buzzer ve kapak sensörü
yazılıma henüz bağlanmadı**; Pi'de uygulama ekranda çalışır ama pil atınca tepki vermez.
Sensör olayları klavyeden taklit edilir (Bölüm 3.5).

Not: `feat/yazilim-v1` dalı ayrı ve birleştirilmemiş bir paralel yazılım denemesidir (farklı dosya
yapısı: `arayuz.py`, `cekirdek.py` …). Bu kılavuz yalnızca `main`'deki birleştirilmiş yazılımı anlatır.

### 3.2 Pi'ye kurulum

1. uv'yi kurun (uv'nin resmi kurulum betiği; repoda yazmıyor):
   ```bash
   curl -LsSf https://astral.sh/uv/install.sh | sh
   source ~/.bashrc     # ya da yeni terminal açın; uv ~/.local/bin altına kurulur
   ```
2. Depoyu klonlayın:
   ```bash
   cd ~
   git clone https://github.com/muratti32/pilmatik.git
   cd pilmatik
   ```
   (Depo özelse önce `gh auth login` ya da SSH anahtarı gerekir — varsayım.)
3. Bağımlılıkları **CAD olmadan** kurun:
   ```bash
   uv sync --no-default-groups
   ```
   Bu yalnızca `nicegui` kurar (build123d ve dev araçları kurulmaz). `.python-version` 3.12 istediği
   için uv Python 3.12'yi indirir (Bookworm'un sistem Python'u 3.11); bu adımda **internet gerekir**.

### 3.3 Uygulamayı başlatmak

```bash
cd ~/pilmatik
uv run pilmatik
# eşdeğeri:
uv run python -m pilmatik
```

- Web arayüzü (NiceGUI): **http://localhost:8080** (`app.py`: `ui.run(title="Pilmatik", port=8080,
  show=False, dark=True)`). Tarayıcı kendiliğinden açılmaz (`show=False`); Chromium'da açın.
- NiceGUI varsayılanı ile sunucu ağdaki diğer cihazlardan da erişilebilir olabilir (varsayım; `host`
  parametresi verilmemiş). Okul ağına bağlıysa bunu göz önünde bulundurun.
- Arayüz şu an 1280 px genişliğe göre düzenli (`max-w-[1280px]`); notlara göre 800×480'e
  uyarlanacak — 5" ekranda sığmayabilir.

Ortam değişkenleri (`app.py` → `main()`):

| Değişken | Varsayılan | Ne |
|---|---|---|
| `PILMATIK_DB` | `pilmatik.db` (çalışma klasöründe) | SQLite veritabanı |
| `PILMATIK_VERI` | `veri` | Veri toplama modunun kare kökü |
| `PILMATIK_USB` | `usb` | USB bellek yerine geçen klasör; **klasör yoksa "USB takılı değil"** sayılır |

Örnek (veri klasörü önerisi, repoda yok):

```bash
mkdir -p ~/pilmatik-veri
PILMATIK_DB=~/pilmatik-veri/pilmatik.db \
PILMATIK_VERI=~/pilmatik-veri/veri \
PILMATIK_USB=/media/$USER/PILMATIK \
uv run pilmatik
```

`PILMATIK_USB`'yi Raspberry Pi OS'un USB belleği bağladığı klasöre (masaüstünde genelde
`/media/<kullanıcı>/<etiket>`) yönlendirirseniz mock adaptör yedeği ve raporu doğrudan belleğe
yazar (**öneri**; gerçek USB adaptörü yok, bellek takılı değilken klasör olmadığı için uyarı çıkar).

### 3.4 İlk açılış: PIN ve saat

Veritabanı boşken uygulama zorunlu iki adım gösterir:

1. **Yönetici PIN'i belirle** — 4–8 haneli rakam. PIN saklanmaz; tuzlu scrypt özeti tutulur
   (`core/pin.py`). Tek ortak PIN.
2. **Tarih/saat ayarla** — NTP yok kararına göre zorunlu adım. Dikkat: mock saat adaptörü bu ayarı
   işletim sistemine yazmaz ve uygulama yeniden başlayınca unutur; "saat ayarlandı" bilgisi ise
   veritabanında kalır, bu adım tekrar sorulmaz. Pi'de doğru saat için işletim sistemi saatini ve
   RTC'yi ayarlayın (Bölüm 2.2).

Sonra ana ekran açılır. Yönetici ekranına ana ekrandaki küçük **"Yönetici"** düğmesi + PIN ile girilir.
PIN daha sonra yönetici ekranından değiştirilir. Yönetici ekranı 120 sn işlem yoksa kapanır.

### 3.5 Mock modda deneme (klavye kısayolları)

Uygulama sayfasına odaklıyken fiziksel klavyeden:

| Tuş | Olay |
|---|---|
| `1` | IR1 kesildi (tablaya nesne geldi) |
| `0` | IR1 açıldı |
| `2` | IR2 (hazneye düştü) |
| `P` / `N` / `B` | Kameranın sonraki sınıfı: pil / pil değil / boş |
| `K` | Bakım kapağı aç/kapat |

Örnek akış: "Puan için numaranı gir" → numara → (yeni ise ad soyad, onay) → `P` → `1` → `2` → "+1".
Ekranın altında `[mock] tabla: … | sallama: …` satırı tabla konumunu gösterir. IR3 (hazne dolu) için
klavye kısayolu yok.

### 3.6 Yönetici ekranı, yedek ve rapor

Yönetici ekranında: öğrenci bul / ad düzelt / atım iptali (gerekçeli), şüpheli listesi ve eşikleri,
sıkışan atımları onaylama, günlük sınır (varsayılan 30), yeni dönem, PIN değiştirme, tarih/saat,
**Rapor**, **Yedekle**, veri toplama formu, **Kapat**.

- **Rapor:** USB'ye `pilmatik-rapor-YYYY-AA-GG_SSDD.csv` (okul no, ad soyad, dönem puanı, toplam puan).
- **Elle yedek ("Yedekle"):** USB'ye `pilmatik-yedek-YYYY-AA-GG_SSDD.db` (tutarlı SQLite kopyası).
- **Gece yedeği:** her gece saat **02:00**'den sonra ilk fırsatta `pilmatik-yedek-YYYY-AA-GG.db`;
  başarısızsa 10 dakikada bir tekrar dener ve uyarı yönetici ekranında kalır. Uygulama çalışmıyorsa
  yedek alınmaz (açılınca bir kez telafi eder).
- USB takılı değilse yönetici ekranında "USB bellek takılı değil - yedek alınamaz" uyarısı.
- Geri yükleme (öneri, repoda yok): uygulamayı durdurun, `.db` yedeğini `PILMATIK_DB` yoluna kopyalayın.

### 3.7 Veri toplama modu

Yönetici ekranından açılır: sınıf (`pil` / `pil_degil` / `bos`) ve nesne kimliği (`A-Za-z0-9_-`,
1–64 karakter) girilir. Sonraki her atımın 5 karesi şuraya yazılır:

```
<PILMATIK_VERI>/<sinif>/<nesne_id>/<YYYYMMDD-HHMMSS-sira>/kare-1.jpg … kare-5.jpg
```

Puan yazılmaz, AI karar vermez (`pil` → hazne, diğerleri → iade). "Bitir" ya da kapak kapanınca biter.
Bu mod dışında hiçbir kare diske yazılmaz. **Mock kamerada** kare dosyaları gerçek JPEG değil, yer
tutucu baytlardır; gerçek veri toplamak için kamera adaptörü yazılmalı.

Hedef veri miktarı (notlar): `pil` ~300+, `pil_degil` ~300+, `bos` ~100; aynı fiziksel nesnenin
bütün atımları aynı nesne kimliğiyle.

### 3.8 Model eğitimi (yalnızca dizüstü, Pi'de çalışmaz)

```bash
uv run --extra egitim python -m pilmatik.egitim <veri-kök> --cikti egitim-cikti
```

- Seçenekler: `--val-orani` (0.2), `--tohum` (0), `--epoch` (50), `--imgsz` (224).
- Nesne kimliğine göre train/val ayırır, `yolo26n-cls` eğitir, NCNN'e çevirir:
  `egitim-cikti/egitim/weights/best_ncnn_model`. Her sınıfta en az 2 nesne gerekir.
- Modeli Pi'ye taşıyıp çalıştıran kod **henüz yok** (mock kamera AI kullanmaz).

### 3.9 Açılışta otomatik başlatma ve kiosk — **öneri (repoda yok)**

Notlarda "NiceGUI ve Chromium kiosk modu" önerisi var; servis/kiosk dosyası repoda yok. Örnek:

1. `/etc/systemd/system/pilmatik.service` (kullanıcı adı `pilmatik` varsayıldı):
   ```ini
   [Unit]
   Description=Pilmatik
   After=network.target

   [Service]
   User=pilmatik
   WorkingDirectory=/home/pilmatik/pilmatik
   Environment=PILMATIK_DB=/home/pilmatik/pilmatik-veri/pilmatik.db
   Environment=PILMATIK_VERI=/home/pilmatik/pilmatik-veri/veri
   Environment=PILMATIK_USB=/media/pilmatik/PILMATIK
   ExecStart=/home/pilmatik/.local/bin/uv run --no-default-groups pilmatik
   Restart=on-failure

   [Install]
   WantedBy=multi-user.target
   ```
   ```bash
   sudo systemctl daemon-reload
   sudo systemctl enable --now pilmatik
   journalctl -u pilmatik -f
   ```
   Mock "Kapat" uygulamayı durdurur; `Restart=on-failure` normal çıkışta yeniden başlatmaz.
2. Chromium kiosk (Bookworm masaüstü, Wayland/labwc): `~/.config/labwc/autostart` dosyasına:
   ```bash
   chromium-browser --kiosk --noerrdialogs --disable-infobars http://localhost:8080 &
   ```
   (Eski Wayfire masaüstünde `~/.config/wayfire.ini` → `[autostart]` kullanılır. Komut adı bazı
   sürümlerde `chromium`.) Uygulama hazır olmadan tarayıcı açılırsa sayfa yenilenene kadar hata
   görünebilir; gerekirse başına `sleep 10;` ekleyin.
3. Ekran kararmasını kapatmak: `sudo raspi-config` → Display Options → Screen Blanking → No.

### 3.10 Kontroller (geliştirici, dizüstünde)

```bash
uv run pytest
uv run ruff check .
uv run mypy --strict src
```

Bu kılavuz hazırlanırken `main` üzerinde (2026-12-08): `ruff` temiz, `mypy --strict` temiz,
`pytest` 791 geçti / 2 kaldı. Kalan iki test (`test_donem.py::test_report_write_failure_shows_error`,
`test_yedek.py::test_manual_backup_write_failure_is_reported`) USB klasörünü salt-okunur yapıp
yazma hatası bekliyor; testler **root** olarak çalıştırıldığı için yazma başarılı oldu. Normal
kullanıcıyla çalıştırınca geçmeleri beklenir (varsayım). Testlerin bir kısmı CAD (build123d) gerektirir; Pi'de
`--no-default-groups` ile pytest kurulmaz, kontroller dizüstünde çalıştırılır.

---

## Test edilmemiş / açık konular

- **Yazılım–donanım bağlantısı yok:** GPIO (IR1/IR2/IR3, kapak), servo PWM, LED, buzzer, kamera
  (picamera2), NCNN çıkarımı, gerçek USB algılama, Pi'yi kapatma ve OS/RTC saatini yazma adaptörleri
  yazılmadı. Uygulama yalnız mock ile çalışır.
- **Waveshare 5" HDMI LCD Pi 5'te HENÜZ TEST EDİLMEDİ:** HDMI 800×480 görüntü, `ads7846` dokunmatik
  (`penirq=26`), kalibrasyon; Waveshare Pi 5'i uyumlu listesinde saymıyor. 90° HDMI fişinin
  (21×15×25 mm varsayıldı) çerçeve çentiğine sığması.
- Arayüz 800×480'e uyarlanmadı (şu an 1280 px).
- `dtoverlay=pwm,pin=12,func=4` Pi 5 donanımında denenmedi.
- Tolerans kuponu basıldı ve varsayılan paylar doğrulandı (2026-12-14): delik +0.2 (Ø3.2), somun +0.2 (5.7 mm). Birleştirme somun yuvası olarak seçildi (2026-12-11).
- Baskı ayarları (katman, doluluk, duvar, sıcaklık) repoda yok; bu kılavuzdakiler öneri.
- Tolerans kuponu dışında hiçbir parça henüz basılıp doğrulanmadı; desteksiz baskı iddiası baskıda doğrulanacak.
- Elektronik tablası `main`'e birleştirildi ve somun yuvasıyla üretiliyor (2026-12-15), klemens
  kartı delikli plakettir (63.5×30 mm, kesilip delinir); kodda eski ekranın DSI kablo çıkışı hacmi
  duruyor (yalnız boş hacim).
- Ön panel modellendi, baskıda denenmedi. Yan/üst/alt/arka paneller, bakım kapağı, hazne/IR3 yeri, arka panel kelepçesi henüz modellenmedi. Sol
  yan panel, IR modüllerinin iskeletten ~44 mm taşan jumper başlıklarına yer bırakmalı.
- Camera Module 3 delik aralığı (~21×12.5 mm) PDF'ten okundu, kumpasla ölçülecek; kova ölçüsü
  (Ø130×180) varsayım.
- Kamera sabit odağı (`LensPosition≈8.0`) ve alan derinliği prototipte kontrol edilecek; 22→15 kablo
  pin farkı birincil kaynakta doğrulanmadı.
- Prototip soruları: FC-51 oluktan kayan AAA'yı ve siyah gövdeli pili yakalıyor mu, boş kanalda
  karşı duvardan yanlış tetikleniyor mu; 9V/AAA 40–45° rayda kayıyor mu;
  D pil sekiyor mu; giriş kapağı ve iade ağzı ışık kesme seçeneği.
- KVKK: saklama süresi ve veri sorumlusu okul yönetimine sorulacak.
- Mock saat ayarı yeniden başlatmada kayboluyor (OS saati kullanılır).
- systemd servisi ve Chromium kiosk ayarı repoda yok, denenmedi.
