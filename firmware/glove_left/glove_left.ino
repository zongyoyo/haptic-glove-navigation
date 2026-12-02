// 機車用觸覺輔助手套：左手（主控）韌體
//
// - BLE HID：拇指按鈕 → 手機媒體鍵（播放／暫停、上下首、音量）
// - BLE 手套服務：接收 App 的導航指令 → 震動（DRV2605L＋LRA）＋燈號（WS2812B）
// - ESP-NOW：把導航指令轉給右手
//
// 協定：docs/ble-protocol.md；腳位與參數：config.h
// 板子：XIAO ESP32C3 或 ESP32 DevKit（esp32 Arduino core 3.x / 4.x）
//
// 沒有手機也能測試：序列埠（115200）輸入
//   nav <stage> <hand> [distance]   例：nav 2 1 120 → 左手「接近路口」120 m
//   phone <0|1|2>                   手機狀態：0 一般、1 來電、2 通話中
//   status                          顯示目前狀態

#include <Arduino.h>

#include "ble_link.h"
#include "buttons.h"
#include "config.h"
#include "cue_player.h"
#include "espnow_link.h"
#include "haptics.h"
#include "leds.h"
#include "protocol.h"

Haptics haptics;
Leds leds;
CuePlayer cue(proto::HAND_LEFT, haptics, leds, LINK_TIMEOUT_MS);
ClickButton btnA(PIN_BTN_A);
ClickButton btnB(PIN_BTN_B);

uint8_t phoneState = proto::PHONE_IDLE;
uint8_t batteryPercent = proto::BATTERY_UNKNOWN;
uint8_t buttonEventSeq = 0;
bool wasConnected = false;
uint32_t lastBatteryReport = 0;

// ---------------------------------------------------------------- 封包處理

void handlePacket(const uint8_t* data, size_t len, uint32_t now) {
  if (len == 0) return;
  if (data[0] == proto::TYPE_NAV) {
    proto::NavCmd cmd;
    if (!proto::parseNav(data, len, cmd)) {
      Serial.println("[指令] 導航封包格式錯誤");
      return;
    }
    cue.onCommand(cmd, now);
    espnow_link::forward(data, proto::NAV_LEN);
    static uint8_t lastPrintedStage = 0xFF, lastPrintedManeuver = 0xFF;
    if (cmd.stage != lastPrintedStage || cmd.maneuverId != lastPrintedManeuver) {
      lastPrintedStage = cmd.stage;
      lastPrintedManeuver = cmd.maneuverId;
      Serial.printf("[指令] stage=%u dir=%u dist=%u hand=%u #%u\n", cmd.stage, cmd.direction, cmd.distance,
                    cmd.handMask, cmd.maneuverId);
    }
  } else if (data[0] == proto::TYPE_PHONE && len >= proto::PHONE_LEN) {
    phoneState = data[1];
    Serial.printf("[手機] 狀態=%u\n", phoneState);
  }
}

// ---------------------------------------------------------------- 按鈕

void buttonTick() {
  // 沒有導航提示時才給輕震回饋，避免打斷轉彎提示
  static const HapticSegment tick[] = {{40, HAPTIC_TICK_STRENGTH}};
  if (cue.stage() == proto::STAGE_IDLE && !haptics.playing()) haptics.play(tick, 1, false);
}

// 按鈕對應（提案「設定狀態機：聽音樂／來電＋按下的次數」）
//   一般：A×1 播放/暫停、A×2 下一首、A×3 上一首；B×1 音量+、B×2 音量−、B 長按 靜音
//   來電／通話中：A×1 播放/暫停鍵（多數 Android 會接聽／掛斷，需實測）；B×1/×2 音量；其他不動作，避免誤切歌
void onButton(uint8_t button, uint8_t ev) {
  uint8_t code = (uint8_t)((button << 4) | ev);
  buttonEventSeq++;
  ble_link::sendStatus(batteryPercent, buttonEventSeq, code);  // App 也收得到，可自行處理（例如接電話）

  uint16_t key = 0;
  bool inCall = phoneState == proto::PHONE_RINGING || phoneState == proto::PHONE_IN_CALL;
  if (button == 1) {
    if (ev == 1) key = ble_link::KEY_PLAY_PAUSE;
    else if (ev == 2 && !inCall) key = ble_link::KEY_NEXT;
    else if (ev == 3 && !inCall) key = ble_link::KEY_PREV;
  } else {
    if (ev == 1) key = ble_link::KEY_VOL_UP;
    else if (ev == 2) key = ble_link::KEY_VOL_DOWN;
    else if (ev == ClickButton::LONG && !inCall) key = ble_link::KEY_MUTE;
  }

  Serial.printf("[按鈕] %c %s → 0x%04X\n", button == 1 ? 'A' : 'B',
                ev == ClickButton::LONG ? "長按" : (ev == 1 ? "×1" : ev == 2 ? "×2" : "×3"), key);
  if (key != 0) {
    ble_link::tapMediaKey(key);
    buttonTick();
  }
}

