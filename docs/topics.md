# MQTT Topic 與網路通訊規劃表

本文件說明「宿舍防霉與智慧預警系統（D1546764）」之 MQTT Broker 設定、Topic 規劃、QoS／Retain 參數選擇理由及斷線容錯機制。

---

## 1. Broker 與連線資訊

- **MQTT Broker**：`mqtt.clearsky.idv.tw`
- **Port**：`1883`（TCP）
- **認證與資安管理**：採帳號密碼驗證連線；Wi-Fi 與 Broker 帳密抽離至 `esp32/wifi_config.py`（並透過 `.gitignore` 排除上傳，僅保留範本檔 `wifi_config.example.py` 於版本庫）。
- **傳輸架構**：`ESP32 (DHT22)` → **Wi-Fi** → **MQTT Broker** → `電腦端 Python 後台 (src/main.py)` ＆ `Node-RED (Port 1880)`

---

## 2. MQTT Topic 規劃表

| Topic | 傳輸方向 | Payload 格式（範例） | QoS | Retain | 用途說明 |
| :--- | :--- | :--- | :---: | :---: | :--- |
| `D1546764/aita/esp32/dht22` | ESP32 → Broker → Python / Node-RED | `{"sid": "D1546764", "temp": 28.0, "hum": 60.0, "status": "normal"}` | 發布：`0`<br>訂閱：`1` | 否（`False`） | 每 5 秒定期上報宿舍溫濕度與警戒狀態（`normal` / `warning` / `alert`） |
| `D1546764/aita/esp32/cmd` | Dashboard → Broker → ESP32 | `buzzer_off` / `buzzer_on` | `1` | 否（`False`） | 預留遠端控制指令（如靜音／恢復蜂鳴器） |

---

## 3. QoS 與 Retain 參數選擇理由

1. **QoS 選擇**：
   - **ESP32 發布端採 `QoS 0`**：感測器每 5 秒即會上報一次最新溫濕度數據，偶爾遺失單筆封包會迅速被下一筆新數值覆蓋，採用 QoS 0 可減少握手封包、降低延遲並兼顧省電。
   - **電腦端訂閱與控制指令採 `QoS 1`**：Python 後台訂閱數據與遠端控制指令需確保至少送達一次、不漏接關鍵告警紀錄。
2. **Retain 設為「否（`False`）」**：
   - 避免電腦端程式或 Node-RED 重新連線時，立即收到 Broker 保留的**過期舊溫濕度**或**舊控制指令**，造成儀表板誤判當前宿舍狀態。

---

## 4. 斷線與失效處理機制

| 異常情境 | 系統表現 | 程式處理方式 |
| :--- | :--- | :--- |
| **Wi-Fi 斷線** | ESP32 無法連網發布數據 | 定期檢查連線狀態，斷線時重置無線介面並自動重連，待網路恢復後繼續上傳。 |
| **MQTT Broker 斷線** | 發布失敗或電腦端連線中斷 | - **ESP32 端**：以 `try / except OSError` 捕捉錯誤並自動重連。<br>- **電腦端（`analyzer.py`）**：透過遞迴函式 `connect_with_retry()` 實作**指數退避重試（1s → 2s → 4s，最多 3 次）**；超過重試上限則切入離線模式，仍可進行本機歷史查詢與手動模擬測試。 |
| **感測器讀取失敗 / 拔除** | DHT22 鬆脫或讀取超時 | 連續重試 3 次皆失敗時直接回傳 `(None, None)`，主迴圈印出「尚未讀到資料，這次不送」並跳過發布，**不沿用最後一筆舊數值**，避免誤報。 |
