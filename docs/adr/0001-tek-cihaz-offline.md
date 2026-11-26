# Tek Pilmatik, offline, senkronizasyon yok

Okul başına tek Pilmatik olur; tamamen offline çalışır, veriler yalnızca Pi'deki SQLite'ta durur, bulut ya da cihazlar arası senkronizasyon yoktur. Sebep: öğrenci kişisel verisi okul dışına çıkmasın (KVKK) ve cihaz internet olmadan çalışsın. Bedeli: ikinci bir cihaz eklemek kimlik birleştirme ve senkronizasyon gerektirir; puanın gerçek değeri olduğundan iki ayrı cihazda iki ayrı puan kabul edilemez.

## Consequences

- Rapor ve yedek USB bellekle dışarı alınır; saat NTP'siz, ilk kurulumda elle ayarlanır ve RTC pili tutar.
- Model ve yazılım güncellemesini geliştirici yerinde (kablo/hotspot + SSH) yapar.
