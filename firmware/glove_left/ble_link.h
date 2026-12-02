// BLE：同一個 GATT server 同時提供
//   1. HID（Consumer Control 媒體鍵）給手機系統
//   2. 手套服務（CMD 寫入、STATUS 通知）給 App
#pragma once
#include <stddef.h>
#include <stdint.h>

namespace ble_link {

struct Packet {
  uint8_t len;
  uint8_t data[20];
};

// HID Consumer Control 用法碼（Android 都支援）
static const uint16_t KEY_PLAY_PAUSE = 0x00CD;
static const uint16_t KEY_NEXT = 0x00B5;
static const uint16_t KEY_PREV = 0x00B6;
static const uint16_t KEY_VOL_UP = 0x00E9;
static const uint16_t KEY_VOL_DOWN = 0x00EA;
static const uint16_t KEY_MUTE = 0x00E2;

void begin(const char* name);

/** 手機是否連線中（HID 或 App 任一）。 */
bool connected();

/** 取出一包 App 寫入的封包（BLE 回呼收到後先排進佇列，在 loop() 裡處理）。 */
bool poll(Packet& out);

/** 按一下再放開一個媒體鍵。 */
void tapMediaKey(uint16_t usage);

void setBattery(uint8_t percent);

/** 更新 STATUS 特徵值並通知 App。 */
void sendStatus(uint8_t battery, uint8_t eventSeq, uint8_t eventCode);

}  // namespace ble_link
