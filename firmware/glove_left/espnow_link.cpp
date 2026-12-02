#include "espnow_link.h"

#include <Arduino.h>
#include <WiFi.h>
#include <esp_now.h>
#include <esp_wifi.h>
#include <string.h>

#include "protocol.h"

namespace espnow_link {
namespace {
bool ready = false;
uint8_t peer[6];
uint8_t pair = 0;
}  // namespace

bool begin(uint8_t channel, const uint8_t peerMac[6], uint8_t pairId) {
  memcpy(peer, peerMac, 6);
  pair = pairId;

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
  return esp_now_send(peer, frame, proto::NOW_HEADER_LEN + len) == ESP_OK;
}

}  // namespace espnow_link
