# 文件與說明書

這個資料夾放所有說明書、圖面與規格。程式碼資料夾（`android-app/`、`firmware/`、`anti/`）裡的 README 只講怎麼建置、燒錄、重新產生模型，下表也一併列出。

## 說明書

| 文件 | 內容 | 給誰看 |
|---|---|---|
| [組裝說明書（PDF）](assembly/assembly_guide.pdf) | A4 橫式 11 頁：零件清單、按鈕座、下殼（震動馬達、主電源開關、電池）、上層電路板接線、上殼、合蓋、裝上手套 | 組裝手套的人 |
| [接線圖：左手](wiring/wiring_left.svg)・[右手](wiring/wiring_right.svg) | XIAO ESP32C3 每條線接哪裡、建議線長 | 焊接的人 |
| [機構規劃](mechanical/README.md) | 手部尺寸、零件尺寸、主機盒與按鈕座配置、待決定事項 | 建模、改尺寸的人 |
| [BLE 協定](ble-protocol.md) | 手機 ↔ 手套封包格式、各提示階段、韌體端規則 | 改 App 或韌體的人 |
| [韌體說明](../firmware/README.md) | 燒錄設定、接線對照、序列埠測試指令、馬達與連線排錯 | 燒錄、除錯的人 |
| [App 說明](../android-app/README.md) | 專案結構、編譯與安裝、第一次使用、解析規則調整 | 開發 App 的人 |
| [3D 模型與列印](../anti/README.md) | 每個 STL 的用途與數量、列印參數、五金備料、修改紀錄 | 列印零件的人 |

## 資料夾

| 路徑 | 內容 | 怎麼重新產生 |
|---|---|---|
| [`assembly/`](assembly/) | 組裝說明書 PDF／HTML 與步驟圖 | `python docs/assembly/make_assembly_guide.py`（會讀 `anti/build_models.py` 的模型，需要 Microsoft Edge 轉 PDF） |
| [`wiring/`](wiring/) | 左右手接線圖 SVG | `python docs/wiring/make_wiring.py` |
| [`mechanical/`](mechanical/) | 機構配置圖、尺寸參數 | `python docs/mechanical/make_layout.py` |
| [`screenshots/`](screenshots/) | App 畫面截圖（README 用） | 從 `android-app` 的截圖測試輸出（`app/build/screenshots/`）挑選複製 |

改了零件尺寸（`anti/build_models.py`）之後，組裝說明書要重新產生，圖才會跟著更新；接線長度改在 `docs/wiring/make_wiring.py` 的 `WIRE_CM`。
