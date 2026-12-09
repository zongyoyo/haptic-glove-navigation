#include "ble_link.h"

#include <Arduino.h>
#include <BLEDevice.h>
#include <BLEHIDDevice.h>
#include <BLESecurity.h>
#include <BLEServer.h>
#include <BLEUtils.h>
#if defined(CONFIG_BLUEDROID_ENABLED)
#include <BLE2902.h>
#endif
#include <freertos/FreeRTOS.h>
#include <freertos/queue.h>
#include <string.h>

#include "protocol.h"

namespace ble_link {
namespace {

// Consumer Control：Report ID 1，一個 16-bit 用法碼（0 = 放開）
const uint8_t kReportMap[] = {
    0x05, 0x0C,        // Usage Page (Consumer)
    0x09, 0x01,        // Usage (Consumer Control)
    0xA1, 0x01,        // Collection (Application)
    0x85, 0x01,        //   Report ID (1)
    0x15, 0x00,        //   Logical Minimum (0)
    0x26, 0xFF, 0x03,  //   Logical Maximum (0x3FF)
    0x19, 0x00,        //   Usage Minimum (0)
    0x2A, 0xFF, 0x03,  //   Usage Maximum (0x3FF)
    0x75, 0x10,        //   Report Size (16)
    0x95, 0x01,        //   Report Count (1)
    0x81, 0x00,        //   Input (Data, Array, Absolute)
    0xC0,              // End Collection
};

BLEHIDDevice* hid = nullptr;
BLECharacteristic* mediaInput = nullptr;
BLECharacteristic* statusChar = nullptr;
QueueHandle_t rxQueue = nullptr;
volatile bool isConnected = false;

class ServerCallbacks : public BLEServerCallbacks {
  void onConnect(BLEServer*) override {
    isConnected = true;
  }
  void onDisconnect(BLEServer*) override {
    isConnected = false;
    BLEDevice::startAdvertising();  // 斷線後重新廣播，手機才能自動連回
  }
};

class CmdCallbacks : public BLECharacteristicCallbacks {
  void onWrite(BLECharacteristic* c) override {
    // 在藍牙工作執行緒裡：只複製進佇列，實際處理在 loop()
    Packet p;
    size_t n = c->getLength();
    if (n == 0) return;
    if (n > sizeof(p.data)) n = sizeof(p.data);
    memcpy(p.data, c->getData(), n);
    p.len = (uint8_t)n;
    xQueueSend(rxQueue, &p, 0);
  }
};

class SecurityCallbacks : public BLESecurityCallbacks {
  bool onSecurityRequest() override { return true; }
#if defined(CONFIG_BLUEDROID_ENABLED)
  void onAuthenticationComplete(esp_ble_auth_cmpl_t r) override {
    Serial.printf("[BLE] 配對%s\n", r.success ? "成功" : "失敗");
  }
#elif defined(CONFIG_NIMBLE_ENABLED)
  void onAuthenticationComplete(ble_gap_conn_desc* desc) override {
    Serial.printf("[BLE] 配對%s\n", desc->sec_state.encrypted ? "成功" : "失敗");
  }
#endif
  uint32_t onPassKeyRequest() override { return 0; }
  void onPassKeyNotify(uint32_t) override {}
  bool onConfirmPIN(uint32_t) override { return true; }
};

void sendMediaReport(uint16_t usage) {
  uint8_t report[2] = {(uint8_t)(usage & 0xFF), (uint8_t)(usage >> 8)};
  mediaInput->setValue(report, sizeof(report));
  mediaInput->notify();
}

}  // namespace

void begin(const char* name) {
  rxQueue = xQueueCreate(8, sizeof(Packet));

  BLEDevice::init(name);

  // HID 要求加密連線；Just Works 配對（不用輸入 PIN），綁定後手機會自動連回
  BLESecurity* security = new BLESecurity();
  security->setCapability(ESP_IO_CAP_NONE);
  security->setAuthenticationMode(true, false, true);
  BLEDevice::setSecurityCallbacks(new SecurityCallbacks());

  BLEServer* server = BLEDevice::createServer();
  server->setCallbacks(new ServerCallbacks());

  // ---- 手套服務 ----
  // 一定要在 hid->startServices() 之前建立：NimBLE（ESP32-C3）的 startServices() 會呼叫 server->start()，
  // 之後才建立的服務不會被註冊，手機就會「已連線但找不到手套服務」。
  BLEService* glove = server->createService(proto::SERVICE_UUID);
  BLECharacteristic* cmd = glove->createCharacteristic(
      proto::CMD_CHAR_UUID, BLECharacteristic::PROPERTY_WRITE | BLECharacteristic::PROPERTY_WRITE_NR);
  cmd->setCallbacks(new CmdCallbacks());

  statusChar = glove->createCharacteristic(
      proto::STATUS_CHAR_UUID, BLECharacteristic::PROPERTY_READ | BLECharacteristic::PROPERTY_NOTIFY);
#if defined(CONFIG_BLUEDROID_ENABLED)
  statusChar->addDescriptor(new BLE2902());  // NimBLE 會自動加，Bluedroid 要手動加
#endif
  uint8_t initial[proto::STATUS_LEN] = {proto::STATUS_VERSION, proto::BATTERY_UNKNOWN, 0, 0};
  statusChar->setValue(initial, sizeof(initial));
  glove->start();

  // ---- HID ----
  hid = new BLEHIDDevice(server);
  hid->manufacturer()->setValue("NCKU Group 9");
  hid->pnp(0x02, 0x303A, 0x4001, 0x0100);  // USB-IF vendor source, Espressif VID
  hid->hidInfo(0x00, 0x01);
  hid->reportMap((uint8_t*)kReportMap, sizeof(kReportMap));
  mediaInput = hid->inputReport(1);
  hid->setBatteryLevel(100);
  hid->startServices();  // 會啟動 GATT server，所有服務都要在這之前建立好

  // ---- 廣播 ----
  BLEAdvertising* adv = BLEDevice::getAdvertising();
  adv->setAppearance(0x03C0);  // Generic HID
  adv->addServiceUUID(hid->hidService()->getUUID());
  adv->setScanResponse(true);  // 名稱放在掃描回應
  adv->setMinPreferred(0x06);
  adv->setMaxPreferred(0x12);
  BLEDevice::startAdvertising();
}

bool connected() {
  return isConnected;
}

bool poll(Packet& out) {
  return rxQueue != nullptr && xQueueReceive(rxQueue, &out, 0) == pdTRUE;
}

void tapMediaKey(uint16_t usage) {
  if (!isConnected) return;
  sendMediaReport(usage);
  delay(15);  // 讓按下與放開分在不同的連線事件送出
  sendMediaReport(0);
}

void setBattery(uint8_t percent) {
  if (hid) hid->setBatteryLevel(percent);
}

void sendStatus(uint8_t battery, uint8_t eventSeq, uint8_t eventCode) {
  if (!statusChar) return;
  uint8_t v[proto::STATUS_LEN] = {proto::STATUS_VERSION, battery, eventSeq, eventCode};
  statusChar->setValue(v, sizeof(v));
  if (isConnected) statusChar->notify();
}

}  // namespace ble_link
