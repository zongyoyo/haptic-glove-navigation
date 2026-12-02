// 【左右手共用檔】只在 glove_left 修改，改完執行 firmware/sync-shared.ps1 複製到 glove_right。
#include "cue_player.h"

#include <Arduino.h>

#include "config.h"

namespace {
const uint8_t S = HAPTIC_STRENGTH;

// 遠距預告：單次短震
const HapticSegment kPreview[] = {{150, S}};
// 接近路口：短震＋間隔（間隔在 enter()/onCommand() 依距離改寫第 2 段）
const HapticSegment kApproach[] = {{80, S}, {1000, 0}};
// 就是下一個路口：長−短−長，重複
const HapticSegment kNextTurn[] = {{400, S}, {150, 0}, {120, S}, {150, 0}, {400, S}, {900, 0}};
// 抵達：兩下中等＋一下長
const HapticSegment kArrived[] = {{250, S}, {150, 0}, {250, S}, {150, 0}, {600, S}};
// 偏離：急促五下
const HapticSegment kOffRoute[] = {{90, S}, {70, 0}, {90, S}, {70, 0}, {90, S}, {70, 0}, {90, S}, {70, 0}, {90, S}};

const uint16_t APPROACH_PULSE_MS = 80;

template <size_t N>
void playPattern(Haptics& h, const HapticSegment (&p)[N], bool repeat) {
  h.play(p, (uint8_t)N, repeat);
}
}  // namespace

CuePlayer::CuePlayer(uint8_t handBit, Haptics& haptics, Leds& leds, uint32_t timeoutMs)
    : handBit_(handBit), haptics_(haptics), leds_(leds), timeoutMs_(timeoutMs) {}

void CuePlayer::onCommand(const proto::NavCmd& cmd, uint32_t now) {
  bool mine = (cmd.handMask & handBit_) != 0;
  bool changed = !haveLast_ || cmd.stage != lastStage_ || cmd.maneuverId != lastManeuver_ || mine != lastMine_;

  haveLast_ = true;
  lastRx_ = now;
  lastStage_ = cmd.stage;
  lastManeuver_ = cmd.maneuverId;
  lastMine_ = mine;

  uint8_t effective = mine ? cmd.stage : (uint8_t)proto::STAGE_IDLE;
  if (changed) {
    enter(effective, cmd.distance);
  } else if (effective == proto::STAGE_APPROACH) {
    // 同一階段：只更新節奏快慢，不重新開始
    uint16_t interval = approachIntervalMs(cmd.distance);
    haptics_.setSegmentMs(1, interval - APPROACH_PULSE_MS);
    leds_.setBlinkTiming(interval / 2, interval - interval / 2);
  }
}

void CuePlayer::update(uint32_t now) {
  if (haveLast_ && now - lastRx_ > timeoutMs_) {
    Serial.println("[提示] 超過時間沒收到手機指令，停止提示");
    haveLast_ = false;
    enter(proto::STAGE_IDLE, proto::DIST_UNKNOWN);
  }
}

void CuePlayer::setIdleLook(Rgb color, uint16_t onMs, uint16_t offMs) {
  idleColor_ = color;
  idleOn_ = onMs;
  idleOff_ = offMs;
  if (stage_ == proto::STAGE_IDLE) applyIdleLook();
}

void CuePlayer::enter(uint8_t stage, uint16_t distance) {
  stage_ = stage;
  switch (stage) {
    case proto::STAGE_PREVIEW:
      playPattern(haptics_, kPreview, false);
      leds_.blink(colors::YELLOW, 500, 500);
      break;
    case proto::STAGE_APPROACH: {
      uint16_t interval = approachIntervalMs(distance);
      playPattern(haptics_, kApproach, true);
      haptics_.setSegmentMs(1, interval - APPROACH_PULSE_MS);
      leds_.blink(colors::YELLOW, interval / 2, interval - interval / 2);
      break;
    }
    case proto::STAGE_NEXT_TURN:
      playPattern(haptics_, kNextTurn, true);
      leds_.solid(colors::GREEN);
      break;
    case proto::STAGE_ARRIVED:
      playPattern(haptics_, kArrived, false);
      leds_.solid(colors::GREEN);
      break;
    case proto::STAGE_OFF_ROUTE:
      playPattern(haptics_, kOffRoute, false);
      leds_.solid(colors::RED);
      break;
    default:
      stage_ = proto::STAGE_IDLE;
      haptics_.stop();
      applyIdleLook();
      break;
  }
}

void CuePlayer::applyIdleLook() {
  if (idleOn_ == 0) {
    leds_.off();
  } else if (idleOff_ == 0) {
    leds_.solid(idleColor_);
  } else {
    leds_.blink(idleColor_, idleOn_, idleOff_);
  }
}

// 200 m → 1500 ms 一次，50 m → 400 ms 一次；距離未知時 1000 ms
uint16_t CuePlayer::approachIntervalMs(uint16_t distance) {
  if (distance == proto::DIST_UNKNOWN) return 1000;
  uint32_t ms = (uint32_t)distance * 8;
  if (ms < 300) ms = 300;
  if (ms > 1500) ms = 1500;
  return (uint16_t)ms;
}
