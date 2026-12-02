// 【左右手共用檔】只在 glove_left 修改，改完執行 firmware/sync-shared.ps1 複製到 glove_right。
// WS2812B 燈號（用 ESP32 的 RMT 產生時序，不需外部函式庫）。
#pragma once
#include <stdint.h>

struct Rgb {
  uint8_t r, g, b;
};

namespace colors {
static const Rgb OFF = {0, 0, 0};
static const Rgb YELLOW = {255, 150, 0};
static const Rgb GREEN = {0, 255, 40};
static const Rgb RED = {255, 0, 0};
static const Rgb BLUE = {0, 60, 255};
static const Rgb WHITE = {255, 255, 255};
}  // namespace colors

class Leds {
 public:
  static const uint8_t MAX_LEDS = 8;

  bool begin(int pin, uint8_t count, uint8_t brightness);

  void off();
  void solid(Rgb color);
  /** 閃爍：亮 onMs、暗 offMs 循環。 */
  void blink(Rgb color, uint16_t onMs, uint16_t offMs);
  /** 閃爍中改週期（不會重新開始）。 */
  void setBlinkTiming(uint16_t onMs, uint16_t offMs);
  void update(uint32_t now);

 private:
  void show(Rgb color);

  int pin_ = -1;
  uint8_t count_ = 1;
  uint8_t brightness_ = 255;
  bool ok_ = false;

  Rgb color_ = colors::OFF;
  bool blinking_ = false;
  uint16_t onMs_ = 0, offMs_ = 0;
  uint32_t phaseStart_ = 0;
  bool lit_ = false;
  bool shownValid_ = false;
  Rgb shown_ = colors::OFF;
};
