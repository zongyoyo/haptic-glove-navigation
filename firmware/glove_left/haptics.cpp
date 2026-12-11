// 【左右手共用檔】只在 glove_left 修改，改完執行 firmware/sync-shared.ps1 複製到 glove_right。
#include "haptics.h"

#include <Arduino.h>
#include <Preferences.h>
#include <Wire.h>
#include <math.h>

#include "config.h"

// LRA 驅動電壓（各手的 config.h 可覆寫）
#ifndef LRA_RATED_VRMS
#define LRA_RATED_VRMS 2.0f
#endif
#ifndef LRA_PEAK_V
#define LRA_PEAK_V 3.0f
#endif
#ifndef LRA_FREQ_HZ
#define LRA_FREQ_HZ 200
#endif
#ifndef HAPTIC_MOTOR_LRA
#define HAPTIC_MOTOR_LRA 0
#endif
#ifndef ERM_RATED_V
#define ERM_RATED_V 3.0f
#endif
#ifndef ERM_PEAK_V
#define ERM_PEAK_V 3.3f
#endif

namespace {
const uint8_t DRV_ADDR = 0x5A;
// DRV2605L 暫存器
const uint8_t REG_STATUS = 0x00;
const uint8_t REG_MODE = 0x01;
const uint8_t REG_RTP = 0x02;
const uint8_t REG_LIBRARY = 0x03;
const uint8_t REG_GO = 0x0C;
const uint8_t REG_RATED_VOLTAGE = 0x16;
const uint8_t REG_OD_CLAMP = 0x17;
const uint8_t REG_A_CAL_COMP = 0x18;
const uint8_t REG_A_CAL_BEMF = 0x19;
const uint8_t REG_FEEDBACK = 0x1A;
const uint8_t REG_CONTROL1 = 0x1B;
const uint8_t REG_CONTROL3 = 0x1D;
const uint8_t REG_CONTROL4 = 0x1E;
const uint8_t REG_OL_LRA_PERIOD = 0x20;
const uint8_t REG_LRA_PERIOD = 0x22;
const uint8_t MODE_RTP = 0x05;
const uint8_t MODE_AUTO_CAL = 0x07;
}  // namespace

// 閉迴路設定＋自動校正（DRV2605L 資料表 8.5.6）。
// 出廠預設 RATED_VOLTAGE = 0x3E 偏低，而且沒校正時 BEMF 增益（LRA 還有共振追蹤）不準，震感偏弱。
// 校正時馬達會震約 1 秒（剛好當作開機提示）。
// lra = true：線性諧振馬達（交流驅動）；false：偏心轉子 ERM（直流驅動）。兩種外觀很像，接錯模式會震得很弱。
// 回到 RTP 模式（波形由韌體計時）
void Haptics::enterRtp() {
  // RTP 資料格式：LRA 閉迴路用無號數（0x00 = 停、0xFF = 最大）。
  // ERM 開迴路是雙向驅動，無號數時 0x80 才是 0 V、0x00 是全速反轉（會停不下來），所以改用有號數（0x00 = 停、0x7F = 最大）。
  int c3 = readReg(REG_CONTROL3);
  if (c3 >= 0) writeReg(REG_CONTROL3, (uint8_t)(lra_ ? (c3 | 0x08) : (c3 & ~0x08)));
  writeReg(REG_MODE, MODE_RTP);
  lastAmp_ = -1;
  output(0);
}

// LRA 開迴路：不靠共振追蹤，以固定頻率、OD_CLAMP 電壓直接推。hz = 0 回到閉迴路。
void Haptics::setOpenLoop(uint16_t hz) {
  if (!drv_ || !lra_) return;  // 只有 LRA 有頻率可調
  stop();
  writeReg(REG_MODE, 0x00);
  int c3 = readReg(REG_CONTROL3);
  if (hz == 0) {
    if (c3 >= 0) writeReg(REG_CONTROL3, (uint8_t)(c3 & ~0x01));
    Serial.println("[震動] LRA 閉迴路");
  } else {
    if (c3 >= 0) writeReg(REG_CONTROL3, (uint8_t)(c3 | 0x01));
    writeReg(REG_OL_LRA_PERIOD, (uint8_t)constrain(lroundf(1.0f / (hz * 98.46e-6f)), 1, 127));
    Serial.printf("[震動] LRA 開迴路 %u Hz\n", hz);
  }
  enterRtp();
}

