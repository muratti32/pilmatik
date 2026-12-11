# pilmatik

Okulda atık pil toplayan offline cihaz. Terimler: `GLOSSARY.md`; kararlar: `docs/adr/`,
`docs/proje-notlari.md`.

## Kasa ve mekanizma (3D, build123d)

Bütün baskı parçaları `src/pilmatik_cad/` altında Python'da build123d ile modellenir
(ADR 0002). Ölçülerin tek kaynağı `src/pilmatik_cad/params.py`; bir ölçüyü orada değiştirip
parçaları yeniden üretin.

### Kurulum

Dizüstünde (build123d dahil, `cad` + `dev` grupları varsayılan):

```bash
uv sync
```

Pi'de CAD kurulmaz: `uv sync --no-default-groups`.

### STL/STEP üretmek

```bash
uv run python -m pilmatik_cad            # çıktı: build/cad/
uv run python -m pilmatik_cad --out DIR  # başka klasöre
```

Her parça için `<parça>.stl` + `<parça>.step`, her montaj için `montaj_<ad>.step` yazılır.
Parçalar baskı yönünde, tabanı tablada üretilir. Çıktı klasörü git'e girmez.

### Tolerans kuponu (ilk baskı)

`tolerans_kuponu.stl` ve `tolerans_kuponu_dil.stl` birlikte, desteksiz basılır. Plakada her
deneme kabartma etiketlidir:

- **M2 / M2.5 / M3:** vida geçiş delikleri, nominal + `+0.0 … +0.4` mm.
- **HS:** M3 heat-set delikleri, Ø3.8 … Ø4.4 mm.
- **SOMUN:** M3 somun yuvaları, anahtar ağzı 5.5 + `+0.0 … +0.4` mm.
- **GEÇME:** dil kenardan yuvaya sürülür; yuva = dil genişliği + `+0.0 … +0.4` mm.

Denedikten sonra seçilen değerleri `params.py` içinde `Tolerances` (delik, geçme, heat-set,
somun payı) alanlarına girin, sonucu `docs/proje-notlari.md`'ye yazın. Birleştirme yöntemi
(`Params.joining`) somun yuvasıdır (`NUT_TRAP`, 2026-12-11 kararı); heat-set seçeneği kodda durur.

### Kontroller

```bash
uv run pytest
uv run ruff check .
uv run mypy --strict src
```

## Veri toplama klasör yapısı (eğitim betiğinin okuduğu sözleşme)

Veri toplama modunda her atımın 5 karesi şu yapıda saklanır (`src/pilmatik/adapters/kare_arsivi.py`):

```
<kök>/<sinif>/<nesne_id>/<atim_adi>/kare-<1..5>.jpg
```

- `<kök>`: veri dizini (mock uygulamada `PILMATIK_VERI`, varsayılan `./veri`).
- `<sinif>`: `pil`, `pil_degil` veya `bos` (hedef etiket; AI kararı değil, yöneticinin seçtiği sınıf).
- `<nesne_id>`: yöneticinin girdiği nesne kimliği; yalnız `A-Za-z0-9_-`, 1-64 karakter. Aynı fiziksel nesnenin bütün atımları aynı kimliği kullanır; train/val ayrımı bu kimliğe göre yapılmalı (aynı nesne iki tarafa düşmemeli).
- `<atim_adi>`: `YYYYMMDD-HHMMSS-<sıra>`; sıra o veri toplama oturumundaki atım sayısıdır. Bir klasör asla üzerine yazılmaz.
- `kare-1.jpg` ... `kare-5.jpg`: atımın 5 karesi, tam 5 tane.

Bu mod dışında hiçbir kare diske yazılmaz.

## Eğitim (dizüstü, Pi'de çalışmaz)

```
uv run --extra egitim python -m pilmatik.egitim <veri-kök> --cikti egitim-cikti
```

Nesne kimliğine göre train/val ayırır (`--val-orani`, `--tohum`), `yolo26n-cls` eğitir, NCNN'e çevirir
(`egitim-cikti/egitim/weights/best_ncnn_model`) ve val doğruluğunu sınıf ve nesne bazında yazdırır.
Her sınıfta en az 2 nesne gerekir.
