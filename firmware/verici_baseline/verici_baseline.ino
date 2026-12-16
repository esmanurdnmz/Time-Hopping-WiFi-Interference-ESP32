#include <esp_now.h>
#include <WiFi.h>
#include <esp_wifi.h> // Kanal sabitleme fonksiyonu icin gerekli

// Broadcast MAC: ACK ve MAC katmani yeniden iletimini (retransmission) kapatir
uint8_t receiverAddress[] = {0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF}; 

constexpr uint8_t WIFI_CHANNEL = 6; 

typedef struct struct_message {
    uint32_t seq_num;
    uint32_t timestamp_tx;
    char payload[24]; 
} struct_message;

struct_message myData;
esp_now_peer_info_t peerInfo;

uint32_t sequence_counter = 0;
uint32_t sent_in_last_sec = 0;
uint32_t error_in_last_sec = 0;

unsigned long lastTxTime = 0;  
unsigned long lastStatTime = 0;

// Trafik yukunu artirmak icin periyot (ms):
// 50 ms = 20 pkt/sn | 20 ms = 50 pkt/sn | 10 ms = 100 pkt/sn
unsigned long timerDelay = 20; 

void OnDataSent(const wifi_tx_info_t *info, esp_now_send_status_t status) {
  // Broadcast modunda ACK beklenmediği için burayı boş bırakabilirsin
}

void setup() {
  Serial.begin(115200);
  WiFi.mode(WIFI_STA);
  ESP_ERROR_CHECK(esp_wifi_set_channel(WIFI_CHANNEL, WIFI_SECOND_CHAN_NONE));

  if (esp_now_init() != ESP_OK) {
    Serial.println("ESP-NOW Baslatilamadi!");
    return;
  }
  esp_now_register_send_cb(OnDataSent);
  
  memcpy(peerInfo.peer_addr, receiverAddress, 6);
  peerInfo.channel = WIFI_CHANNEL;  
  peerInfo.encrypt = false;
  
  if (esp_now_add_peer(&peerInfo) != ESP_OK){
    Serial.println("Alici (Peer) eklenemedi");
    return;
  }
  strcpy(myData.payload, "DUMMY_SENSOR_DATA_12345");
}

void loop() {
  unsigned long now = millis();

  // 1. Yuksek frekansli paket gonderimi
  if ((now - lastTxTime) >= timerDelay) {
    lastTxTime = now;
    
    myData.seq_num = sequence_counter++;
    myData.timestamp_tx = now;
    
    esp_err_t result = esp_now_send(receiverAddress, (uint8_t *) &myData, sizeof(myData));
    
    if (result == ESP_OK) {
      sent_in_last_sec++;
    } else {
      error_in_last_sec++;
    }
  }

  // 2. Seri portu yormamak icin saniyede 1 kez ozet rapor
  if ((now - lastStatTime) >= 1000) {
    lastStatTime = now;
    Serial.printf("[TX] Toplam: %lu | Son 1sn Gonderilen: %lu | Kuyruk Hatasi: %lu\n", 
                  sequence_counter, sent_in_last_sec, error_in_last_sec);
    sent_in_last_sec = 0;
    error_in_last_sec = 0;
  }
}