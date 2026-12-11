// 右手手套設定。右手握油門：震動、燈號、電池，加一顆拇指按鈕（音量），按鈕事件經 ESP-NOW 交給左手送到手機。
#pragma once
#include <stdint.h>

// ---------------- 配對 ----------------
// 這三項要和左手 config.h 一致
#define GLOVE_PAIR_ID 9
#define ESPNOW_CHANNEL 1

// 只接受這個 MAC 送來的封包，按鈕事件也只送給它。全 0xFF = 不檢查來源（只看配對編號）、按鈕事件用廣播。
// 左手開機時會在序列埠印出自己的 MAC，填進來可以更確實地只聽自己的左手，按鈕事件也改成單播（有 MAC 層重送）。
static const uint8_t LEFT_GLOVE_MAC[6] = {0xAC, 0x27, 0x6E, 0x82, 0x31, 0x80};  // 第 9 組左手 XIAO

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
#define HAPTIC_STRENGTH 255  // 震動強度 0–255（實際最大電壓由下面的 LRA 設定決定）
#define HAPTIC_TICK_STRENGTH 160

// 馬達類型：0 = ERM 偏心轉子馬達（直流驅動，開迴路），1 = LRA 線性諧振馬達（交流驅動，開機自動校正）。
// 硬幣型的兩種外觀幾乎一樣。實測（2026-12-10）我們買的 Ø10 硬幣馬達是 ERM：用 LRA 模式震感偏弱、校正量到的共振頻率每次都不同。
// 不確定時用序列埠 motor lra／motor erm 各試一次：ERM 模式下真正的 LRA 只會「喀」一下不會持續震。
#define HAPTIC_MOTOR_LRA 0
#define ERM_RATED_V 3.0f  // ERM 額定電壓（硬幣型 ERM 常見 3 V）
#define ERM_PEAK_V 3.3f   // ERM 最大電壓：HAPTIC_STRENGTH 255 時的電壓（受 DRV2605L 供電電壓限制）

// 以下只在 HAPTIC_MOTOR_LRA 1 時使用：LRA 驅動電壓（閉迴路＋開機自動校正，開機時會震約 1 秒）。
// 想再強一點：把 LRA_RATED_VRMS 往上調（每次 +0.2），但不要超過馬達規格書的最大電壓，太高會過熱、縮短壽命。
#define LRA_RATED_VRMS 2.0f  // 額定驅動電壓（常見硬幣型 LRA 為 1.8–2.0 Vrms）
#define LRA_PEAK_V 3.0f      // 啟動／煞車時的最大電壓
#define LRA_FREQ_HZ 200      // 預估共振頻率；校正會自己找實際值（開機訊息會印出）

// ---------------- 電池 ----------------
#define BATTERY_ENABLED 0
#define BATTERY_DIVIDER 2.0f
#define BATTERY_CHECK_MS 30000
#define BATTERY_LOW_PERCENT 15  // 低於這個值，待機時改成橘燈閃，提醒充電

// ---------------- 時間 ----------------
#define LINK_TIMEOUT_MS 3000  // 超過這麼久沒收到左手轉來的指令就停止提示
