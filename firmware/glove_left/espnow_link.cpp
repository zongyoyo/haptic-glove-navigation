#include "espnow_link.h"

#include <Arduino.h>
#include <WiFi.h>
#include <esp_now.h>
#include <esp_wifi.h>
#include <freertos/FreeRTOS.h>
#include <freertos/queue.h>
#include <string.h>

#include <atomic>

#include "protocol.h"

namespace espnow_link {
namespace {
bool ready = false;
uint8_t peer[6];
bool peerIsBroadcast = true;
uint8_t pair = 0;
QueueHandle_t queue = nullptr;
uint32_t sentCount = 0;
std::atomic<uint32_t> failCount{0};  // Wi-Fi 執行緒寫、loop() 讀
std::atomic<uint32_t> rxCount{0};

void onSent(const wifi_tx_info_t*, esp_now_send_status_t status) {
  if (status != ESP_NOW_SEND_SUCCESS) failCount++;
}

// 在 Wi-Fi 工作執行緒裡呼叫：只檢查與複製，不做其他事
void onReceive(const esp_now_recv_info_t* info, const uint8_t* data, int len) {
  if (len < (int)proto::NOW_HEADER_LEN + 1 || data[0] != proto::NOW_MAGIC0 || data[1] != proto::NOW_MAGIC1 ||
      data[2] != pair) {
    return;
  }
  if (!peerIsBroadcast && memcmp(info->src_addr, peer, 6) != 0) return;  // 填了右手 MAC 就只收它
  Packet p;
  size_t n = (size_t)len - proto::NOW_HEADER_LEN;
  if (n > sizeof(p.data)) n = sizeof(p.data);
  memcpy(p.data, data + proto::NOW_HEADER_LEN, n);
  p.len = (uint8_t)n;
  rxCount++;
  xQueueSend(queue, &p, 0);
}
}  // namespace

bool begin(uint8_t channel, const uint8_t peerMac[6], uint8_t pairId) {
  memcpy(peer, peerMac, 6);
  peerIsBroadcast = true;
  for (int i = 0; i < 6; i++) {
    if (peer[i] != 0xFF) peerIsBroadcast = false;
  }
  pair = pairId;
  queue = xQueueCreate(8, sizeof(Packet));

  // ESP-NOW 需要 Wi-Fi 開在 STA 模式（不用連線到基地台）。
  // 和 BLE 共存時必須保持 Wi-Fi 省電模式（預設值），不要呼叫 WiFi.setSleep(false)。
  WiFi.mode(WIFI_STA);
  WiFi.disconnect();
  esp_wifi_set_channel(channel, WIFI_SECOND_CHAN_NONE);

  if (esp_now_init() != ESP_OK) {
    Serial.println("[ESP-NOW] 初始化失敗");
    return false;
  }
  esp_now_peer_info_t info = {};
  memcpy(info.peer_addr, peer, 6);
  info.channel = channel;
  info.ifidx = WIFI_IF_STA;
  info.encrypt = false;
  if (esp_now_add_peer(&info) != ESP_OK) {
    Serial.println("[ESP-NOW] 加入右手失敗");
    return false;
  }
  esp_now_register_recv_cb(onReceive);
  esp_now_register_send_cb(onSent);
  Serial.printf("[ESP-NOW] 就緒，頻道 %u，本機 MAC %s\n", channel, WiFi.macAddress().c_str());
  ready = true;
  return true;
}

bool forward(const uint8_t* packet, size_t len) {
  if (!ready) return false;
  uint8_t frame[proto::NOW_HEADER_LEN + 32];
  if (len > sizeof(frame) - proto::NOW_HEADER_LEN) return false;
  frame[0] = proto::NOW_MAGIC0;
  frame[1] = proto::NOW_MAGIC1;
  frame[2] = pair;
  memcpy(frame + proto::NOW_HEADER_LEN, packet, len);
  sentCount++;
  bool ok = esp_now_send(peer, frame, proto::NOW_HEADER_LEN + len) == ESP_OK;
  if (!ok) failCount++;
  return ok;
}

Stats stats() {
  return {sentCount, failCount.load(), rxCount.load()};
}

bool poll(Packet& out) {
  return queue != nullptr && xQueueReceive(queue, &out, 0) == pdTRUE;
}

}  // namespace espnow_link
