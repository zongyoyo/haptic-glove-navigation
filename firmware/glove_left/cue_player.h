// 【左右手共用檔】只在 glove_left 修改，改完執行 firmware/sync-shared.ps1 複製到 glove_right。
// 把手機送來的導航指令變成這隻手的震動與燈號。右手韌體建立 CuePlayer(proto::HAND_RIGHT, ...) 即可。
//
// 規則（docs/ble-protocol.md）：
// - 一次性提示（預告、抵達、偏離）：(stage, maneuverId) 改變時才播放，心跳重送不會重播。
// - 持續提示（接近路口、下一個路口）：一直循環；接近路口的間隔依距離調整。
// - 超過 LINK_TIMEOUT_MS 沒收到指令：停止一切提示。
#pragma once
#include <stdint.h>

#include "haptics.h"
#include "leds.h"
#include "protocol.h"

class CuePlayer {
 public:
  CuePlayer(uint8_t handBit, Haptics& haptics, Leds& leds, uint32_t timeoutMs);

  void onCommand(const proto::NavCmd& cmd, uint32_t now);
  void update(uint32_t now);

  /** 沒有在提示時燈號要顯示的樣子（例如未連線時藍燈慢閃）。 */
  void setIdleLook(Rgb color, uint16_t onMs, uint16_t offMs);

  /** 目前這隻手在提示的階段（沒收到指令或逾時都算 IDLE）。 */
  uint8_t stage() const { return stage_; }
  bool linkAlive() const { return haveLast_; }

 private:
  void enter(uint8_t stage, uint16_t distance);
  void applyIdleLook();
  static uint16_t approachIntervalMs(uint16_t distance);

  uint8_t handBit_;
  Haptics& haptics_;
  Leds& leds_;
  uint32_t timeoutMs_;

  bool haveLast_ = false;
  uint8_t lastStage_ = 0;
  uint8_t lastManeuver_ = 0;
  bool lastMine_ = false;
  uint32_t lastRx_ = 0;
  uint8_t stage_ = proto::STAGE_IDLE;

  Rgb idleColor_ = colors::OFF;
  uint16_t idleOn_ = 0, idleOff_ = 0;
};
