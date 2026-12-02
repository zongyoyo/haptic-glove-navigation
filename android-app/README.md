# 觸覺手套導航 App（Android）

讀取 Google Maps 導航通知，轉成震動／燈號指令，用 BLE 傳給左手手套。
封包格式與韌體規則見 [../docs/ble-protocol.md](../docs/ble-protocol.md)。

## 專案結構

| 路徑 | 內容 |
|---|---|
| `core/` | 純 Kotlin（不需 Android SDK）：Google Maps 通知解析 `GoogleMapsParser`、提示階段狀態機 `CueEngine`、封包格式 `GloveProtocol`、模擬路線 `SimRoute`，以及單元測試 |
| `app/.../nav/` | `MapsNotificationListener`（NotificationListenerService）、`NavHub`（導航事件集中點） |
| `app/.../glove/` | `BleGloveClient`（GATT 連線與寫入）、`GloveScanner`、`GloveController`（主流程＋心跳＋模擬＋測試）、`GloveService`（前景服務） |
| `app/.../ui/AppRoot.kt` | 左側選單（漢堡按鈕）與頁面切換 |
| `app/.../ui/screens/` | 各頁：導航、手套連線、震動測試、使用說明、關於專題、通知紀錄 |
| `app/.../ui/components/` | 共用元件：卡片、小標、狀態列、首頁的「目前提示」大卡片（方向箭頭用 Canvas 畫） |
| `app/.../ui/theme/Theme.kt` | 品牌色與字型（沿用提案簡報：墨黑、琥珀橘、米白、深棕；支援深色模式） |
| `app/.../ui/StageInfo.kt` | 各提示階段的說明文字（使用說明與震動測試共用） |
| `app/src/main/res/drawable/ic_launcher_*` | App 圖示（簡報封面的左右箭頭） |

## 畫面

選單分三組：**主要功能**（導航、手套連線、震動測試）、**說明**（使用說明、關於專題）、**開發者工具**（通知紀錄）。
第一次開啟時首頁會出現「第一次使用？」提示卡，點下去就是使用說明。

不用手機也能看所有畫面：下面的指令會用 Robolectric 在電腦上畫出各頁（含深色模式），存到 `app/build/screenshots/`。

```powershell
.\gradlew.bat :app:testDebugUnitTest --tests "*ScreenshotTest*"
```

## 編譯與安裝

需要 JDK 17 以上，以及 `local.properties` 裡的 `sdk.dir`（目前指向 `%LOCALAPPDATA%\Android\Sdk`）。

```powershell
.\gradlew.bat :core:test
```

```powershell
.\gradlew.bat :app:assembleDebug
```

APK 會在 `app/build/outputs/apk/debug/app-debug.apk`。手機開啟 USB 偵錯後可直接安裝：

```powershell
& "$env:LOCALAPPDATA\Android\Sdk\platform-tools\adb.exe" install -r app\build\outputs\apk\debug\app-debug.apk
```

也可以用 Android Studio／IntelliJ IDEA 直接開啟 `android-app` 資料夾。

## 第一次使用

App 內選單 →「使用說明」有完整圖文說明，以下是摘要：

1. 打開 App，首頁按「授予權限」（藍牙、通知）。
2. 按「開啟通知存取權設定」，把「觸覺手套導航」打開。
3. 手套先在手機的藍牙設定裡以藍牙鍵盤配對，再到選單「手套連線」按「搜尋手套」，從「已配對」裡選它。
4. 在 Google Maps 開始導航；或切到「模擬路線」按「開始模擬」。

## 解析規則要調整時

Google Maps 的通知格式沒有公開規格，目前的規則是依常見格式寫的，**還沒用真機通知驗證**。
在真機上導航一段路後，從選單打開「通知紀錄」按「全部複製」，
把內容加進 `core/src/test/.../GoogleMapsParserTest.kt` 當測試案例，再修改 `GoogleMapsParser.kt`。
