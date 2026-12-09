// ESP-NOW（右手）：收左手轉來的封包，檢查標頭（'H''G'＋配對編號、來源 MAC）後放進佇列；把按鈕事件送回左手。
#pragma once
#include <stddef.h>
#include <stdint.h>

namespace espnow_rx {

struct Packet {
  uint8_t len;
  uint8_t data[32];  // 已去掉 3 bytes 標頭，就是手機送給左手的原封包
};

bool begin(uint8_t channel, const uint8_t allowedMac[6], uint8_t pairId);

/** 在 loop() 取出一包。 */
bool poll(Packet& out);

/** 把按鈕事件（次數 1–3 或 proto::EVENT_LONG）送給左手。廣播時同一序號連送幾次，左手會去重。 */
bool sendButton(uint8_t event);

/** 統計：被丟掉的封包數（配對編號或來源不符）。 */
uint32_t rejectedCount();

}  // namespace espnow_rx
