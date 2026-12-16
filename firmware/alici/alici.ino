#include <esp_now.h>
#include <WiFi.h>
#include <esp_wifi.h>

constexpr uint8_t WIFI_CHANNEL = 6; 

typedef struct struct_message {
    uint32_t seq_num;
    uint32_t timestamp_tx;
    char payload[24];
} struct_message;

struct_message myData;

// ESP32 Core 3.x uyumlu yeni callback imzasi
void OnDataRecv(const esp_now_recv_info_t * info, const uint8_t *incomingData, int len) {
  if (len != sizeof(myData)) return;
  uint32_t rx_time = millis();
  memcpy(&myData, incomingData, sizeof(myData));
  Serial.printf("%lu,%lu,%lu,%d\n", rx_time, myData.seq_num, myData.timestamp_tx, len);
}

void setup() {
  Serial.begin(115200);
  delay(500);
  Serial.println("RX_TIME,SEQ_NUM,TX_TIME,LEN");
  
  WiFi.mode(WIFI_STA);
  ESP_ERROR_CHECK(esp_wifi_set_channel(WIFI_CHANNEL, WIFI_SECOND_CHAN_NONE));

  if (esp_now_init() != ESP_OK) return;
  esp_now_register_recv_cb(OnDataRecv);
}

void loop() {
  delay(1); 
}