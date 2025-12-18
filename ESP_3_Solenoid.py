import network
import espnow
import json
from machine import Pin
from time import sleep, ticks_ms, ticks_diff

SOLENOID_PIN = 26
FIRE_TIME_S = 1.0
COOLDOWN_MS = 800

solenoid = Pin(SOLENOID_PIN, Pin.OUT)
solenoid.value(0)


def fire_solenoid():
    solenoid.value(1)
    sleep(FIRE_TIME_S)
    solenoid.value(0)


sta = network.WLAN(network.STA_IF)
sta.active(True)
sta.disconnect()
sta.config(channel=1)

e = espnow.ESPNow()
e.active(True)
print("ESP-NOW receiver ready")

last_fire = 0

while True:
    host, msg = e.irecv(1000)
    if not msg:
        continue
    try:
        data = json.loads(msg.decode("utf-8"))
    except Exception as err:
        print("Bad packet:", msg, err)
        continue

    print("Received:", data)

    now = ticks_ms()
    if ticks_diff(now, last_fire) < COOLDOWN_MS:
        continue

    if data.get("cmd") == "spray":
        print("spraying")
        fire_solenoid()
        last_fire = ticks_ms()