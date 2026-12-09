# 手套韌體

| 資料夾 | 內容 |
|---|---|
| `glove_left/` | 左手（主控）：BLE HID 媒體鍵＋接收 App 導航指令＋震動燈號＋ESP-NOW 轉給右手、收右手按鈕 |
| `glove_right/` | 右手：用 ESP-NOW 收左手轉來的指令 → 震動燈號；拇指按鈕事件經 ESP-NOW 交給左手 |
| `sync-shared.ps1` | 把左右手共用檔從 `glove_left` 複製到 `glove_right` |

協定規格：[../docs/ble-protocol.md](../docs/ble-protocol.md)

接線圖：[左手](../docs/wiring/wiring_left.svg)、[右手](../docs/wiring/wiring_right.svg)（改腳位後執行 `python docs/wiring/make_wiring.py` 重新產生，要和 `config.h` 一致）

## 左右手共用檔

`protocol.h`、`haptics.*`、`leds.*`、`cue_player.*` 左右手完全相同（檔案第一行有標示）。
Arduino IDE 無法讓兩個 sketch 共用同一個檔案，所以：

1. **只在 `glove_left` 裡修改**這些檔案。
2. 改完執行（在 `Final Project` 資料夾）：

```powershell
.\firmware\sync-shared.ps1
```

燒錄右手前可以先檢查兩邊是否一致：

```powershell
.\firmware\sync-shared.ps1 -Check
```

各手自己的設定（腳位、強度）放在各自的 `config.h`，不會被覆蓋。

## 左手：編譯與燒錄

**Arduino IDE 設定**
- 開發板：`XIAO_ESP32C3`（或課堂用的 `ESP32 Dev Module`）
- Partition Scheme：**Huge APP (3MB No OTA/1MB SPIFFS)**（預設 1.2 MB 放不下 BLE＋Wi-Fi，只剩 1%）
- 只用 esp32 core 內建函式庫，不用另外安裝。目前在 core 4.0.0-alpha1 編譯通過。

命令列：

```powershell
& "D:\App\Codes\Arduino IDE\resources\app\lib\backend\resources\arduino-cli.exe" compile --fqbn esp32:esp32:XIAO_ESP32C3:PartitionScheme=huge_app firmware\glove_left
```

## 左手：接線

![左手手套接線圖](../docs/wiring/wiring_left.svg)

| 元件 | XIAO ESP32C3 | ESP32 DevKit |
|---|---|---|
| 拇指按鈕（播放／曲目） | D1（GPIO3）↔ GND | GPIO32 ↔ GND |
| WS2812B DIN | D3（GPIO5） | GPIO25 |
| DRV2605L SDA | D4（GPIO6） | GPIO21 |
| DRV2605L SCL | D5（GPIO7） | GPIO22 |
| 電池電壓（1:2 分壓，可選） | D0（GPIO2） | GPIO34 |

- 按鈕用內部上拉，不用外加電阻。
- DRV2605L 的 OUT+／OUT− 接 LRA；VIN 接 3.3 V；IN/TRIG 不用接。
- WS2812B 用 3.3 V 供電即可（只有 1–2 顆、亮度 40/255）。
- 腳位、LED 數量、亮度、震動強度都在 `config.h`。

## 左手：行為

**按鈕**（提案的「聽音樂／來電」狀態機）：左右手各一顆。右手的按鈕事件經 ESP-NOW 交給左手，媒體鍵一律由左手送出。

| | 一般 | 來電／通話中 |
|---|---|---|
| 左手 ×1 | 播放／暫停 | 播放／暫停鍵（多數 Android 會接聽或掛斷，**需實測**） |
| 左手 ×2 | 下一首 | 不動作（避免誤觸） |
| 左手 ×3 | 上一首 | 不動作 |
| 右手 ×1 | 音量＋ | 音量＋ |
| 右手 ×2 | 音量− | 音量− |
| 右手 長按 | 靜音 | 不動作 |

按下時該隻手套會輕震一下回饋（導航提示進行中則不震，避免混淆）。每個按鈕事件也會透過 STATUS 通知 App。
「來電」狀態要由 App 送手機狀態封包才會切換（App 端尚未實作）。

**燈號**

