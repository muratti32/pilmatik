Pilmatik reposunda (`muratti32/pilmatik`) GitHub issue'larındaki işleri sırayla uygula. Sen orkestratörsün: her işi yeni bir subagent'a ver (iş başına temiz bağlam), sonucu incele, kontrolleri kendin çalıştır, commit et, sıradakine geç. Bu oturumda subagent kullanma, commit atma, issue'ya yorum yazma/etiketleme/kapatma ve araç kurma (`uv add`, `uv run playwright install chromium`) iznin var. Push etme, PR açma, merge etme.

Bu oturum gözetimsiz çalışıyor ve kullanım limiti dolunca kesilebilir; cron (`scripts/otomatik-calistir.sh`) seni sıfırdan yeniden başlatır. Bu yüzden her adım kaldığı yerden devam edebilecek şekilde çalışır ve kullanıcıya soru sormazsın.

## 0. Kaldığın yerden devam et (her başlangıçta)

1. Bitti işareti `~/.local/state/pilmatik-run/DONE` varsa hiçbir şey yapma, çık.
2. Durum (2026-11-28 itibarıyla):
   - **Yazılım bitti:** #2–#14, `main`'e merge edildi ve kapatıldı. Dokunma.
   - **3D işleri** `feat/3d-kasa` dalında yürüyor. Dal, `/Volumes/ssd/upwork/pilmatik-wt/3d` worktree'sine açık. 3D işini yalnızca o dizinde yap.
   - `wip/26-elektronik-tablasi` dalında #26'nın yarım işi var (commit `19f08b3`). #26'ya sıra gelince o commit'ten devam et (`feat/3d-kasa`'ya cherry-pick et ve kararı uygula), baştan yazma.
   - **Video ve talimat sayfası** `feat/demo` dalında yapılır: dal `main`'den açılır ve içine `feat/3d-kasa` merge edilir (bölüm 4).
3. Çalışacağın worktree'de izlenen dosyalarda değişiklik varsa bu yarım kalmış bir iştir: `git stash push -m "yarim-kalan-$(date +%F-%H%M)"` ile kenara al (silme) ve o işi baştan yap. İzlenmeyen dosyalara dokunma (`-u` kullanma). Ana worktree'de (`/Volumes/ssd/upwork/pilmatik`, `main`) hiçbir şeyi stash'leme.
4. Durumu git ve GitHub'dan çıkar, kendi hafızana güvenme. Bir iş şu durumlardan birindeyse **tamam** sayılır:
   - ilgili dalda mesajı `(#<n>)` ya da `(Refs #<n>)` ile biten bir `feat:` commit'i var,
   - issue kapalı,
   - 3D işinde issue'da "Modeli tamamlandı, baskı bekleniyor" yorumu var.
   - Atlanmış = `needs-info` etiketi var. Etiket kaldırılmışsa ve issue'da Yapımcı'nın karar yorumu varsa işi o karara göre yap.
   - Sıradaki iş = aşağıdaki sırada tamam ya da atlanmış olmayan ilk iş.

## 1. Önce oku (bir kez; her subagent'a da okut)

- `CLAUDE.md` (kontroller: `uv run pytest`, `uv run ruff check .`, `uv run mypy --strict src`)
- `GLOSSARY.md`: issue'larda, kodda, test adlarında ve commit mesajlarında bu terimler; `_Avoid_` altındakiler kullanılmaz
- `docs/adr/` (0001 tek cihaz offline, 0002 kodla CAD build123d)
- `docs/proje-notlari.md`
- Spec'ler: yazılım #1, 3D #18 (`gh issue view <n> --comments`)

## 2. Sıra

1. 3D (`feat/3d-kasa`, worktree `/Volumes/ssd/upwork/pilmatik-wt/3d`): #19 → #20 → #21 → #22 → #23 → #24 → #25 → #26 → #27 → #28 → #29 → #30 → #31. #15, #16 ve #17 `ready-for-human`: dokunma.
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
   - **3D:** Kapatma. Yorum yaz: "Modeli tamamlandı, baskı bekleniyor". Yoruma üretilen parçaları, geometrik testleri, kontrol çıktısını, commit hash'ini ve "STL/STEP üretmek için: <komut>" satırını ekle. "Baskıda denendi" maddesi hariç kabul şartlarını işaretle; o madde Yapımcı'nındır.
   - #19 kuponu basılmadığı için 3D parçalar varsayılan tolerans parametreleriyle üretilir. Bunu her 3D yorumuna not olarak yaz: kupon sonucu gelince parçalar yeniden üretilecek.

## 4. Demo videosu

Bütün 3D işleri bittikten (ya da atlandıktan) sonra çalışan sistemin videosunu hazırla.

- **Dal:** Ana repoda (`/Volumes/ssd/upwork/pilmatik`) branch değiştirme. Bunun yerine `git worktree add /Volumes/ssd/upwork/pilmatik-wt/demo -b feat/demo main` ile ayrı bir worktree aç; dal ve worktree zaten varsa onları kullan. `feat/3d-kasa`'yı içine merge et. Çakışma olursa (örneğin `pyproject.toml`) iki tarafın bağımlılıklarını da koru, sonra kontrolleri çalıştır. Video ve talimat sayfası bu worktree'de üretilir ve commit edilir.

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
