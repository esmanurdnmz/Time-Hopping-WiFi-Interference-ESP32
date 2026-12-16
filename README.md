# Wi-Fi Girişimi Altında ESP-NOW İletişimi ve Time Hopping

**Bitirme Projesi** – Burdur Mehmet Akif Ersoy Üniversitesi, Bucak Bilgisayar ve Bilişim Fakültesi, Yazılım Mühendisliği Bölümü
**Öğrenci:** Esmanur DÖNMEZ

Bu çalışmada, ESP32 tabanlı kablosuz sensör düğümlerinin aynı kanaldaki Wi-Fi girişimi altında ne kadar güvenilir haberleştiği deneysel olarak ölçülmüş ve gönderim zamanlamasını değiştiren hafif yöntemlerin (Time Hopping, Pattern Prediction) bu güvenilirliği artırıp artırmadığı incelenmiştir.

## Deney düzeneği

| Bileşen | Görev |
|---|---|
| 2 × ESP32 Dev Module | ESP-NOW verici ve alıcı (Kanal 6, 2437 MHz) |
| Raspberry Pi 4 (Debian) | `nmcli` ile Kanal 6’da “GURULTU_AGI” erişim noktası (10.42.0.1), `iperf3` ile UDP girişim trafiği |
| macOS bilgisayar | Alıcıdan seri port (115200 baud) ile CSV kaydı, Python ile analiz |

- **Paket yapısı (32 bayt):** `seq_num` (4 B), `timestamp_tx` (4 B), `payload` (24 B)
- **Broadcast gönderim** (`FF:FF:FF:FF:FF:FF`): MAC katmanındaki ACK ve yeniden iletimler devre dışı kalır, yalnızca ilk denemede ulaşan paketler (Raw PDR) ölçülür.
- **Gönderim periyodu:** 20 ms (50 paket/s)

## Depo içeriği

```
firmware/
  mac_bulucu/            ESP32 MAC adresini seri porta yazar
  verici_adaptive_coexistence/  Deneylerde kullanılan verici: EXPERIMENT_MODE ile
                                0 = Baseline (20 ms), 1 = Time Hopping (20 ± 8 ms, esp_random()),
                                2 = Pattern Prediction (EMA tabanlı erteleme, 2 ms adım, en fazla 12 ms)
  verici_baseline/       Sabit 20 ms periyotlu broadcast verici (ayrı sürüm)
  verici_time_hopping/   Time Hopping’in ilk sürümü (1000 ms ± 50 ms)
  alici/                 ESP-NOW alıcı (ESP32 Core 3.x callback imzası), çıktı: RX_TIME,SEQ_NUM,TX_TIME,LEN
scripts/
  record_data.py         Laboratuvar deneylerinde kullanılan 60 s’lik seri port kayıt betiği
  analyze_experiment.py  Raw PDR, Goodput, jitter ve kayıp patlaması analizi + grafik
  data_logger.py         Sürekli (Ctrl+C ile durdurulan) ham telemetri kaydı
  cizim_betigi.py        İlk dönem grafik betiği (eski CSV biçimi için)
data/
  saha/                  Ön saha deneyi kayıtları (19.11.2026): Baseline ve Time Hopping
  laboratuvar/           15 senaryonun kayıtları (23.11.2026): {0,5,10,20,bursty} × {baseline, timehopping, prediction}
  denemeler/             Ön deneme kaydı (19.11.2026)
arsiv/                   Projenin ilk sürümleri (Ekim 2026): 1000 ms verici, ilk alıcı, ilk seri port kayıt betiği
results/
  sonuclar_15_senaryo.png  analyze_experiment.py çıktısı: Raw PDR, Goodput ve zaman içi kayıp grafiği
```

## Çalıştırma

1. `firmware/mac_bulucu` ile kartların MAC adreslerini öğrenin.
2. `firmware/alici` alıcı karta, `firmware/verici_adaptive_coexistence` verici karta yüklenir; mod, `EXPERIMENT_MODE` tanımıyla seçilir.
3. Python ortamı:
   ```bash
   python3 -m venv venv && source venv/bin/activate
   pip install -r requirements.txt
   ```
4. Kayıt: `python scripts/record_data.py` (dosya adı sorulur, 60 s kayıt alınır; port otomatik bulunur).
5. Analiz: CSV’lerin bulunduğu klasörde `python ../../scripts/analyze_experiment.py` çalıştırılır (ör. `data/laboratuvar/` içinde). Özet tablo ekrana yazılır, grafik `analysis_results.png` olarak kaydedilir.

## Sonuçlar

**Ön saha deneyi** (kontrolsüz ortam, `data/saha/`, `analyze_experiment.py` çıktısı):

| Mod | Beklenen / Alınan | Raw PDR | Goodput | Maks. ardışık kayıp |
|---|---|---|---|---|
| Baseline (20 ms) | 2093 / 1975 | %94,36 | 12,08 kbps | 2 paket |
| Time Hopping (20 ms ± 8 ms) | 1363 / 1350 | %99,05 | 12,69 kbps | 1 paket |

**Kontrollü laboratuvar deneyleri** (Raspberry Pi 4 + iperf3, Kanal 6) – Raw PDR (%), `analyze_experiment.py` çıktısı:

| Girişim | Baseline | Time Hopping | Pattern Prediction |
|---|---|---|---|
| 0 Mbps | 19,23 | 23,00 | 12,25 |
| 5 Mbps sürekli | 8,38 | 12,46 | 29,31 |
| 10 Mbps sürekli | 36,23 | 28,42 | 7,47 |
| 20 Mbps sürekli | 42,14 | 8,90 | 39,00 |
| Patlamalı (2 s açık 40 Mbps / 2 s kapalı) | 33,65 | 39,36 | 10,83 |

- Patlamalı girişimde Time Hopping, Raw PDR’yi %33,65’ten %39,36’ya ve Goodput’u 4,31 kbps’den 5,07 kbps’ye çıkarmıştır.
- 5 Mbps sürekli girişimde Pattern Prediction, Raw PDR’yi %8,38’den %29,31’e yükseltmiştir.
- 10–20 Mbps sürekli girişimde, gönderim zamanını değiştiren yöntemler kanal doygunluğu nedeniyle iyileşme sağlamamıştır.
- Her senaryo tek koşumla ölçülmüştür; bulguların genellenebilmesi için tekrarlı ölçüm gerekir.
