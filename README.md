# 機車用觸覺輔助手套

> 不用看、不用聽，雙手不離把手的導航與手機操控

國立成功大學「單晶片系統設計與應用」× 工業設計 合作期末專題（第九組）。

騎車時視覺要看路、聽覺要聽車流，**觸覺是唯一空閒的感官**。這副手套把 Google Maps 的轉彎提示變成震動與燈號：
左轉震左手、右轉震右手，越接近路口震得越密；左右手各一顆拇指按鈕，不放開把手就能切歌、調音量。

| 首頁 | 選單 | 震動測試 | 深色模式 |
|---|---|---|---|
| ![首頁](docs/screenshots/01_home_active.png) | ![選單](docs/screenshots/04_drawer.png) | ![震動測試](docs/screenshots/06_test.png) | ![深色模式](docs/screenshots/03_home_dark.png) |

## 系統架構

```
Android App ──BLE──▶ 左手手套（ESP32，主控）──ESP-NOW──▶ 右手手套（ESP32-C3）
  讀取 Google Maps        左手按鈕（播放）→ BLE HID 媒體鍵     ◀── 右手按鈕事件（音量）
  導航通知                震動（ERM＋DRV2605L）＋燈號（WS2812B）  震動＋燈號
```

## 接線

![左手手套接線圖](docs/wiring/wiring_left.svg)

右手接法相同（按鈕也接 D1，負責音量）：[右手接線圖](docs/wiring/wiring_right.svg)。燒錄步驟見 [firmware/README.md](firmware/README.md)。

## 機構

主機盒放手背、按鈕座在食指近節的拇指側，左右手鏡射對稱。尺寸、SolidWorks 建模流程與待決定事項見 [docs/mechanical/README.md](docs/mechanical/README.md)；3D 列印檔在 [`anti/`](anti/)，組裝步驟見 [組裝說明書](docs/assembly/assembly_guide.pdf)。

所有說明書與圖面的索引：[docs/README.md](docs/README.md)。

![左右手整體配置](docs/mechanical/layout_hands.svg)

## 提示方式

| 階段 | 時機 | 震動 | 燈號 |
|---|---|---|---|
| 遠距預告 | 約 500 m | 單次短震 | 黃燈慢閃 |
| 接近路口 | 約 200 m 內 | 間斷短震，越近越密 | 黃燈，越近閃越快 |
| 就是下一個路口 | 約 50 m 內 | 長−短−長 | 綠燈 |
| 抵達／偏離 | — | 雙手同時震 | 綠燈／紅燈 |

訊息用「節奏」而非「強弱」區分：機車把手本身就在震，節奏比強度容易辨識。

## 專案內容

| 資料夾 | 內容 | 說明 |
|---|---|---|
| [`android-app/`](android-app/) | Android App（Kotlin、Jetpack Compose） | [README](android-app/README.md) |
| [`firmware/glove_left/`](firmware/glove_left/) | 左手韌體（Arduino，ESP32／XIAO ESP32C3） | [README](firmware/README.md) |
| [`firmware/glove_right/`](firmware/glove_right/) | 右手韌體 | [README](firmware/README.md) |
| [`anti/`](anti/) | 3D 列印模型（STL／3MF）與產生程式 | [README](anti/README.md) |
| [`docs/`](docs/) | 說明書與圖面（索引） | [README](docs/README.md) |
| [`docs/assembly/`](docs/assembly/) | 組裝說明書 | [PDF](docs/assembly/assembly_guide.pdf) |
| [`docs/ble-protocol.md`](docs/ble-protocol.md) | 手機 ↔ 手套 BLE 協定、韌體端規則 | |
| [`docs/wiring/`](docs/wiring/) | 左右手接線圖（XIAO ESP32C3） | [左手](docs/wiring/wiring_left.svg)・[右手](docs/wiring/wiring_right.svg) |
| [`docs/mechanical/`](docs/mechanical/) | 機構配置與尺寸 | [README](docs/mechanical/README.md) |

## 目前進度

- [x] Android App：Google Maps 通知解析、提示狀態機、BLE 連線、模擬路線、震動測試、使用說明
- [x] 左手韌體：BLE HID 媒體鍵＋導航指令接收＋震動燈號＋ESP-NOW 轉送、收右手按鈕
- [x] 右手韌體：ESP-NOW 接收＋震動燈號＋音量按鈕
- [x] 機構配置規劃（docs/mechanical）
- [ ] SolidWorks 建模與試戴
- [ ] 實機測試（硬體組裝中）
- [ ] 用真實 Google Maps 通知驗證解析規則
- [ ] App 送出來電狀態、處理手套按鈕事件

## 安全提醒

手套只是輔助，請依實際路況與號誌行駛。配對、設定與測試請在停車時完成。
