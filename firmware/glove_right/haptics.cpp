// 【左右手共用檔】只在 glove_left 修改，改完執行 firmware/sync-shared.ps1 複製到 glove_right。
#include "haptics.h"

#include <Arduino.h>
#include <Wire.h>

namespace {
const uint8_t DRV_ADDR = 0x5A;
// DRV2605L 暫存器
const uint8_t REG_STATUS = 0x00;
const uint8_t REG_MODE = 0x01;
const uint8_t REG_RTP = 0x02;
const uint8_t REG_LIBRARY = 0x03;
const uint8_t REG_FEEDBACK = 0x1A;
const uint8_t REG_CONTROL3 = 0x1D;
const uint8_t MODE_RTP = 0x05;
}  // namespace

bool Haptics::begin(int sda, int scl, int pwmPin) {
  Wire.begin(sda, scl);
  Wire.setClock(400000);

  int status = readReg(REG_STATUS);
  if (status >= 0) {
    int deviceId = (status >> 5) & 0x07;  // 7 = DRV2605L，3 = DRV2605
    Serial.printf("[震動] 找到 DRV2605 系列，device id=%d\n", deviceId);
    writeReg(REG_MODE, 0x00);  // 離開待機
    writeReg(REG_RTP, 0x00);
    int fb = readReg(REG_FEEDBACK);
    if (fb >= 0) writeReg(REG_FEEDBACK, (uint8_t)(fb | 0x80));  // N_ERM_LRA = 1：LRA 模式
    int c3 = readReg(REG_CONTROL3);
    if (c3 >= 0) writeReg(REG_CONTROL3, (uint8_t)(c3 | 0x08));  // RTP 資料用無號數 0–255
    writeReg(REG_LIBRARY, 6);                                    // LRA 波形庫（RTP 用不到，保持一致）
    writeReg(REG_MODE, MODE_RTP);
    drv_ = true;
  } else {
    Serial.println("[震動] 找不到 DRV2605L（I²C 0x5A）");
    drv_ = false;
  }

  if (!drv_ && pwmPin >= 0) {
    pwmPin_ = pwmPin;
    ledcAttach(pwmPin_, 20000, 8);
    Serial.printf("[震動] 改用 PWM 腳位 %d\n", pwmPin_);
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
  if (!playing_) return;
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
    writeReg(REG_RTP, amp);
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