// force = false 時，若快閃記憶體裡有同一組設定的成功校正值就直接沿用，不重新校正。
bool Haptics::calibrate(bool lra, bool force) {
  lra_ = lra;
  uint8_t rated, clamp, driveTime;
  if (lra) {
    const float f = LRA_FREQ_HZ;
    const float sampleTime = 300e-6f;  // CONTROL2 SAMPLE_TIME 預設 300 µs
    rated = (uint8_t)constrain(
        lroundf(LRA_RATED_VRMS * sqrtf(1.0f - (4.0f * sampleTime + 300e-6f) * f) / 20.58e-3f), 0, 255);
    clamp = (uint8_t)constrain(lroundf(LRA_PEAK_V / 21.22e-3f), 0, 255);
    driveTime = (uint8_t)constrain(lroundf((500.0f / f - 0.5f) / 0.1f), 0, 31);  // 半個週期
  } else {
    rated = (uint8_t)constrain(lroundf(ERM_RATED_V / 21.18e-3f), 0, 255);
    clamp = (uint8_t)constrain(lroundf(ERM_PEAK_V / 21.59e-3f), 0, 255);
    driveTime = 19;  // 預設 2.4 ms
  }

  writeReg(REG_MODE, 0x00);
  writeReg(REG_RTP, 0x00);
  // N_ERM_LRA、煞車係數 ×3、迴路增益中、BEMF 增益由校正決定
  writeReg(REG_FEEDBACK, lra ? 0xB6 : 0x36);
  writeReg(REG_RATED_VOLTAGE, rated);
  writeReg(REG_OD_CLAMP, clamp);
  int c1 = readReg(REG_CONTROL1);
  if (c1 >= 0) writeReg(REG_CONTROL1, (uint8_t)((c1 & 0xE0) | driveTime));
  int c3 = readReg(REG_CONTROL3);
  if (c3 >= 0) writeReg(REG_CONTROL3, (uint8_t)(c3 & ~0x21));  // 閉迴路（取消 LRA／ERM 開迴路）
  c3 = readReg(REG_CONTROL3);
  int c4 = readReg(REG_CONTROL4);
  if (c4 >= 0) writeReg(REG_CONTROL4, (uint8_t)((c4 & 0xCF) | 0x30));  // 校正時間 1000–1200 ms
  writeReg(REG_LIBRARY, lra ? 6 : 1);                                  // 波形庫（RTP 用不到，保持一致）

  if (!lra) {
    // ERM 用開迴路：RTP 0–255 直接對應 0–OD_CLAMP 電壓，不需要校正，停止時也一定歸零。
    // （ERM 閉迴路要靠校正出的 BEMF 增益，校正失敗時會停不下來。）
    if (c3 >= 0) writeReg(REG_CONTROL3, (uint8_t)((c3 & ~0x01) | 0x20));  // ERM_OPEN_LOOP = 1
    Serial.printf("[震動] ERM 開迴路，最大 %.1f V\n", ERM_PEAK_V);
    enterRtp();
    return true;
  }

  // 上次成功的校正值（存在快閃記憶體）：設定沒變就直接沿用，不必每次開機都校正
  Preferences prefs;
  prefs.begin("haptics", false);
  const uint32_t key = (lra ? 1u << 16 : 0) | (rated << 8) | clamp;  // 馬達類型＋電壓設定
  bool saved = prefs.getUInt("key", 0xFFFFFFFF) == key;
  if (saved && !force) {
    writeReg(REG_A_CAL_COMP, prefs.getUChar("comp"));
    writeReg(REG_A_CAL_BEMF, prefs.getUChar("bemf"));
    writeReg(REG_FEEDBACK, (uint8_t)((readReg(REG_FEEDBACK) & 0xFC) | (prefs.getUChar("gain") & 0x03)));
    Serial.printf("[震動] %s 沿用上次的校正值（共振 %u Hz）；要重新校正請用序列埠 motor %s\n", lra ? "LRA" : "ERM",
                  prefs.getUShort("hz"), lra ? "lra" : "erm");
    prefs.end();
    enterRtp();
    return true;
  }

  writeReg(REG_MODE, MODE_AUTO_CAL);
  writeReg(REG_GO, 1);
  uint32_t t0 = millis();
  while ((readReg(REG_GO) & 0x01) && millis() - t0 < 2500) delay(20);

  int status = readReg(REG_STATUS);
  bool ok = status >= 0 && !(status & 0x08);
  int period = readReg(REG_LRA_PERIOD);
  uint16_t hz = (lra && period > 0) ? (uint16_t)lroundf(1.0f / (period * 98.46e-6f)) : 0;
  if (ok) {
    prefs.putUInt("key", key);
    prefs.putUChar("comp", (uint8_t)readReg(REG_A_CAL_COMP));
    prefs.putUChar("bemf", (uint8_t)readReg(REG_A_CAL_BEMF));
    prefs.putUChar("gain", (uint8_t)(readReg(REG_FEEDBACK) & 0x03));
    prefs.putUShort("hz", hz);
  } else if (saved) {
    // 這次失敗（常見原因：校正時手壓住馬達），改用上次成功的值
    writeReg(REG_A_CAL_COMP, prefs.getUChar("comp"));
    writeReg(REG_A_CAL_BEMF, prefs.getUChar("bemf"));
    writeReg(REG_FEEDBACK, (uint8_t)((readReg(REG_FEEDBACK) & 0xFC) | (prefs.getUChar("gain") & 0x03)));
  }
  prefs.end();
  if (lra) {
    Serial.printf("[震動] LRA 校正%s：額定 %.1f Vrms、上限 %.1f V，共振 %u Hz（comp=%d bemf=%d gain=%d）\n",
                  ok ? "成功" : "失敗", LRA_RATED_VRMS, LRA_PEAK_V, hz, readReg(REG_A_CAL_COMP),
                  readReg(REG_A_CAL_BEMF), readReg(REG_FEEDBACK) & 0x03);
  }
  if (!ok && saved) {
    Serial.println("[震動] 這次校正失敗（校正時別壓住馬達），改用上次成功的校正值");
  } else if (!ok && lra) {
    // 沒有可用的校正值：改用開迴路，以固定頻率、OD_CLAMP 電壓直接推，震感穩定
    int c3b = readReg(REG_CONTROL3);
    if (c3b >= 0) writeReg(REG_CONTROL3, (uint8_t)(c3b | 0x01));
    writeReg(REG_OL_LRA_PERIOD, (uint8_t)constrain(lroundf(1.0f / (LRA_FREQ_HZ * 98.46e-6f)), 1, 127));
    Serial.printf("[震動] 校正失敗，改用開迴路 %d Hz 驅動；可用序列埠 motor lra 重新校正（校正時別壓住馬達）\n",
                  LRA_FREQ_HZ);
  }

  enterRtp();
  return ok;
}