// ---------------------------------------------------------------- 電池

uint8_t readBatteryPercent() {
#if BATTERY_ENABLED
  float v = analogReadMilliVolts(PIN_BATTERY) * BATTERY_DIVIDER / 1000.0f;
  // 鋰聚合物電池粗估：3.3 V = 0%、4.2 V = 100%
  float pct = (v - 3.3f) / (4.2f - 3.3f) * 100.0f;
  if (pct < 0) pct = 0;
  if (pct > 100) pct = 100;
  return (uint8_t)pct;
#else
  return proto::BATTERY_UNKNOWN;
#endif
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

    unsigned stage = 0, hand = 0, dist = proto::DIST_UNKNOWN, ps = 0;
    static uint8_t testId = 100;
    if (sscanf(line, "nav %u %u %u", &stage, &hand, &dist) >= 2) {
      uint8_t pkt[proto::NAV_LEN] = {proto::TYPE_NAV, 0, (uint8_t)stage, 0, (uint8_t)(dist & 0xFF),
                                     (uint8_t)(dist >> 8), (uint8_t)hand, ++testId};
      handlePacket(pkt, sizeof(pkt), now);
    } else if (sscanf(line, "phone %u", &ps) == 1) {
      uint8_t pkt[proto::PHONE_LEN] = {proto::TYPE_PHONE, (uint8_t)ps};
      handlePacket(pkt, sizeof(pkt), now);
    } else if (strcmp(line, "status") == 0) {
      Serial.printf("BLE=%s 提示階段=%u 手機=%u 電量=%u DRV2605L=%s\n", ble_link::connected() ? "已連線" : "未連線",
                    cue.stage(), phoneState, batteryPercent, haptics.hasDriver() ? "有" : "無");
    } else if (line[0] != 0) {
      Serial.println("指令：nav <stage> <hand> [dist] | phone <0|1|2> | status");
    }
  }
}

// ---------------------------------------------------------------- 主程式

void setup() {
  Serial.begin(115200);
  delay(200);
  Serial.println("\n== 觸覺手套：左手 ==");

  leds.begin(PIN_LED, NUM_LEDS, LED_BRIGHTNESS);
  leds.solid(colors::WHITE);  // 開機白燈
  haptics.begin(PIN_SDA, PIN_SCL, HAPTIC_PWM_PIN);
  btnA.begin();
  btnB.begin();

  ble_link::begin(GLOVE_NAME);
  espnow_link::begin(ESPNOW_CHANNEL, RIGHT_GLOVE_MAC, GLOVE_PAIR_ID);

  batteryPercent = readBatteryPercent();
  if (batteryPercent != proto::BATTERY_UNKNOWN) ble_link::setBattery(batteryPercent);

  static const HapticSegment hello[] = {{120, HAPTIC_TICK_STRENGTH}, {80, 0}, {120, HAPTIC_TICK_STRENGTH}};
  haptics.play(hello, 3, false);
  delay(400);
  cue.setIdleLook(colors::BLUE, 80, 2920);  // 未連線：藍燈每 3 秒閃一下
  Serial.printf("BLE 名稱 %s，等待手機配對…\n", GLOVE_NAME);
}

void loop() {
  uint32_t now = millis();

  ble_link::Packet p;
  while (ble_link::poll(p)) handlePacket(p.data, p.len, now);
  handleSerial(now);

  bool connected = ble_link::connected();
  if (connected != wasConnected) {
    wasConnected = connected;
    Serial.printf("[BLE] %s\n", connected ? "手機已連線" : "手機已斷線");
    if (connected) cue.setIdleLook(colors::OFF, 0, 0);
    else cue.setIdleLook(colors::BLUE, 80, 2920);
    if (connected) ble_link::sendStatus(batteryPercent, buttonEventSeq, 0);
  }

  cue.update(now);
  haptics.update(now);
  leds.update(now);

  uint8_t ev = btnA.update(now);
  if (ev != ClickButton::NONE) onButton(1, ev);
  ev = btnB.update(now);
  if (ev != ClickButton::NONE) onButton(2, ev);

  if (BATTERY_ENABLED && now - lastBatteryReport >= BATTERY_REPORT_MS) {
    lastBatteryReport = now;
    batteryPercent = readBatteryPercent();
    ble_link::setBattery(batteryPercent);
    ble_link::sendStatus(batteryPercent, buttonEventSeq, 0);
  }

  delay(1);
}
