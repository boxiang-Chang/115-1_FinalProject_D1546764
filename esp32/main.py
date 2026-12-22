import network
import time
import json
import dht
from machine import Pin, PWM, time_pulse_us
from umqtt.simple import MQTTClient
import wifi_config

# --- 基本與網路設定 ---
# 注意：上傳至 GitHub 前，請將帳密移至 wifi_config.py 並加入 .gitignore
STUDENT_ID = "D1546764"
WIFI_SSID = wifi_config.WIFI_SSID
WIFI_PASS = wifi_config.WIFI_PASS

MQTT_BROKER = wifi_config.MQTT_BROKER
MQTT_PORT = wifi_config.MQTT_PORT
MQTT_USER = wifi_config.MQTT_USER
MQTT_PASS = wifi_config.MQTT_PASS
CLIENT_ID = STUDENT_ID.encode()
TOPIC = (STUDENT_ID + "/aita/esp32/dht22").encode()

# --- 硬體腳位設定 ---
DHT_PIN = 4
TRIG_PIN = 5
ECHO_PIN = 32
LED_RED_PIN = 23
LED_BLUE_PIN = 21
BUZZER_PIN = 25
INTERVAL = 5

# --- 溫濕度警戒門檻 ---
HUM_HIGH = 70.0
TEMP_HIGH = 30.0
TEMP_LOW = 15.0

HUM_WARN = 68.0
TEMP_WARN_HIGH = 27.0
TEMP_WARN_LOW = 18.0

# --- 初始化硬體 ---
sensor = dht.DHT22(Pin(DHT_PIN))
trig=Pin(TRIG_PIN,Pin.OUT)
echo=Pin(ECHO_PIN,Pin.IN)
trig.value(0)

led_red = Pin(23, Pin.OUT)
led_blue = Pin(21, Pin.OUT)
led_green = Pin(22, Pin.OUT)
buzzer = PWM(Pin(BUZZER_PIN))
buzzer.duty(0)

last_temp = None
last_hum = None


def set_alarm(status):
    if status == "alert":
        led_red.value(1)
        led_blue.value(0)
        led_green.value(0)
        for _ in range(3):
            buzzer.freq(1000)
            buzzer.duty(512)
            time.sleep(0.2)
            buzzer.duty(0)
            time.sleep(0.2)
    elif status == "warning":
        led_red.value(0)
        led_blue.value(1)
        led_green.value(0)
        buzzer.duty(0)
    elif status == "normal":
        led_red.value(0)
        led_blue.value(0)
        led_green.value(1)
        buzzer.duty(0)
    else:
        led_red.value(0)
        led_blue.value(0)
        buzzer.duty(0)


def read_dht():
    global last_temp, last_hum
    for _ in range(3):
        try:
            sensor.measure()
            last_temp = sensor.temperature()
            last_hum = sensor.humidity()
            break
        except OSError:
            time.sleep_ms(200)
    return last_temp, last_hum


def connect_wifi():
    wlan = network.WLAN(network.STA_IF)
    wlan.active(True)
    if not wlan.isconnected():
        print("連線 WiFi 中...")
        wlan.connect(WIFI_SSID, WIFI_PASS)
        while not wlan.isconnected():
            time.sleep(0.5)
    print("WiFi 已連線:", wlan.ifconfig())


def connect_mqtt():
    client = MQTTClient(
        CLIENT_ID,
        MQTT_BROKER,
        port=MQTT_PORT,
        user=MQTT_USER,
        password=MQTT_PASS,
        keepalive=60,
    )
    client.connect()
    print("MQTT 已連線:", MQTT_BROKER)
    return client


def main():
    connect_wifi()
    client = connect_mqtt()

    try:
        while True:
            start = time.ticks_ms()

            temp, hum = read_dht()

            if temp is not None and hum is not None:
                # 判斷三段警示狀態
                if (hum > HUM_HIGH) or (temp > TEMP_HIGH) or (temp < TEMP_LOW):
                    status = "alert"
                elif (hum >= HUM_WARN) or (temp > TEMP_WARN_HIGH) or (temp < TEMP_WARN_LOW):
                    status = "warning"
                else:
                    status = "normal"

                set_alarm(status)

                data = {
                    "sid": STUDENT_ID,
                    "temp": temp,
                    "hum": hum,
                    "status": status,
                }
                msg = json.dumps(data)
                try:
                    client.publish(TOPIC, msg)
                    print("送出:", msg)
                except OSError:
                    print("MQTT 斷線，重新連線...")
                    try:
                        connect_wifi()
                        client = connect_mqtt()
                        client.publish(TOPIC, msg)
                    except OSError as e:
                        print("重連失敗:", e)
            else:
                print("DHT 尚未讀到資料，這次不送")

            elapsed = time.ticks_diff(time.ticks_ms(), start)
            time.sleep_ms(max(0, INTERVAL * 1000 - elapsed))
    finally:
        set_alarm("normal")
        print("程式結束，已安全關閉燈號與蜂鳴器")


if __name__ == "__main__":
    main()

