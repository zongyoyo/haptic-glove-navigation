// 【左右手共用檔】只在 glove_left 修改，改完執行 firmware/sync-shared.ps1 複製到 glove_right。
// 拇指按鈕（每隻手一顆）：去彈跳＋連按次數（1–3 下）＋長按偵測。
#pragma once
#include <stdint.h>

class ClickButton {
 public:
  static const uint8_t NONE = 0;
  static const uint8_t LONG = 0x0F;

  explicit ClickButton(int pin) : pin_(pin) {}
  void begin();

  /** 每次 loop 呼叫；回傳 NONE、連按次數 1–3，或 LONG。 */
  uint8_t update(uint32_t now);

 private:
  static const uint16_t DEBOUNCE_MS = 25;
  static const uint16_t CLICK_GAP_MS = 350;  // 放開後這麼久沒再按，就結算次數
  static const uint16_t LONG_MS = 700;

  int pin_;
  bool stable_ = false;     // 去彈跳後的狀態（true = 按下）
  bool raw_ = false;
  uint32_t rawChanged_ = 0;
  uint32_t pressedAt_ = 0;
  uint32_t releasedAt_ = 0;
  uint8_t clicks_ = 0;
  bool longFired_ = false;
};
