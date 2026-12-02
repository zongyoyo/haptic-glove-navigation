#include "espnow_rx.h"

#include <Arduino.h>
#include <WiFi.h>
#include <esp_now.h>
#include <esp_wifi.h>
#include <freertos/FreeRTOS.h>
#include <freertos/queue.h>
#include <string.h>

#include <atomic>

#include "protocol.h"

namespace espnow_rx {
namespace {
QueueHandle_t queue = nullptr;
uint8_t allowed[6];
bool anySender = true;
uint8_t pair = 0;
std::atomic<uint32_t> rejected{0};  // Wi-Fi 執行緒寫、loop() 讀

// 在 Wi-Fi 工作執行緒裡呼叫：只檢查與複製，不做其他事
void onReceive(const esp_now_recv_info_t* info, const uint8_t* data, int len) {
  if (len < (int)proto::NOW_HEADER_LEN + 1 || data[0] != proto::NOW_MAGIC0 || data[1] != proto::NOW_MAGIC1 ||
      data[2] != pair) {
    rejected++;
    return;
  }
  if (!anySender && memcmp(info->src_addr, allowed, 6) != 0) {
    rejected++;
    return;
  }
  Packet p;
  size_t n = (size_t)len - proto::NOW_HEADER_LEN;
  if (n > sizeof(p.data)) n = sizeof(p.data);
  memcpy(p.data, data + proto::NOW_HEADER_LEN, n);
  p.len = (uint8_t)n;
  xQueueSend(queue, &p, 0);
}
}  // namespace

bool begin(uint8_t channel, const uint8_t allowedMac[6], uint8_t pairId) {
  queue = xQueueCreate(8, sizeof(Packet));
  memcpy(allowed, allowedMac, 6);
  anySender = true;
  for (int i = 0; i < 6; i++) {
    if (allowed[i] != 0xFF) anySender = false;
  }
  pair = pairId;

  WiFi.mode(WIFI_STA);
  WiFi.disconnect();
  esp_wifi_set_channel(channel, WIFI_SECOND_CHAN_NONE);

  if (esp_now_init() != ESP_OK) {
    Serial.println("[ESP-NOW] 初始化失敗");
    return false;
  }
  esp_now_register_recv_cb(onReceive);
  Serial.printf("[ESP-NOW] 就緒，頻道 %u，配對編號 %u，%s\n", channel, pairId,
                anySender ? "接受任何來源" : "只接受指定的左手 MAC");
  return true;
}

bool poll(Packet& out) {
  return queue != nullptr && xQueueReceive(queue, &out, 0) == pdTRUE;
}

uint32_t rejectedCount() {
  return rejected.load();
}

}  // namespace espnow_rx
