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

}  // namespace espnow_link
