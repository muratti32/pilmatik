# pilmatik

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
