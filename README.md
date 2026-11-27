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
somun payı) ve `Params.joining` (heat-set / somun yuvası) alanlarına girin, sonucu
`docs/proje-notlari.md`'ye yazın.

### Kontroller

```bash
uv run pytest
uv run ruff check .
uv run mypy --strict src
```
