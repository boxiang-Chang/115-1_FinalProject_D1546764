"""負責溫濕度狀態判斷、統計分析與遞迴重試連線的模組。"""

import time


def evaluate_status(
    temperature: float,
    humidity: float,
    temp_limit: float = 30.0,
    humi_limit: float = 70.0,
) -> str:
    """根據溫濕度門檻判斷目前環境狀態，回傳狀態字串。"""
    if temperature >= temp_limit and humidity >= humi_limit:
        return "高溫高濕警報"
    elif temperature >= temp_limit:
        return "高溫警戒"
    elif humidity >= humi_limit:
        return "高濕警戒"
    else:
        return "正常"


def calculate_summary(records: list[dict]) -> dict | None:
    """計算歷史紀錄的溫度平均、最高溫與異常筆數；無資料時回傳 None。"""
    if not records:
        return None

    total_temp = 0.0
    total_humi = 0.0
    max_temp = records[0]["temperature"]
    alert_count = 0

    for item in records:
        temp = item["temperature"]
        humi = item["humidity"]
        total_temp += temp
        total_humi += humi
        if temp > max_temp:
            max_temp = temp
        if item["status"] != "正常":
            alert_count += 1

    count = len(records)
    return {
        "count": count,
        "avg_temp": total_temp / count,
        "avg_humi": total_humi / count,
        "max_temp": max_temp,
        "alert_count": alert_count,
    }


def connect_with_retry(
    client,
    broker: str,
    port: int = 1883,
    attempt: int = 1,
    max_retries: int = 3,
    delay: float = 1.0,
) -> bool:
    """使用遞迴實作指數退避（retry backoff）嘗試連線 MQTT Broker。

    終止條件：
    1. 連線成功 -> 回傳 True
    2. attempt > max_retries -> 超過最大重試次數，回傳 False
    """
    if attempt > max_retries:
        print(f"[連線失敗] 已重試 {max_retries} 次仍無法連上 {broker}")
        return False

    try:
        print(f"[MQTT] 第 {attempt}/{max_retries} 次嘗試連線至 {broker}:{port}...")
        client.connect(broker, port, keepalive=60)
        return True
    except Exception as e:
        print(f"[MQTT] 連線失敗 ({e})，{delay:.1f} 秒後重試...")
        time.sleep(delay)
        # 縮小問題（接近 max_retries）並將等待時間加倍
        return connect_with_retry(
            client,
            broker,
            port,
            attempt=attempt + 1,
            max_retries=max_retries,
            delay=delay * 2,
        )


if __name__ == "__main__":
    sample = [
        {"temperature": 25.5, "humidity": 60.0, "status": "正常"},
        {"temperature": 31.2, "humidity": 75.0, "status": "高溫高濕警報"},
    ]
    print("analyzer.py 自我測試：", calculate_summary(sample))

