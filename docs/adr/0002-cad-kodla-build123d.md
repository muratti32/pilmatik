# Kasa ve mekanizma kodla modellenir (build123d)

3D baskı parçaları GUI CAD (FreeCAD/Onshape) yerine Python'da build123d ile kodla modellenir; ölçüler parametredir, STEP/STL bir komutla üretilir ve kurallar (baskı sınırı, çakışma, kritik boşluklar) pytest ile geometrik test edilir. Sebep: ray açısı, V-beşik, ped gibi ölçüler prototipte değişecek; parametre değiştirip yeniden üretmek ucuz, ve parçaları ajan üretebilir. Bedeli: görsel düzenleme yok, organik formlar zor; parçaları GUI CAD'e taşımak yeniden çizim demek.

## Consequences

- CAD kodu `src` altında ayrı paket; build123d ayrı bağımlılık grubunda (dizüstünde var, Pi'de yok). OCP'nin tip bilgisi olmadığından `mypy --strict` için o modülde gevşetme gerekebilir.
- STL/STEP çıktıları git'e girmez; baskıdan önce üretilir.
