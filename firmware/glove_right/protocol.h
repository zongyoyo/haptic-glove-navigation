// 【左右手共用檔】只在 glove_left 修改，改完執行 firmware/sync-shared.ps1 複製到 glove_right。
// 手機 ↔ 手套封包格式，對應 docs/ble-protocol.md 與 App 的 GloveProtocol.kt。三邊要一起改。
#pragma once
#include <stddef.h>
#include <stdint.h>

namespace proto {

// GATT
static const char SERVICE_UUID[] = "7a1d0c9e-5f3e-4c8a-9e2f-b5a6c1d01000";
static const char CMD_CHAR_UUID[] = "7a1d0c9e-5f3e-4c8a-9e2f-b5a6c1d01001";
static const char STATUS_CHAR_UUID[] = "7a1d0c9e-5f3e-4c8a-9e2f-b5a6c1d01002";

// 封包第 0 個 byte 是類型
static const uint8_t TYPE_NAV = 0x01;    // 導航指令（8 bytes）
static const uint8_t TYPE_PHONE = 0x02;  // 手機狀態（2 bytes）
static const uint8_t TYPE_BUTTON = 0x03; // 右手按鈕事件（3 bytes，只走 ESP-NOW 右手 → 左手）
static const size_t NAV_LEN = 8;
static const size_t PHONE_LEN = 2;
static const size_t BUTTON_LEN = 3;

enum Stage : uint8_t {
  STAGE_IDLE = 0,
  STAGE_PREVIEW = 1,    // 遠距預告：單次短震、黃燈慢閃
  STAGE_APPROACH = 2,   // 接近路口：間斷短震越近越密、黃燈越近越快
  STAGE_NEXT_TURN = 3,  // 就是下一個路口：長−短−長、綠燈
  STAGE_ARRIVED = 4,    // 抵達：雙手、綠燈
  STAGE_OFF_ROUTE = 5,  // 偏離：雙手、紅燈
};

enum Direction : uint8_t {
  DIR_UNKNOWN = 0, DIR_STRAIGHT = 1, DIR_LEFT = 2, DIR_RIGHT = 3,
  DIR_SLIGHT_LEFT = 4, DIR_SLIGHT_RIGHT = 5, DIR_SHARP_LEFT = 6, DIR_SHARP_RIGHT = 7,
  DIR_KEEP_LEFT = 8, DIR_KEEP_RIGHT = 9, DIR_UTURN = 10, DIR_ROUNDABOUT = 11,
};

static const uint8_t HAND_LEFT = 0x01;
static const uint8_t HAND_RIGHT = 0x02;
static const uint16_t DIST_UNKNOWN = 0xFFFF;

enum PhoneState : uint8_t { PHONE_IDLE = 0, PHONE_RINGING = 1, PHONE_IN_CALL = 2 };

struct NavCmd {
  uint8_t seq;
  uint8_t stage;
  uint8_t direction;
  uint16_t distance;
  uint8_t handMask;
  uint8_t maneuverId;
};

inline bool parseNav(const uint8_t* d, size_t n, NavCmd& out) {
  if (n < NAV_LEN || d[0] != TYPE_NAV) return false;
  if (d[2] > STAGE_OFF_ROUTE) return false;
  out.seq = d[1];
  out.stage = d[2];
  out.direction = d[3];
  out.distance = (uint16_t)(d[4] | (d[5] << 8));
  out.handMask = d[6];
  out.maneuverId = d[7];
  return true;
}

// STATUS 通知（手套 → 手機）：[0]=0x01 [1]=電量% (0xFF 未知) [2]=按鈕事件序號 [3]=按鈕事件碼
// 事件碼：高 4 bit 哪隻手的按鈕（1=左手、2=右手），低 4 bit 次數（1–3）或 0xF=長按；0 表示沒有事件
static const uint8_t STATUS_VERSION = 0x01;
static const size_t STATUS_LEN = 4;
static const uint8_t BATTERY_UNKNOWN = 0xFF;
static const uint8_t EVENT_LONG = 0x0F;
static const uint8_t BUTTON_LEFT = 1;
static const uint8_t BUTTON_RIGHT = 2;

// 右手按鈕事件（ESP-NOW 右手 → 左手）：[0]=0x03 [1]=序號 [2]=次數（1–3）或 0xF=長按
// 廣播沒有 MAC 層重送，右手會同一序號連送幾次，左手看序號去重。

// ESP-NOW 左右手互傳：[0]='H' [1]='G' [2]=GLOVE_PAIR_ID，後面接封包（左 → 右：手機的原封包；右 → 左：按鈕事件）
static const uint8_t NOW_MAGIC0 = 'H';
static const uint8_t NOW_MAGIC1 = 'G';
static const size_t NOW_HEADER_LEN = 3;

}  // namespace proto
