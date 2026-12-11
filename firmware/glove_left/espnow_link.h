// ESP-NOW（左手）：把手機送來的導航封包原封不動轉給右手，並接收右手送來的按鈕事件。
#pragma once
#include <stddef.h>
#include <stdint.h>

namespace espnow_link {

struct Packet {
  uint8_t len;
  uint8_t data[16];  // 已去掉 3 bytes 標頭
};

bool begin(uint8_t channel, const uint8_t peerMac[6], uint8_t pairId);

/** 加上 'H''G'+配對編號 的標頭後送出。 */
bool forward(const uint8_t* packet, size_t len);

/** 在 loop() 取出一包右手送來的封包（目前只有按鈕事件）。 */
bool poll(Packet& out);

/** 轉送統計（除錯用）：送出呼叫次數、送出失敗次數（呼叫失敗或 MAC 層回報失敗）、收到右手封包數。 */
struct Stats {
  uint32_t sent;
  uint32_t failed;
  uint32_t received;
};
Stats stats();

}  // namespace espnow_link
