Pilmatik reposunda (`muratti32/pilmatik`) GitHub issue'larındaki işleri sırayla uygula. Sen orkestratörsün: her işi yeni bir subagent'a ver (iş başına temiz bağlam), sonucu incele, kontrolleri kendin çalıştır, commit et, sıradakine geç. Bu oturumda subagent kullanma, commit atma, issue'ya yorum yazma/etiketleme/kapatma ve araç kurma (`uv add`, `uv run playwright install chromium`) iznin var. Push etme, PR açma, merge etme.

Bu oturum gözetimsiz çalışıyor ve kullanım limiti dolunca kesilebilir; cron (`scripts/otomatik-calistir.sh`) seni sıfırdan yeniden başlatır. Bu yüzden her adım kaldığı yerden devam edebilecek şekilde çalışır ve kullanıcıya soru sormazsın.

## 0. Kaldığın yerden devam et (her başlangıçta)

1. Bitti işareti `~/.local/state/pilmatik-run/DONE` varsa hiçbir şey yapma, çık.
2. Dal: `feature/pilmatik-v1` (yazılım işleri #2–#14 bu dalda zaten commit'li). Bu dala geç; başka dal açma.
3. Çalışma ağacında izlenen dosyalarda değişiklik varsa bu yarım kalmış bir iştir: `git stash push -m "yarim-kalan-$(date +%F-%H%M)"` ile kenara al (silme) ve o işi baştan yap. İzlenmeyen dosyalara dokunma (`-u` kullanma).
4. Durumu git ve GitHub'dan çıkar, kendi hafızana güvenme. Bir iş şu durumlardan birindeyse **tamam** sayılır:
   - `git log feature/pilmatik-v1` içinde mesajı `(#<n>)` ile biten bir `feat:` commit'i var,
   - issue kapalı,
   - 3D işinde issue'da "Modeli tamamlandı, baskı bekleniyor" yorumu var.
   - Atlanmış = `needs-info` etiketi var.
   - Sıradaki iş = aşağıdaki sırada tamam ya da atlanmış olmayan ilk iş.
   - Yazılım işlerinin issue'larını kapatma; başka bir akış (review/merge) onları yönetiyor.

## 1. Önce oku (bir kez; her subagent'a da okut)

- `CLAUDE.md` (kontroller: `uv run pytest`, `uv run ruff check .`, `uv run mypy --strict src`)
- `GLOSSARY.md`: issue'larda, kodda, test adlarında ve commit mesajlarında bu terimler; `_Avoid_` altındakiler kullanılmaz
- `docs/adr/` (0001 tek cihaz offline, 0002 kodla CAD build123d)
- `docs/proje-notlari.md`
- Spec'ler: yazılım #1, 3D #18 (`gh issue view <n> --comments`)

## 2. Sıra (tek dal: `feature/pilmatik-v1`)

1. Yazılım: #2 → #3 → #5 → #4 → #6 → #7 → #8 → #9 → #10 → #11 → #12 → #13 → #14 (hepsi commit'li olmalı; eksik varsa onu yap). #15, #16 ve #17 `ready-for-human`: dokunma.
2. 3D: #19 → #20 → #21 → #22 → #23 → #24 → #25 → #26 → #27 → #28 → #29 → #30 → #31.
3. Demo videosu (bölüm 4).
4. Talimat sayfası (bölüm 5).

Bir işe başlamadan önce "Blocked by" listesindeki her işin tamam olduğunu (bölüm 0'daki tanıma göre) doğrula. Bir engelleyen atlanmışsa bu işi de atla: issue'ya yorum yaz, `needs-info` ekle.

## 3. Her iş için döngü

1. Issue'yu yorumlarıyla oku.
2. Subagent'a ver. Brief'te şunlar olsun:
   - issue numarası ve tam metni, ilgili spec'in (#1 ya da #18) numarası
   - bölüm 1'deki okuma listesi, dal adı
   - şu kurallar:
     - Test-first çalış. Testler yalnızca dış davranışı sınar: yazılımda Pilmatik çekirdeğinin olay girişi ve gözlemlenebilir çıktısı, 3D'de montaj üzerindeki geometrik kurallar.
     - Kabul şartlarının hepsini karşıla, eksik ve TODO bırakma.
     - Spec'in "Out of Scope" bölümüne uy.
     - Commit etme; değişikliği ve test çıktısını raporla.
3. Diff'i incele: kabul şartları karşılanmış mı, kapsam dışına çıkılmış mı, sözlük terimleri doğru mu.
4. Kontrolleri temiz durumda kendin çalıştır. Subagent'ın "geçti" demesine güvenme.
5. Kontrollerden biri kırmızıysa aynı subagent'a en fazla 2 kez düzelttir. Hâlâ kırmızıysa: değişikliği `git stash push -m "basarisiz-#<n>"` ile kenara al (yeni dosyalar varsa önce `git add` et), hatayı issue'ya yorum olarak yaz, `needs-info` ekle, devam et.
6. Kontroller yeşilse commit et. Mesaj örneği: `feat: <iş başlığı> (Refs #<n>)`.
7. Issue'yu güncelle:
   - **Yazılım (yalnızca bu oturumda yaptığın eksik işler):** yorum yaz (ne yapıldı, eklenen testler, kontrol çıktısı, commit hash'i). Issue'yu kapatma.
   - **3D:** Kapatma. Yorum yaz: "Modeli tamamlandı, baskı bekleniyor". Yoruma üretilen parçaları, geometrik testleri, kontrol çıktısını, commit hash'ini ve "STL/STEP üretmek için: <komut>" satırını ekle. "Baskıda denendi" maddesi hariç kabul şartlarını işaretle; o madde Yapımcı'nındır.
   - #19 kuponu basılmadığı için 3D parçalar varsayılan tolerans parametreleriyle üretilir. Bunu her 3D yorumuna not olarak yaz: kupon sonucu gelince parçalar yeniden üretilecek.

## 4. Demo videosu

Bütün işler bittikten (ya da atlandıktan) sonra çalışan sistemin videosunu hazırla.

- **Çıktı:** `docs/video/pilmatik-demo.mp4`; H.264, 1280×720, 2–4 dakika. Her sahnede ekranın altında kısa Türkçe açıklama yazısı olsun. Ses gerekmez.
- **Yazılım bölümü:**
  - Uygulamayı dizüstünde mock modda başlat.
  - Senaryoyu bir betikle sür: Playwright (Python) tarayıcıyı ve ekran eylemlerini, mock sensör ve sınıflandırıcı tetiklerini yönetir; Playwright'ın video kaydı açık olsun.
  - Senaryo şu sırayla ilerler: ana ekran (toplam pil sayısı) → anonim atım → numara girip kayıt ve "Bilgilerini onayla" → pil kabulü ve "+1" → `pil_degil` iadesi → günlük sınır mesajı → sıkışma → Bakımda → Hazne dolu → yönetici ekranı (PIN, şüpheli listesi, atım iptali, yeni dönem, rapor CSV'si).
  - Bir işe atlandığı için ulaşılamayan sahneyi çıkar ve bitiş özetine yaz.
- **3D bölümü:**
  - Tam montajın (ya da hangi parçalar tamamsa onların) görüntülerini üret: genel görünüm, patlatılmış görünüm, tablanın 0° / +45° / −45° animasyonu, D pilin raydan tablaya inişi.
  - Kare kare render alıp birleştir. Yöntemi sen seç (örneğin build123d SVG dışa aktarımı → PNG, ya da başka bir offscreen render).
- **Birleştirme:** iki bölümü `ffmpeg` ile tek videoya birleştir (`/opt/Homebrew/bin/ffmpeg` var). Açıklama yazıları için `drawtext` ya da senaryo sayfasında bir yazı katmanı kullanılabilir.
- **Tekrar üretilebilirlik:** videoyu üreten betikler repoda dursun ve video tek komutla yeniden üretilebilsin.
- **Doğrulama:** `ffprobe` ile süreye ve çözünürlüğe bak. Videodan her sahneden bir kare çıkarıp kendin incele (boş ekran, hata ekranı yok).
- **Git:** video 25 MB'den küçükse commit et. Büyükse sıkıştır; yine büyükse `docs/video/` klasörünü gitignore'a ekle ve bunu bitiş özetine yaz.

## 5. Talimat sayfası

`docs/talimatlar.html` dosyasını oluştur. İnternetsiz açılabilen tek bir dosya olsun: dış CDN, font ya da script yok, CSS ve JS satır içi. Açık ve koyu temaya, telefon genişliğine uygun olsun. Dil Türkçe, terimler `GLOSSARY.md`'den. Bölümler:

1. **Pilmatik nedir:** kısa özet. Demo videosu `<video controls>` ile göreli yoldan gömülü (`video/pilmatik-demo.mp4`).
2. **Geliştirici kurulumu:** gereksinimler, `uv sync` (CAD bağımlılık grubu dahil), mock modda çalıştırma, mock tetik tuşları, kontrolleri çalıştırma, demo videosunu yeniden üretme.
3. **Öğrenci kullanımı:** numara girme, kayıt, pil atma, mesajların anlamı (iade, günlük sınır, sıkışma, Hazne dolu, Bakımda).
4. **Öğretmen kullanımı:** ilk açılış (PIN, tarih/saat), yönetici ekranının bütün işlemleri, kovanın boşaltılması, sıkışmanın giderilmesi, USB yedek ve rapor.
5. **3D baskı ve montaj:**
   - STL/STEP üretme komutu
   - baskı sırası (kupon → mekanizma düzeneği → kasa)
   - kupon sonucunun parametreye nasıl girileceği
   - #31'in ürettiği parça / adet / malzeme / heat-set listesi (tablo)
   - montaj sırası
6. **Cihaz kurulumu:** yapılması gereken `ready-for-human` işler (#15, #16, #17) ve her biri için ne yapılacağı. Bunlar henüz yapılmadı, bunu açıkça yaz.
7. **Açık konular:** doğrulanmamış ölçüler (⚠), prototipte cevaplanacak sorular, KVKK soruları; `needs-info` ile atlanan işler (issue linkleriyle).

Sayfadaki her komutu ve dosya yolunu gerçekten çalıştırıp ya da var olduğunu kontrol ederek doğrula. Sonra sayfayı commit et.

## 6. Durma koşulları

- Bir işin metni çelişkili ya da eksikse ve karar bir ürün kararı gerektiriyorsa (spec'te ya da notlarda yoksa) tahmin etme. Soruyu issue'ya yorum olarak yaz, `needs-info` ekle, işi ve ona bağlı işleri atla.
- Notlarda ⚠ ile işaretli doğrulanmamış ölçüleri (Zaxe hacmi, kamera delik aralığı, 5" ekran STEP'i, kova ölçüsü) parametre olarak bırak ve varsayımı yoruma yaz. Bunlar seni durdurmasın.
- Ortam dosyalarına dokunma. Force push yapma. Stash'leri silme.

## 7. Bitiş

1. `docs/agents/uygulama-raporu.md` dosyasına özeti yaz ve commit et. Özette şunlar olsun:
   - tamamlanan, atlanan ve takılan işler (issue numarası ve sebep)
   - dalın son commit'i
   - video ve talimat sayfasının yolu, videoda eksik kalan sahneler
   - baskı bekleyen 3D işleri ve basılacak sıra (önce #19 kuponu, ardından #23 mekanizma düzeneği)
   - `ready-for-human` işler (#15–#17)
   - oluşan stash'ler
2. En son bitti işaretini koy: `mkdir -p ~/.local/state/pilmatik-run && touch ~/.local/state/pilmatik-run/DONE`. Bazı işler atlanmış olsa da koy. Cron bu işareti görünce kendini kaldırır.
