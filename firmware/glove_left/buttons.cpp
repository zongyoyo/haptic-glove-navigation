#include "buttons.h"

#include <Arduino.h>

void ClickButton::begin() {
  pinMode(pin_, INPUT_PULLUP);
}

uint8_t ClickButton::update(uint32_t now) {
  bool level = digitalRead(pin_) == LOW;  // 接 GND，按下為 LOW
  if (level != raw_) {
    raw_ = level;
    rawChanged_ = now;
  }

  if (raw_ != stable_ && now - rawChanged_ >= DEBOUNCE_MS) {
    stable_ = raw_;
    if (stable_) {
      pressedAt_ = now;
      longFired_ = false;
    } else if (!longFired_) {
      clicks_++;
      releasedAt_ = now;
      if (clicks_ >= 3) {  // 最多 3 下，到了就不用再等
        clicks_ = 0;
        return 3;
      }
    }
  }

  if (stable_ && !longFired_ && now - pressedAt_ >= LONG_MS) {
    longFired_ = true;
    clicks_ = 0;
    return LONG;
  }

  if (!stable_ && clicks_ > 0 && now - releasedAt_ >= CLICK_GAP_MS) {
    uint8_t n = clicks_;
    clicks_ = 0;
    return n;
  }
  return NONE;
}