// I²C 匯流排解鎖：DRV2605L 若在傳輸中途被打斷（雜訊、ESP32 重開機），會一直把 SDA 拉低，
// 之後所有 I²C 都失敗、停止指令送不出去（馬達停不下來），而且 ESP32 重開機也解不掉。
// 手動送最多 9 個 SCL 時脈讓它把那個位元組送完，再送 STOP，匯流排就恢復。
static bool i2cBusRecover(int sda, int scl) {
  pinMode(sda, INPUT_PULLUP);
  pinMode(scl, OUTPUT_OPEN_DRAIN);
  digitalWrite(scl, HIGH);
  delayMicroseconds(10);
  for (int i = 0; i < 9 && digitalRead(sda) == LOW; i++) {
    digitalWrite(scl, LOW);
    delayMicroseconds(10);
    digitalWrite(scl, HIGH);
    delayMicroseconds(10);
  }
  pinMode(sda, OUTPUT_OPEN_DRAIN);  // STOP：SCL 高時 SDA 由低變高
  digitalWrite(sda, LOW);
  delayMicroseconds(10);
  digitalWrite(scl, HIGH);
  delayMicroseconds(10);
  digitalWrite(sda, HIGH);
  delayMicroseconds(10);
  pinMode(sda, INPUT_PULLUP);
  return digitalRead(sda) == HIGH;
}

