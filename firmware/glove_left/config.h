// 左手手套設定：腳位、名稱、強度。改硬體接線時只需要改這個檔案。
#pragma once
#include <stdint.h>

// ---------------- 裝置 ----------------
#define GLOVE_NAME "HapticGlove-L"  // 名稱含 Glove，App 搜尋清單會排在最前面

// 左右手配對編號：兩隻手套要一致。成果展現場多組同時使用 ESP-NOW 時，靠它避免收到別組的封包。
#define GLOVE_PAIR_ID 9

// ESP-NOW 頻道：左右手要一致（1–13）
#define ESPNOW_CHANNEL 1

// 右手 MAC 位址。全 0xFF 代表廣播（右手韌體用 GLOVE_PAIR_ID 過濾）；
// 知道右手 MAC 後填進來改成單播，可靠度較高（有 MAC 層重送）。
static const uint8_t RIGHT_GLOVE_MAC[6] = {0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF};

// ---------------- 腳位 ----------------
#if defined(CONFIG_IDF_TARGET_ESP32C3)
// Seeed XIAO ESP32C3（材料表的板子）
#define PIN_BTN_A 3    // D1：拇指按鈕 A（播放／曲目）
#define PIN_BTN_B 4    // D2：拇指按鈕 B（音量）
#define PIN_LED 5      // D3：WS2812B DIN
#define PIN_SDA 6      // D4：DRV2605L SDA
#define PIN_SCL 7      // D5：DRV2605L SCL
#define PIN_BATTERY 2  // D0/A0：電池電壓（經 1:2 分壓）
#else
// 一般 ESP32 DevKit（課堂用板）
#define PIN_BTN_A 32
#define PIN_BTN_B 33
#define PIN_LED 25
#define PIN_SDA 21
#define PIN_SCL 22
#define PIN_BATTERY 34
#endif

// 按鈕接法：一端接腳位、一端接 GND（使用內部上拉，按下為 LOW）

// ---------------- 燈號 ----------------
#define NUM_LEDS 1          // 手背上的 WS2812B 顆數（最多 8）
#define LED_BRIGHTNESS 40   // 0–255；燈號只是眼角餘光輔助，不要太亮

// ---------------- 震動 ----------------
// 有 DRV2605L 就用它驅動 LRA；偵測不到時，若有設定 HAPTIC_PWM_PIN 就改用 PWM 直接驅動
// （ERM 偏心馬達＋電晶體，原型測試用）。-1 表示不使用。
#define HAPTIC_PWM_PIN -1
#define HAPTIC_STRENGTH 230  // 震動強度 0–255
#define HAPTIC_TICK_STRENGTH 160  // 按鈕回饋的輕震強度

// ---------------- 電池 ----------------
#define BATTERY_ENABLED 0        // 接好分壓電路後改成 1
#define BATTERY_DIVIDER 2.0f     // 分壓比（電池電壓 / 腳位電壓）
#define BATTERY_REPORT_MS 30000  // 回報間隔

// ---------------- 時間 ----------------
#define LINK_TIMEOUT_MS 3000  // 超過這麼久沒收到手機指令就停止提示（見 docs/ble-protocol.md）
