# Pilmatik

Okulda atık pil toplayan, kabul ettiği her pil için öğrenciye ödül veya not karşılığı olan puan yazan offline cihaz.

## Kişiler

**Öğrenci**:
Okul numarası ve ad soyadıyla kayıtlı, puan kazanabilen tek kişi türü. Okul numarası tekildir.
_Avoid_: Kullanıcı

**Öğretmen**:
Yönetici ekranına PIN ile giren ve bakım kapağının kilidini açan yetkili.
_Avoid_: Admin, yönetici (kişi için)

**Yapımcı**:
Pilmatik'in parçalarını basan, birleştiren ve deneyen kişi (öğrenci ya da geliştirici).
_Avoid_: Üretici

## Cihaz

**Pilmatik**:
Cihazın tamamı: kasa, ekran, kamera, tabla, hazne.
_Avoid_: Kutu, makine

**Giriş ağzı**:
Nesnenin Pilmatik'e atıldığı yarık açıklık.

**Tabla**:
Nesnenin fotoğraflanıp karara göre hazneye ya da iade ağzına devrildiği üç konumlu platform.
_Avoid_: Platform, kapak

**Hazne**:
Kabul edilen pillerin düştüğü bölme.
_Avoid_: Kutu, pil kutusu

**Kova**:
Haznenin içindeki, bakım kapağından çıkarılan metal kap.

**İade ağzı**:
Kabul edilmeyen nesnenin öğrenciye geri çıktığı açıklık.

**Bakım kapağı**:
Kovaya, güç düğmesine ve USB yuvasına erişim sağlayan, fiziksel kilitli kapak.

**Kapak kilidi**:
Bakım kapağını kilitleyen anahtarlı fiziksel kilit.

**Kapak sensörü**:
Bakım kapağının açık mı kapalı mı olduğunu algılayan mikro anahtar.
_Avoid_: Kapak anahtarı (kilit anahtarıyla karışır)

**Mekanizma düzeneği**:
Ray, tabla, servo yuvası, IR1/IR2 cepleri ve oluktan oluşan, kasasız basılan deneme iskeleti.
_Avoid_: Prototip (tek başına; her şey prototip olabilir)

**Tolerans kuponu**:
Delik, geçme ve somun ölçülerini yazıcıda kalibre etmek için basılan küçük deneme parçası.

## Atım ve puan

**Pil**:
Kabul edilen tiplerden biri: AA, AAA, C, D, 9V. Düğme pil, Li-ion hücre ve batarya paketi bu anlamda pil değildir.

**Nesne**:
Giriş ağzından atılan, henüz pil olup olmadığı bilinmeyen her şey.

**Atım**:
Tek bir nesnenin tablaya inişinden hazneye ya da iade ağzına gidişine kadar işlenmesi. Sonucu kabul, iade ya da sıkışmadır.
_Avoid_: Olay, işlem

**Kabul**:
Nesnenin pil olarak tanınıp hazneye düştüğünün görüldüğü atım sonucu.

**İade**:
Nesnenin iade ağzına gönderildiği atım sonucu.

**Sıkışma**:
Nesnenin pil olarak tanınıp hazneye düştüğünün görülemediği atım sonucu. Puan yazmaz; öğretmen onaylarsa kabule döner.

**Şüpheli atım**:
Hile belirtisi taşıyan, öğretmenin incelemesi için listelenen atım ya da beklenmeyen hazne düşüşü.

**Oturum**:
Bir öğrencinin numarasını girmesiyle başlayan, bitirmesi ya da zaman aşımıyla kapanan süre. Bu süredeki kabuller o öğrenciye puan yazar.

**Anonim atım**:
Açık oturum yokken yapılan atım. Kabul edilir, toplam pil sayısına girer, kimseye puan yazmaz.

**Puan**:
Öğrencinin kabul edilen pilleri karşılığı biriken, ödül veya not karşılığı olan değer. Her kabul 1 puandır, pil tipine bağlı değildir.

**İptal edilen atım**:
Öğretmenin gerekçe yazarak puan dışı bıraktığı kabul. Silinmez, kayıtta kalır.

**Dönem**:
Öğretmenin başlattığı, dönem puanının hesaplandığı zaman aralığı.

**Dönem puanı**:
Öğrencinin içinde bulunulan dönemdeki, iptal edilmemiş kabullerinden gelen puan.
_Avoid_: Puan (dönem kastedildiğinde tek başına)

**Toplam puan**:
Öğrencinin tüm dönemlerdeki puanlarının toplamı.

**Günlük sınır**:
Bir öğrencinin bir günde alabileceği en çok puan. Aşıldığında pil yine kabul edilir ama puan yazılmaz.

**Veri toplama modu**:
Atımların öğretmenin seçtiği sınıfla etiketlenip fotoğraflarının saklandığı, puan yazılmayan çalışma biçimi.

**Bakımda**:
Bakım kapağı açıkken Pilmatik'in atım işlemediği durum.

**Hazne dolu**:
Haznenin kabul edemeyecek kadar dolduğu durum. Bu durumda Pilmatik pil kabul etmez.
_Avoid_: Kutu doldu
