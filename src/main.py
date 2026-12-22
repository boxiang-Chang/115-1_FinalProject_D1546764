"""期末專題電腦端主程式：訂閱 ESP32 MQTT 數據並提供 CLI 查詢介面。"""

import json
from datetime import datetime
import paho.mqtt.client as mqtt

from analyzer import calculate_summary, connect_with_retry, evaluate_status
from storage import load_readings, save_reading
import config

BROKER = config.BROKER
PORT = config.PORT
MQTT_USER = config.MQTT_USER
MQTT_PASS = config.MQTT_PASS
TOPIC = "D1546764/aita/esp32/dht22"


def on_connect(client, userdata, flags, reason_code, properties=None):
    """MQTT 連線成功時的回呼函式，自動訂閱專題 Topic。"""
    if reason_code == 0:
        print(f"\n[MQTT] 已連線至 {BROKER}！正在訂閱：{TOPIC}")
        client.subscribe(TOPIC, qos=1)
    else:
        print(f"\n[MQTT] 連線異常，代碼：{reason_code}")


def on_message(client, userdata, msg):
    """收到 MQTT 訊息時解析 JSON、判斷狀態並存入 CSV。"""
    try:
        payload_str = msg.payload.decode("utf-8")
        data = json.loads(payload_str)
        temp_val = data.get("temp") if data.get("temp") is not None else data.get("t")
        humi_val = data.get("hum")
        if humi_val is None:
            humi_val = data.get("humi", data.get("h"))
        temp = float(temp_val)
        humi = float(humi_val)
    except (UnicodeDecodeError, json.JSONDecodeError, TypeError, ValueError) as e:
        print(f"\n[資料格式錯誤] 忽略無效訊息：{e}")
        return

    status = evaluate_status(temp, humi)
    record = {
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "temperature": temp,
        "humidity": humi,
        "status": status,
    }
    save_reading(record)
    print(
        f"\n[收到數據] {record['timestamp']} | "
        f"溫度: {temp:.1f}°C | 濕度: {humi:.1f}% | 狀態: {status}"
    )


def show_statistics():
    """讀取 CSV 並以格式化輸出顯示統計結果。"""
    records = load_readings()
    summary = calculate_summary(records)
    if summary is None:
        print("目前尚無任何歷史紀錄。")
        return

    print("\n--- 歷史數據統計 ---")
    print(f"總筆數　：{summary['count']} 筆")
    print(f"平均溫度：{summary['avg_temp']:.2f} °C")
    print(f"平均濕度：{summary['avg_humi']:.2f} %")
    print(f"最高溫度：{summary['max_temp']:.1f} °C")
    print(f"異常次數：{summary['alert_count']} 次")


def add_manual_test():
    """讓使用者透過 CLI 手動輸入測試數據（無硬體時也可驗證邏輯）。"""
    try:
        temp = float(input("請輸入測試溫度 (°C)：").strip())
        humi = float(input("請輸入測試濕度 (%)：").strip())
    except ValueError:
        print("[輸入錯誤] 請輸入有效的數字！")
        return

    status = evaluate_status(temp, humi)
    record = {
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "temperature": temp,
        "humidity": humi,
        "status": status,
    }
    if save_reading(record):
        print(f"已寫入模擬數據 -> 溫度: {temp:.1f}°C, 濕度: {humi:.1f}%, 狀態: {status}")


def main():
    """主程式進入點：啟動 MQTT 背景監聽並執行 CLI 互動選單。"""
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    client.username_pw_set(MQTT_USER, MQTT_PASS)
    client.on_connect = on_connect
    client.on_message = on_message

    connected = connect_with_retry(client, BROKER, PORT, max_retries=3)
    if connected:
        client.loop_start()
    else:
        print("[離線模式] 無法連上 MQTT Broker，仍可使用本機查詢與模擬輸入功能。")

    try:
        while True:
            print("\n=== 溫濕度監控後台選單 ===")
            print("1. 查看歷史統計資料")
            print("2. 查看最近 5 筆紀錄")
            print("3. 手動輸入模擬數據（測試用）")
            print("4. 離開程式")
            choice = input("請選擇功能 (1-4)：").strip()

            if choice == "1":
                show_statistics()
            elif choice == "2":
                records = load_readings()
                if not records:
                    print("目前尚無紀錄。")
                else:
                    for r in records[-5:]:
                        print(
                            f"{r['timestamp']} | {r['temperature']:.1f}°C | "
                            f"{r['humidity']:.1f}% | {r['status']}"
                        )
            elif choice == "3":
                add_manual_test()
            elif choice == "4":
                print("程式結束。")
                break
            else:
                print("[提示] 無效選項，請輸入 1 到 4。")
    finally:
        if connected:
            client.loop_stop()
            client.disconnect()


if __name__ == "__main__":
    main()

