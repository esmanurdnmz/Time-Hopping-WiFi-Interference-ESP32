#include <esp_now.h>
#include <WiFi.h>
#include <esp_wifi.h>

// ==========================================================
// DENEY MODU SEÇİMİ (0: Baseline, 1: Time Hopping, 2: Pattern Prediction)
// ==========================================================
#define MODE_BASELINE           0
#define MODE_TIME_HOPPING       1
#define MODE_PATTERN_PREDICTION 2

#define EXPERIMENT_MODE         MODE_TIME_HOPPING

// ==========================================================
// RADYO VE ZAMANLAMA PARAMETRELERİ
// ==========================================================
#define WIFI_CHANNEL            6
#define BASE_PERIOD_MS          20      // 50 paket/sn hedef hız
#define JITTER_RANGE_MS         8       // Time Hopping sapması (+/- 8 ms)
#define CCA_THRESHOLD_DBM       -78     // Kanal meşguliyet eşiği (dBm)
#define MAX_DEFER_MS            12      // Tahmin modelinin maksimum erteleme süresi (ms)
#define DEFER_STEP_MS           2       // Kanal meşgulse bekleme adımı (ms)

uint8_t broadcastAddress[] = {0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF};

typedef struct struct_message {
  uint32_t seq_num;
  uint32_t tx_millis;
  uint8_t dummy_payload[24]; // Toplam 32 bayt
} struct_message;

struct_message myData;
uint32_t currentSeq = 0;
unsigned long lastTxTime = 0;
unsigned long nextInterval = BASE_PERIOD_MS;

// Pattern Prediction (Öğrenme Tabanlı Zamanlama) Değişkenleri
float learnedBusyProb = 0.0;     // Kanalın meşgul olma olasılığı (EMA filtresi)
const float ALPHA = 0.15;        // Öğrenme hızı katsayısı
unsigned long totalDeferredMs = 0;

// Anlık kanal gürültüsünü / aktivitesini ölçen hafif tarayıcı
int8_t sampleChannelNoise() {
  wifi_promiscuous_pkt_type_t dummy;
  // Wi-Fi arayüzünün anlık gürültü tabanını oku
  int8_t noise = -95;
  wifi_ap_record_t ap_info;
  if (esp_wifi_sta_get_ap_info(&ap_info) == ESP_OK) {
    noise = ap_info.rssi;
  }
  return noise;
}

// Donanımsal rastgele zaman atlama hesaplayıcı
unsigned long computeTimeHoppingInterval() {
  int32_t offset = (int32_t)(esp_random() % (2 * JITTER_RANGE_MS + 1)) - JITTER_RANGE_MS;
  return (unsigned long)(BASE_PERIOD_MS + offset);
}

void setup() {
  Serial.begin(115200);

  WiFi.mode(WIFI_STA);
  WiFi.disconnect();

  // Kanalı 6'ya sabitle
  esp_wifi_set_promiscuous(true);
  esp_wifi_set_channel(WIFI_CHANNEL, WIFI_SECOND_CHAN_NONE);
  esp_wifi_set_promiscuous(false);

  if (esp_now_init() != ESP_OK) {
    Serial.println("HATA: ESP-NOW baslatilamadi!");
    return;
  }

  esp_now_peer_info_t peerInfo = {};
  memcpy(peerInfo.peer_addr, broadcastAddress, 6);
  peerInfo.channel = WIFI_CHANNEL;
  peerInfo.encrypt = false;

  if (esp_now_add_peer(&peerInfo) != ESP_OK) {
    Serial.println("HATA: Broadcast peer eklenemedi!");
    return;
  }

  for (int i = 0; i < 24; i++) {
    myData.dummy_payload[i] = 0xAA;
  }

  if (EXPERIMENT_MODE == MODE_BASELINE) {
    nextInterval = BASE_PERIOD_MS;
    Serial.println("AKTIF MOD: 0 - BASELINE (Sabit 20 ms)");
  } else if (EXPERIMENT_MODE == MODE_TIME_HOPPING) {
    nextInterval = computeTimeHoppingInterval();
    Serial.println("AKTIF MOD: 1 - TIME HOPPING (20 +/- 8 ms)");
  } else {
    nextInterval = BASE_PERIOD_MS;
    Serial.println("AKTIF MOD: 2 - PATTERN PREDICTION (Adaptif Zamanlama)");
  }
}

void sendPacket(unsigned long now) {
  currentSeq++;
  myData.seq_num = currentSeq;
  myData.tx_millis = now;
  esp_now_send(broadcastAddress, (uint8_t *)&myData, sizeof(myData));
  lastTxTime = now;
  totalDeferredMs = 0;
}

void loop() {
  unsigned long now = millis();

  if (EXPERIMENT_MODE == MODE_BASELINE) {
    if (now - lastTxTime >= BASE_PERIOD_MS) {
      sendPacket(now);
    }
  } 
  else if (EXPERIMENT_MODE == MODE_TIME_HOPPING) {
    if (now - lastTxTime >= nextInterval) {
      sendPacket(now);
      nextInterval = computeTimeHoppingInterval();
    }
  } 
  else if (EXPERIMENT_MODE == MODE_PATTERN_PREDICTION) {
    if (now - lastTxTime >= nextInterval) {
      // Kanal durumunu örnekle ve hareketli ortalama (EMA) ile girişim olasılığını güncelle
      int8_t currentNoise = sampleChannelNoise();
      float instantBusy = (currentNoise > CCA_THRESHOLD_DBM) ? 1.0 : 0.0;
      learnedBusyProb = (ALPHA * instantBusy) + ((1.0 - ALPHA) * learnedBusyProb);

      // Kanal meşgulse ve maksimum erteleme sınırına ulaşılmadıysa paketi sessiz pencereye ötele
      if (instantBusy > 0.5 && totalDeferredMs < MAX_DEFER_MS) {
        nextInterval += DEFER_STEP_MS;
        totalDeferredMs += DEFER_STEP_MS;
      } else {
        sendPacket(now);
        // Öğrenilen girişim yoğunluğu yüksekse bir sonraki baz periyodu hafifçe kaydır (anti-sync)
        if (learnedBusyProb > 0.4) {
          nextInterval = BASE_PERIOD_MS + (esp_random() % 5);
        } else {
          nextInterval = BASE_PERIOD_MS;
        }
      }
    }
  }
}