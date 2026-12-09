// 右手手套設定。右手握油門：震動、燈號、電池，加一顆拇指按鈕（音量），按鈕事件經 ESP-NOW 交給左手送到手機。
#pragma once
#include <stdint.h>

// ---------------- 配對 ----------------
// 這三項要和左手 config.h 一致
#define GLOVE_PAIR_ID 9
#define ESPNOW_CHANNEL 1

// 只接受這個 MAC 送來的封包，按鈕事件也只送給它。全 0xFF = 不檢查來源（只看配對編號）、按鈕事件用廣播。
// 左手開機時會在序列埠印出自己的 MAC，填進來可以更確實地只聽自己的左手，按鈕事件也改成單播（有 MAC 層重送）。
static const uint8_t LEFT_GLOVE_MAC[6] = {0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF};

// ---------------- 腳位 ----------------
#if defined(CONFIG_IDF_TARGET_ESP32C3)
// Seeed XIAO ESP32C3
#define PIN_BTN 3      // D1：右手拇指按鈕（音量）
#define PIN_LED 5      // D3：WS2812B DIN
#define PIN_SDA 6      // D4：DRV2605L SDA
#define PIN_SCL 7      // D5：DRV2605L SCL
#define PIN_BATTERY 2  // D0/A0：電池電壓（經 1:2 分壓）
#else
// 一般 ESP32 DevKit
#define PIN_BTN 32
#define PIN_LED 25
#define PIN_SDA 21
#define PIN_SCL 22
#define PIN_BATTERY 34
#endif

// 按鈕接法：一端接腳位、一端接 GND（使用內部上拉，按下為 LOW）

// ---------------- 燈號 ----------------
#define NUM_LEDS 1
#define LED_BRIGHTNESS 40

// ---------------- 震動 ----------------
#define HAPTIC_PWM_PIN -1
#define HAPTIC_STRENGTH 230
#define HAPTIC_TICK_STRENGTH 160

// ---------------- 電池 ----------------
#define BATTERY_ENABLED 0
#define BATTERY_DIVIDER 2.0f
#define BATTERY_CHECK_MS 30000
#define BATTERY_LOW_PERCENT 15  // 低於這個值，待機時改成橘燈閃，提醒充電

// ---------------- 時間 ----------------
#define LINK_TIMEOUT_MS 3000  // 超過這麼久沒收到左手轉來的指令就停止提示
