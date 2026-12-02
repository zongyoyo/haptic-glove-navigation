// ESP-NOW：把手機送來的導航封包原封不動轉給右手。
#pragma once
#include <stddef.h>
#include <stdint.h>

namespace espnow_link {

bool begin(uint8_t channel, const uint8_t peerMac[6], uint8_t pairId);

/** 加上 'H''G'+配對編號 的標頭後送出。 */
bool forward(const uint8_t* packet, size_t len);

}  // namespace espnow_link
