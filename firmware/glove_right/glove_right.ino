// 機車用觸覺輔助手套：右手韌體
//
// 右手握油門：透過 ESP-NOW 收左手轉來的導航指令 → 震動（DRV2605L＋LRA）＋燈號（WS2812B）。
// 右手拇指按鈕（音量）的事件經 ESP-NOW 交給左手，由左手透過 BLE HID 送到手機。
// 提示規則與左手完全相同（cue_player 等為共用檔，只在 glove_left 修改後執行 firmware/sync-shared.ps1）。
//
// 協定：docs/ble-protocol.md；腳位與參數：config.h
//
// 序列埠（115200）測試指令：
//   nav <stage> <hand> [distance]   直接在右手播放（hand 要含右手 = 2 或 3）
//   btn <1|2|3|L>                   模擬右手按鈕（送給左手）
//   status                          顯示連線狀態與統計
//   mac                             顯示本機 MAC（可填到左手 config.h 改成單播）

#include <Arduino.h>
#include <WiFi.h>

#include "buttons.h"
#include "config.h"
#include "cue_player.h"
#include "espnow_rx.h"
#include "haptics.h"
#include "leds.h"
#include "protocol.h"

Haptics haptics;
Leds leds;
CuePlayer cue(proto::HAND_RIGHT, haptics, leds, LINK_TIMEOUT_MS);
ClickButton button(PIN_BTN);

uint8_t batteryPercent = proto::BATTERY_UNKNOWN;
uint32_t lastBatteryCheck = 0;
uint32_t packetsReceived = 0;

// 待機時的燈號：0 未定、1 沒收到左手、2 正常、3 低電量
uint8_t idleLook = 0;

// ---------------------------------------------------------------- 封包處理

void handlePacket(const uint8_t* data, size_t len, uint32_t now) {
  proto::NavCmd cmd;
  if (!proto::parseNav(data, len, cmd)) return;  // 右手只處理導航指令
  packetsReceived++;
  cue.onCommand(cmd, now);

  static uint8_t lastStage = 0xFF, lastManeuver = 0xFF;
  if (cmd.stage != lastStage || cmd.maneuverId != lastManeuver) {
    lastStage = cmd.stage;
    lastManeuver = cmd.maneuverId;
    Serial.printf("[指令] stage=%u dir=%u dist=%u hand=%u #%u%s\n", cmd.stage, cmd.direction, cmd.distance,
                  cmd.handMask, cmd.maneuverId, (cmd.handMask & proto::HAND_RIGHT) ? "" : "（不是給右手）");
  }
}

// ---------------------------------------------------------------- 按鈕

// 按鈕事件交給左手處理（對應的媒體鍵見 glove_left.ino 的 onButton）；這裡只負責送出和輕震回饋
void onButton(uint8_t ev) {
  bool sent = espnow_rx::sendButton(ev);
  Serial.printf("[按鈕] 右手 %s → %s\n", ev == ClickButton::LONG ? "長按" : (ev == 1 ? "×1" : ev == 2 ? "×2" : "×3"),
                sent ? "已送給左手" : "送出失敗");
  // 沒有導航提示時才輕震回饋，避免打斷轉彎提示
  static const HapticSegment tick[] = {{40, HAPTIC_TICK_STRENGTH}};
  if (sent && cue.stage() == proto::STAGE_IDLE && !haptics.playing()) haptics.play(tick, 1, false);
}

// ---------------------------------------------------------------- 電池

uint8_t readBatteryPercent() {
#if BATTERY_ENABLED
  float v = analogReadMilliVolts(PIN_BATTERY) * BATTERY_DIVIDER / 1000.0f;
  float pct = (v - 3.3f) / (4.2f - 3.3f) * 100.0f;
  if (pct < 0) pct = 0;
  if (pct > 100) pct = 100;
  return (uint8_t)pct;
#else
  return proto::BATTERY_UNKNOWN;
#endif
}

bool batteryLow() {
  return batteryPercent != proto::BATTERY_UNKNOWN && batteryPercent < BATTERY_LOW_PERCENT;
}

// 依連線與電量決定待機燈號，有變才更新
void updateIdleLook() {
  uint8_t want = batteryLow() ? 3 : (cue.linkAlive() ? 2 : 1);
  if (want == idleLook) return;
  idleLook = want;
  if (want == 3) cue.setIdleLook({255, 60, 0}, 80, 1920);       // 低電量：橘燈每 2 秒閃一下
  else if (want == 1) cue.setIdleLook(colors::BLUE, 80, 2920);  // 沒收到左手：藍燈每 3 秒閃一下
  else cue.setIdleLook(colors::OFF, 0, 0);                      // 正常：不亮
  if (want == 1) Serial.println("[連線] 沒有收到左手的指令");
  if (want == 2) Serial.println("[連線] 收到左手的指令");
}

