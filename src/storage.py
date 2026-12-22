"""負責感測資料的 CSV 儲存與讀取模組。"""

import csv
import os
from datetime import datetime

DEFAULT_CSV_PATH = "sensor_log.csv"
FIELDNAMES = ["timestamp", "temperature", "humidity", "status"]


def save_reading(reading: dict, filepath: str = DEFAULT_CSV_PATH) -> bool:
    """將單筆感測讀數（dict）附加寫入 CSV 檔案，成功回傳 True。"""
    try:
        file_exists = os.path.exists(filepath)
        with open(filepath, mode="a", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
            if not file_exists:
                writer.writeheader()
            writer.writerow({
                "timestamp": reading.get("timestamp", datetime.now().strftime("%Y-%m-%d %H:%M:%S")),
                "temperature": reading["temperature"],
                "humidity": reading["humidity"],
                "status": reading["status"],
            })
        return True
    except (OSError, KeyError, TypeError) as e:
        print(f"[儲存錯誤] 無法寫入 {filepath}：{e}")
        return False


def load_readings(filepath: str = DEFAULT_CSV_PATH) -> list[dict]:
    """從 CSV 檔案讀取歷史感測紀錄，回傳由 dict 組成的 list。"""
    records: list[dict] = []
    if not os.path.exists(filepath):
        return records

    try:
        with open(filepath, mode="r", newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                try:
                    records.append({
                        "timestamp": row["timestamp"],
                        "temperature": float(row["temperature"]),
                        "humidity": float(row["humidity"]),
                        "status": row["status"],
                    })
                except (ValueError, KeyError):
                    # 跳過損毀的單筆資料，不讓整體讀取中斷
                    continue
    except OSError as e:
        print(f"[讀取錯誤] 無法開啟 {filepath}：{e}")

    return records


if __name__ == "__main__":
    print("storage.py 自我測試：目前筆數 =", len(load_readings()))