| 狀態 | 燈號 |
|---|---|
| 開機 | 白燈＋震兩下 |
| 手機未連線 | 藍燈每 3 秒閃一下 |
| 遠距預告 | 黃燈慢閃 |
| 接近路口 | 黃燈，越近閃越快 |
| 就是下一個路口 | 綠燈 |
| 抵達／偏離 | 綠燈／紅燈 |

**震動節奏**在 `cue_player.cpp` 開頭的表格，可直接改數字調整。

## 沒有手機時的測試

序列埠監控視窗（115200，換行字元選「NL」或「Both NL & CR」）：

```
nav 1 1          左手：遠距預告
nav 2 1 150      左手：接近路口 150 m（試試 nav 2 1 40，會更密）
nav 3 1          左手：就是下一個路口
nav 4 3          雙手：抵達
nav 5 3          雙手：偏離
nav 0 0          停止
phone 1          切到來電模式
btn L 1          模擬左手按一下（播放／暫停）；btn R 2 模擬右手按兩下（音量−）
status           顯示連線、DRV2605L 是否偵測到
```

注意：3 秒內沒有新指令會自動停止（模擬手機斷線），持續提示要測久一點就連續輸入。

## 第一次和手機配對

1. 燒錄後開機，藍燈每 3 秒閃一下。
2. 手機「設定 → 藍牙 → 配對新裝置」選 `HapticGlove-L`（會被當成輸入裝置）。
3. 打開 App →「搜尋手套」→ 從「已配對」選它。

## 右手

**編譯設定**同左手（XIAO_ESP32C3 或 ESP32 Dev Module，Partition Scheme 選 Huge APP）。

**接線**：和左手相同的腳位（按鈕一樣接 D1）。

![右手手套接線圖](../docs/wiring/wiring_right.svg)

| 元件 | XIAO ESP32C3 | ESP32 DevKit |
|---|---|---|
| 拇指按鈕（音量） | D1（GPIO3）↔ GND | GPIO32 ↔ GND |
| WS2812B DIN | D3（GPIO5） | GPIO25 |
| DRV2605L SDA／SCL | D4／D5（GPIO6／7） | GPIO21／22 |
| 電池電壓（可選） | D0（GPIO2） | GPIO34 |

**配對**：左右手 `config.h` 的 `GLOVE_PAIR_ID`、`ESPNOW_CHANNEL` 要一樣（預設 9、1）。
這樣就能用了；想更確實只聽自己的左手：

1. 左手開機時序列埠會印出「本機 MAC」，填到右手 `config.h` 的 `LEFT_GLOVE_MAC`（右手按鈕事件也會改成單播）。
2. 右手序列埠輸入 `mac` 得到右手 MAC，填到左手 `config.h` 的 `RIGHT_GLOVE_MAC`（改成單播，有重送比較可靠）。

**燈號**

| 狀態 | 燈號 |
|---|---|
| 開機 | 白燈＋震兩下 |
| 沒收到左手的指令（左手沒開、或手機沒連左手） | 藍燈每 3 秒閃一下 |
| 正常待機 | 不亮 |
| 低電量（有接電池分壓時） | 橘燈每 2 秒閃一下 |
| 導航提示 | 與左手相同 |

左手每秒會轉送一次手機的心跳，所以只要手機連著左手，右手就會顯示「正常」。

**測試**

- 只有右手：序列埠輸入 `nav 2 2 150`（右手接近路口），`status` 看收到和丟掉的封包數。
- 左右手一起、不用手機：在**左手**序列埠輸入 `nav 2 2 150` 或 `nav 4 3`，左手會轉送給右手，
  右手應該跟著震動。這是驗證 ESP-NOW 最快的方法。
- 右手按鈕：按右手按鈕（或在右手序列埠輸入 `btn 1`），左手序列埠應該印出「[按鈕] 右手 ×1 → 0x00E9」（音量＋）。

## 待驗證

- BLE（HID＋手套服務）與 ESP-NOW 同時運作的穩定度（提案列的早期驗證風險）。
  用上面「左右手一起」的測試，在手機連著左手時觀察右手是否會漏掉提示（右手 `status` 的收到數應該每秒 +1）。
- DRV2605L 目前用預設額定電壓，沒有做 LRA 自動校正；震感太弱時要依馬達規格設定暫存器 0x16／0x17 並做 auto-calibration。
- 來電時 Play/Pause 鍵能否接聽，依手機廠牌而定。
