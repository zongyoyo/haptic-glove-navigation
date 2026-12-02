// 【左右手共用檔】只在 glove_left 修改，改完執行 firmware/sync-shared.ps1 複製到 glove_right。
#include "leds.h"

#include <Arduino.h>

bool Leds::begin(int pin, uint8_t count, uint8_t brightness) {
  pin_ = pin;
  count_ = count == 0 ? 1 : (count > MAX_LEDS ? MAX_LEDS : count);
  brightness_ = brightness;
  // 10 MHz → 每個 tick 0.1 µs
  ok_ = rmtInit(pin_, RMT_TX_MODE, RMT_MEM_NUM_BLOCKS_1, 10000000);
  if (!ok_) Serial.printf("[燈號] RMT 初始化失敗（GPIO%d）\n", pin_);
  show(colors::OFF);
  return ok_;
}

void Leds::off() {
  blinking_ = false;
  color_ = colors::OFF;
  show(colors::OFF);
}

void Leds::solid(Rgb color) {
  blinking_ = false;
  color_ = color;
  show(color);
}

void Leds::blink(Rgb color, uint16_t onMs, uint16_t offMs) {
  color_ = color;
  onMs_ = onMs;
  offMs_ = offMs;
  blinking_ = true;
  phaseStart_ = millis();
  lit_ = true;
  show(color_);
}

void Leds::setBlinkTiming(uint16_t onMs, uint16_t offMs) {
  onMs_ = onMs;
  offMs_ = offMs;
}

void Leds::update(uint32_t now) {
  if (!blinking_) return;
  uint32_t phaseLen = lit_ ? onMs_ : offMs_;
  if (now - phaseStart_ < phaseLen) return;
  phaseStart_ = now;
  lit_ = !lit_;
  show(lit_ ? color_ : colors::OFF);
}

void Leds::show(Rgb c) {
  if (!ok_) return;
  if (shownValid_ && c.r == shown_.r && c.g == shown_.g && c.b == shown_.b) return;
  shown_ = c;
  shownValid_ = true;

  // 套用亮度，WS2812B 的順序是 G-R-B
  uint8_t bytes[3] = {
      (uint8_t)((c.g * brightness_) / 255),
      (uint8_t)((c.r * brightness_) / 255),
      (uint8_t)((c.b * brightness_) / 255),
  };
  static rmt_data_t data[MAX_LEDS * 24];
  size_t i = 0;
  for (uint8_t led = 0; led < count_; led++) {
    for (uint8_t k = 0; k < 3; k++) {
      for (int bit = 7; bit >= 0; bit--) {
        bool one = bytes[k] & (1 << bit);
        data[i].level0 = 1;
        data[i].duration0 = one ? 8 : 4;  // T1H 0.8 µs / T0H 0.4 µs
        data[i].level1 = 0;
        data[i].duration1 = one ? 4 : 8;  // T1L 0.4 µs / T0L 0.8 µs
        i++;
      }
    }
  }
  rmtWrite(pin_, data, i, RMT_WAIT_FOR_EVER);
}
