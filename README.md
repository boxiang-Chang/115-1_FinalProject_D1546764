# 宿舍防霉與監溫系統

以 ESP32 為主軸，結合 MQTT 與 Node-RED 即時監測，達到自行設定溫濕度警戒發報。

---

## 1. 解決的情境（使用者故事）

- **情境痛點**：以往在家中都有現成的家電（如除濕機、冷氣或溫濕度計）可以直接得知室內溫濕度；現在第一次獨自外出租屋／住宿，日常生活中常常會忽略環境溫濕度的變化，等到發現時往往已經太悶熱、太冷或開始發霉。
- **使用者故事**：身為**第一次在外租屋／住宿的學生**，我希望**能透過即時監測系統掌握房間的溫濕度，並在超過自訂警戒門檻時立即發出聲光與儀表板告警**，因為**這樣可以及時開窗、開除濕或調整冷暖氣，避免室內濕度過高造成衣物與物品發霉，或因溫度過高／過低影響居住舒適與健康**。

---

## 2. 硬體清單（Bill of Materials）與接線表

### 2.1 硬體清單
| 項目 | 元件名稱 | 數量 | 說明 |
| :---: | :--- | :---: | :--- |
| 1 | ESP32 開發板 | 1 | 主控晶片，負責讀取感測器並透過 Wi-Fi 發布 MQTT 訊息 |
| 2 | DHT22 溫濕度感測模組 | 1 | 量測環境溫度與相對濕度 |
| 3 | HC-SR04 超音波測距模組 | 1 | 偵測距離變化（輔助感測） |
| 4 | 紅色 LED / 藍色 LED（含 220 Ω 限流電阻） | 各 1 | 本地視覺警示燈號（正常熄滅、預警亮藍燈、警報亮紅燈） |
| 5 | MH-FMD 無源蜂鳴器 | 1 | 透過 PWM 控制發聲，於超過警戒值時發出聲音提醒 |
| 6 | 麵包板與杜邦線 | 1 組 | 固定元件與連接電路 |
| 7 | USB 供電線 | 1 | 提供 ESP32 5V 電源並用於燒錄程式 |

### 2.2 接線表
| 元件 | 元件腳位 | ESP32 GPIO | 工作電壓 | 備註 |
| :--- | :--- | :---: | :---: | :--- |
| DHT22 | DATA | GPIO 4 | 3.3V | 單線數位訊號，每 5 秒讀取一次 |
| HC-SR04 | TRIG | GPIO 5 | 5V / 3.3V | 超音波觸發訊號腳位 |
| HC-SR04 | ECHO | GPIO 32 | 5V / 3.3V | 超音波回波接收腳位（建議搭配電阻分壓保護 GPIO） |
| 紅色 LED | 陽極（+） | GPIO 23 | 3.3V | 異常警報（`alert`）亮紅燈 |
| 藍色 LED | 陽極（+） | GPIO 21 | 3.3V | 預警狀態（`warning`）亮藍燈 |
| 無源蜂鳴器（MH-FMD） | I/O | GPIO 25 | 3.3V | PWM 輸出（`freq=1000`），警報時鳴響 3 聲 |

---

## 3. 系統架構圖與裝置爆炸圖

### 圖 3-1 系統與網路架構圖
![系統與網路架構圖](docs/architecture.png)

- **資料流向**：
  `ESP32（DHT22 / HC-SR04）` → `Wi-Fi` → `MQTT Broker (mqtt.clearsky.idv.tw:1883)` → `電腦端 Python (src/main.py) 寫入 CSV 並分析` ＆ `Node-RED (1880) 訂閱並繪製 Dashboard`

### 圖 3-2 裝置設備爆炸圖
![裝置設備爆炸圖](docs/exploded_view.png)

---

## 4. MQTT Topic 規劃表

| Topic | 方向 | Payload 範例 | QoS | Retain | 說明 |
| :--- | :--- | :--- | :---: | :---: | :--- |
| `D1546764/aita/esp32/dht22` | ESP32 → Broker → Python / Node-RED | `{"sid": "D1546764", "temp": 23.6, "hum": 70.5, "distance": 15.2, "status": "alert"}` | 0 / 1 | 否 | 每 5 秒上報一次溫濕度、距離與告警狀態 |

*(註：實際部署時請確認 `esp32/main.py`、`src/main.py` 與 `node-red/flows.json` 三邊的 Topic 完全一致。)*

