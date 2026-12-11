// 【左右手共用檔】只在 glove_left 修改，改完執行 firmware/sync-shared.ps1 複製到 glove_right。
// 震動：DRV2605L（I²C）以 RTP 模式驅動 LRA，節奏由韌體自己計時，所以可以精確控制「長−短−長」。
// 右手韌體也用同一份（見第一行）。
#pragma once
#include <stdint.h>

struct HapticSegment {
  uint16_t ms;   // 持續時間
  uint8_t amp;   // 強度 0–255，0 = 停
};

class Haptics {
 public:
  static const uint8_t MAX_SEGMENTS = 12;

  /** sda/scl：DRV2605L 腳位；pwmPin：沒有 DRV2605L 時的備用 PWM 腳位（-1 不用）。回傳是否找到 DRV2605L。 */
  bool begin(int sda, int scl, int pwmPin);

  /** 播放一段節奏；repeat = true 會一直循環到 stop() 或下一次 play()。 */
  void play(const HapticSegment* segments, uint8_t count, bool repeat);

  /** 循環播放中修改某一段的長度（用來讓「接近路口」越近越密）。 */
  void setSegmentMs(uint8_t index, uint16_t ms);

  void stop();
  bool playing() const { return playing_; }
  void update(uint32_t now);

  /** 設定馬達類型並自動校正（馬達會震約 1 秒）；force = false 時沿用已存的校正值。lra = false 為 ERM 偏心轉子馬達（開迴路，不校正）。回傳校正是否成功。 */
  bool calibrate(bool lra, bool force = false);
  bool isLra() const { return lra_; }
  /** LRA 開迴路固定頻率驅動（hz = 0 回到閉迴路）。 */
  void setOpenLoop(uint16_t hz);

  bool hasDriver() const { return drv_; }
  bool available() const { return drv_ || pwmPin_ >= 0; }

 private:
  bool probe(bool verbose);
  void enterRtp();
  void output(uint8_t amp);
  bool writeReg(uint8_t reg, uint8_t value);
  int readReg(uint8_t reg);

  HapticSegment seg_[MAX_SEGMENTS];
  uint8_t count_ = 0;
  uint8_t index_ = 0;
  bool repeat_ = false;
  bool playing_ = false;
  uint32_t segStart_ = 0;
  bool drv_ = false;
  bool lra_ = true;
  int pwmPin_ = -1;
  int lastAmp_ = -1;
  int sda_ = -1;
  int scl_ = -1;
  bool needRecover_ = false;
  uint32_t lastRecoverMs_ = 0;
  uint32_t lastIdleRefreshMs_ = 0;
};