// 解鎖匯流排、找 DRV2605L、設定馬達。成功回傳 true。
bool Haptics::probe(bool verbose) {
  Wire.end();
  bool busFree = i2cBusRecover(sda_, scl_);
  Wire.begin(sda_, scl_);
  Wire.setClock(100000);  // 100 kHz：馬達線就在旁邊，慢一點比較不怕雜訊
  int status = -1;
  for (int i = 0; i < 3 && status < 0; i++) {
    status = readReg(REG_STATUS);
    if (status < 0) delay(5);
  }
  if (status < 0) {
    if (verbose) Serial.printf("[震動] 找不到 DRV2605L（I²C 0x5A）%s\n", busFree ? "" : "：SDA 一直是低電位，檢查 SDA 線");
    return false;
  }
  if (verbose) Serial.printf("[震動] 找到 DRV2605 系列，device id=%d\n", (status >> 5) & 0x07);  // 7 = DRV2605L
  writeReg(REG_MODE, 0x00);  // 離開待機
  drv_ = true;
  calibrate(lra_);  // 馬達類型、驅動電壓（LRA 才校正）
  return true;
}

bool Haptics::begin(int sda, int scl, int pwmPin) {
  sda_ = sda;
  scl_ = scl;
  lra_ = HAPTIC_MOTOR_LRA;
  drv_ = probe(true);
  if (!drv_) {
    if (pwmPin >= 0) {
      pwmPin_ = pwmPin;
      ledcAttach(pwmPin_, 20000, 8);
      Serial.printf("[震動] 改用 PWM 腳位 %d\n", pwmPin_);
    } else {
      needRecover_ = true;  // 之後在 update() 裡每隔一段時間再找一次
    }
  }
  output(0);
  return drv_;
}

void Haptics::play(const HapticSegment* segments, uint8_t count, bool repeat) {
  if (count == 0) {
    stop();
    return;
  }
  if (count > MAX_SEGMENTS) count = MAX_SEGMENTS;
  for (uint8_t i = 0; i < count; i++) seg_[i] = segments[i];
  count_ = count;
  index_ = 0;
  repeat_ = repeat;
  playing_ = true;
  segStart_ = millis();
  output(seg_[0].amp);
}

void Haptics::setSegmentMs(uint8_t index, uint16_t ms) {
  if (index < count_) seg_[index].ms = ms;
}

void Haptics::stop() {
  playing_ = false;
  output(0);
}

void Haptics::update(uint32_t now) {
  // I²C 失敗後自動重連：每 0.5 秒試一次（一開始就找不到時每 3 秒一次），成功後補送目前該有的強度
  if (needRecover_ && pwmPin_ < 0 && now - lastRecoverMs_ >= (drv_ ? 500u : 3000u)) {
    lastRecoverMs_ = now;
    bool wasDrv = drv_;
    if (probe(false)) {
      needRecover_ = false;
      drv_ = true;
      Serial.println(wasDrv ? "[震動] I²C 通訊中斷，已重新連上 DRV2605L" : "[震動] DRV2605L 已連上");
      lastAmp_ = -1;
      output(playing_ ? seg_[index_].amp : 0);
    }
  }
  if (!playing_) {
    // 保險：停著的時候每秒再送一次「停」，順便檢查 I²C 還通不通（不通就會觸發上面的重連）
    if (drv_ && !needRecover_ && now - lastIdleRefreshMs_ >= 1000) {
      lastIdleRefreshMs_ = now;
      lastAmp_ = -1;
      output(0);
    }
    return;
  }
  while (now - segStart_ >= seg_[index_].ms) {
    segStart_ += seg_[index_].ms;
    index_++;
    if (index_ >= count_) {
      if (!repeat_) {
        stop();
        return;
      }
      index_ = 0;
    }
    output(seg_[index_].amp);
  }
}

void Haptics::output(uint8_t amp) {
  if (amp == lastAmp_) return;  // 沒變就不送，減少 I²C 流量
  lastAmp_ = amp;
  if (drv_) {
    if (!writeReg(REG_RTP, lra_ ? amp : (uint8_t)(amp >> 1))) {  // ERM 有號數：0–127
      lastAmp_ = -1;
      if (!needRecover_) Serial.println("[震動] I²C 寫入失敗，準備重設匯流排");
      needRecover_ = true;
    }
  } else if (pwmPin_ >= 0) {
    ledcWrite(pwmPin_, amp);
  }
}

bool Haptics::writeReg(uint8_t reg, uint8_t value) {
  Wire.beginTransmission(DRV_ADDR);
  Wire.write(reg);
  Wire.write(value);
  return Wire.endTransmission() == 0;
}

int Haptics::readReg(uint8_t reg) {
  Wire.beginTransmission(DRV_ADDR);
  Wire.write(reg);
  if (Wire.endTransmission(false) != 0) return -1;
  if (Wire.requestFrom((int)DRV_ADDR, 1) != 1) return -1;
  return Wire.read();
}