### 4.1 參數選擇理由與斷線／失效處理
- **QoS 選擇**：ESP32 端使用 QoS 0 定期每 5 秒發送最新環境數據，兼顧即時性與傳輸效率；電腦端 Python 訂閱時使用 QoS 1（`client.subscribe(TOPIC, qos=1)`），確保接收穩定。
- **Retain 設定**：設為**否（False）**，避免系統或 Dashboard 重新連線時讀到過期的舊溫濕度數據而誤判當前環境狀態。
- **斷線與失效處理**：
  - **Wi-Fi / MQTT 斷線**：ESP32 端透過 `try / except OSError` 捕捉發送失敗並自動嘗試重連；電腦端 `analyzer.py` 使用遞迴函式 `connect_with_retry()` 實作指數退避重試（預設最多 3 次），若仍無法連線則進入離線模式，保留本機查詢與模擬輸入功能。
  - **感測器讀取失敗或無硬體環境**：ESP32 端以 `try / except OSError` 重試讀取並沿用上一次有效讀值（或跳過本次發送）；電腦端 `src/main.py` 支援透過 CLI 選項「3. 手動輸入模擬數據」驗證門檻判斷與 CSV 寫入，確保沒有實體硬體時程式也不會崩潰。

---

## 5. 安裝與執行步驟

### 5.1 電腦端 Python 後台（使用 `uv`）
1. 進入 `src/` 目錄並同步虛擬環境與相依套件（`pyproject.toml` 與 `uv.lock`）：
   ```bash
   cd src
   uv sync
   ```
2. 複製設定檔範本為 `config.py`，並填入實際的 MQTT Broker 帳號與密碼（`config.py` 已列入 `.gitignore`，不會上傳至 GitHub）：
   ```bash
   cp config.example.py config.py
   ```
3. 啟動電腦端主程式（背景監聽 MQTT、自動寫入 `sensor_log.csv`，並提供 CLI 統計查詢選單）：
   ```bash
   uv run python main.py
   ```

### 5.2 板子端 ESP32（使用 Thonny）
1. 將 `esp32/wifi_config.example.py` 複製為 `esp32/wifi_config.py`，填入你的 Wi-Fi 名稱、密碼與 MQTT Broker 帳密（`esp32/wifi_config.py` 已列入 `.gitignore`）。
2. 使用 Thonny 將 `esp32/wifi_config.py` 與 `esp32/main.py` 上傳至 ESP32 開發板並執行。

### 5.3 Node-RED Dashboard
1. 啟動 Node-RED，點選右上角選單 → **匯入（Import）**，選擇專案中的 `node-red/flows.json`。
2. 確認 MQTT 節點的 Broker 位址與帳密設定完成後，點擊右上角 **部署（Deploy）**。
3. 開啟瀏覽器前往 `http://localhost:1880/ui`，即可查看即時溫濕度儀表板與歷史趨勢圖。

---

## 6. 已知問題與未來工作

### 6.1 已知問題
- **Wi-Fi 訊號波動**：若宿舍路由器訊號較弱，ESP32 重新連線時可能造成數秒鐘的數據間隔延長。
- **硬體保護**：HC-SR04 超音波模組 Echo 腳輸出為 5V，長期使用需確實搭配電阻分壓器降至 3.3V 以保護 ESP32 GPIO。

### 6.2 未來工作
- **遠端雙向控制**：於 Node-RED Dashboard 新增控制開關，讓使用者能遠端關閉蜂鳴器警報或動態調整溫濕度警戒門檻。
- **手機推播通知**：串接 LINE Messaging API 或 Telegram Bot，即使人不在宿舍也能在手機收到超標推播。
- **裝置外殼製作**：設計防塵透氣的 3D 列印或壓克力外殼，提升長期擺放於宿舍的整潔度與安全性。

---

## 7. 參考資料與 AI 使用聲明

### 7.1 參考資料
- 逢甲大學「基礎程式設計（一）」課程講義與期末專題規範
- MicroPython 官方文件（ESP32 `dht`、`machine.PWM`、`umqtt.simple`）
- Eclipse Paho MQTT Python Client 與 Node-RED Dashboard 官方文件

### 7.2 AI 使用聲明
- **使用工具**：Gemini Notebook
- **使用範圍**：協助規劃 Git 分批提交與 `.gitignore` 安全隔離、協助將電腦端程式模組化拆分為 `main.py` / `storage.py` / `analyzer.py`，並協助整理 `README.md` 文件架構與遞迴退避重連邏輯草稿。
- **人工修改與驗證**：所有硬體 GPIO 腳位、溫濕度警戒門檻（`HUM_HIGH`、`TEMP_HIGH`、`TEMP_LOW` 等）、MQTT Topic 與帳密設定皆由本人依實作環境調整，並親自完成 Thonny 實機燒錄測試、終端機 `uv run python main.py` 連線收值與 Node-RED 儀表板驗證。