// ---------------------------------------------------------------- 序列埠測試指令

void handleSerial(uint32_t now) {
  static char line[48];
  static size_t n = 0;
  while (Serial.available()) {
    char ch = (char)Serial.read();
    if (ch == '\r') continue;
    if (ch != '\n') {
      if (n < sizeof(line) - 1) line[n++] = ch;
      continue;
    }
    line[n] = 0;
    n = 0;

    unsigned stage = 0, hand = 0, dist = proto::DIST_UNKNOWN;
    char count = 0;
    static uint8_t testId = 100;
    if (sscanf(line, "nav %u %u %u", &stage, &hand, &dist) >= 2) {
      uint8_t pkt[proto::NAV_LEN] = {proto::TYPE_NAV, 0, (uint8_t)stage, 0, (uint8_t)(dist & 0xFF),
                                     (uint8_t)(dist >> 8), (uint8_t)hand, ++testId};
      handlePacket(pkt, sizeof(pkt), now);
    } else if (sscanf(line, "btn %c", &count) == 1 && strchr("123Ll", count)) {
      onButton((count == 'L' || count == 'l') ? ClickButton::LONG : (uint8_t)(count - '0'));
    } else if (strcmp(line, "status") == 0) {
      Serial.printf("左手連線=%s 提示階段=%u 收到=%lu 丟棄=%lu 電量=%u DRV2605L=%s 馬達=%s\n",
                    cue.linkAlive() ? "是" : "否", cue.stage(), (unsigned long)packetsReceived,
                    (unsigned long)espnow_rx::rejectedCount(), batteryPercent, haptics.hasDriver() ? "有" : "無",
                    haptics.isLra() ? "LRA" : "ERM");
    } else if (strcmp(line, "mac") == 0) {
      Serial.printf("本機 MAC：%s\n", WiFi.macAddress().c_str());
    } else if (strcmp(line, "motor lra") == 0 || strcmp(line, "motor erm") == 0) {
      haptics.stop();
      haptics.calibrate(line[6] == 'l', true);  // 會震約 1 秒；改 config.h 的 HAPTIC_MOTOR_LRA 才會在開機時記住
    } else if (strncmp(line, "freq ", 5) == 0) {
      haptics.setOpenLoop((uint16_t)atoi(line + 5));  // 0 = 閉迴路
    } else if (strncmp(line, "buzz", 4) == 0) {
      unsigned amp = 255;
      sscanf(line, "buzz %u", &amp);
      HapticSegment buzz[1] = {{1000, (uint8_t)min(amp, 255u)}};
      haptics.play(buzz, 1, false);
    } else if (line[0] != 0) {
      Serial.println("指令：nav <stage> <hand> [dist] | btn <1|2|3|L> | buzz [0-255] | motor <lra|erm> | freq <Hz|0> | status | mac");
    }
  }
}

// ---------------------------------------------------------------- 主程式

void setup() {
  Serial.begin(115200);
  delay(200);
  Serial.println("\n== 觸覺手套：右手 ==");

  leds.begin(PIN_LED, NUM_LEDS, LED_BRIGHTNESS);
  leds.solid(colors::WHITE);
  haptics.begin(PIN_SDA, PIN_SCL, HAPTIC_PWM_PIN);
  button.begin();

  espnow_rx::begin(ESPNOW_CHANNEL, LEFT_GLOVE_MAC, GLOVE_PAIR_ID);
  Serial.printf("本機 MAC：%s\n", WiFi.macAddress().c_str());

  batteryPercent = readBatteryPercent();

  static const HapticSegment hello[] = {{120, HAPTIC_TICK_STRENGTH}, {80, 0}, {120, HAPTIC_TICK_STRENGTH}};
  haptics.play(hello, 3, false);
  delay(400);
  updateIdleLook();
}

void loop() {
  uint32_t now = millis();

  espnow_rx::Packet p;
  while (espnow_rx::poll(p)) handlePacket(p.data, p.len, now);
  handleSerial(now);

  uint8_t ev = button.update(now);
  if (ev != ClickButton::NONE) onButton(ev);

  cue.update(now);
  updateIdleLook();
  haptics.update(now);
  leds.update(now);

  if (BATTERY_ENABLED && now - lastBatteryCheck >= BATTERY_CHECK_MS) {
    lastBatteryCheck = now;
    batteryPercent = readBatteryPercent();
  }

  delay(1);
}
