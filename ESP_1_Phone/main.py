# main.py for ESP1_phone (UI Hub)

import time
from machine import Pin, I2C, PWM
import network
import espnow
import ujson
import ssd1306
from songs import SONGS
import comms

MAC_RECORD = b'\x14\x2B\x2F\xAF\x81\x88' 

PIN_KEYPAD_ROWS = [13, 12, 27, 33]
PIN_KEYPAD_COLS = [26, 25, 4, 5]
PIN_SPEAKER     = 14
PIN_OLED_SCL    = 20
PIN_OLED_SDA    = 22
OLED_WIDTH = 128
OLED_HEIGHT = 32
OLED_ADDRESS = 0x3D
esp3_connect = comms.Comms()
TUNING_TARGETS = {
    '1': {'name': 'e (High)', 'freq': 329.63},
    '2': {'name': 'B',        'freq': 246.94},
    '3': {'name': 'G',        'freq': 196.00},
    '4': {'name': 'D',        'freq': 146.83},
    '5': {'name': 'A',        'freq': 110.00},
    '6': {'name': 'E (Low)',  'freq': 82.41},
}

KEYMAP = [
    ['1','2','3','A'],
    ['4','5','6','B'],
    ['7','8','9','C'],
    ['*','0','#','D']
]

class MatrixKeypad:
    def __init__(self, row_pins, col_pins, keymap):
        self.rows = [Pin(r, Pin.OUT) for r in row_pins]
        self.cols = [Pin(c, Pin.IN, Pin.PULL_UP) for c in col_pins]
        self.keymap = keymap
        self._last_state = False
        self._last_key = None
        for r in self.rows: r.value(1)

    def scan_raw(self):
        for r_idx, row in enumerate(self.rows):
            for rr in self.rows: rr.value(1)
            row.value(0)
            for c_idx, col in enumerate(self.cols):
                if col.value() == 0:
                    row.value(1)
                    return self.keymap[r_idx][c_idx]
            row.value(1)
        return None

    def get_key(self):
        key = self.scan_raw()
        if key is not None and not self._last_state:
            self._last_state = True
            self._last_key = key
            return key
        elif key is None and self._last_state:
            self._last_state = False
            self._last_key = None
        return None

keypad = MatrixKeypad(PIN_KEYPAD_ROWS, PIN_KEYPAD_COLS, KEYMAP)

speaker_pwm = PWM(Pin(PIN_SPEAKER), freq=2000, duty=0)
last_beep_ms = 0

def beep():
    global last_beep_ms
    now = time.ticks_ms()
    if time.ticks_diff(now, last_beep_ms) < 150: return
    last_beep_ms = now
    speaker_pwm.freq(2000)
    speaker_pwm.duty(200)
    time.sleep_ms(60)
    speaker_pwm.duty(0)

def read_key():
    k = keypad.get_key()
    if k: beep()
    return k

i2c = I2C(0, scl=Pin(PIN_OLED_SCL), sda=Pin(PIN_OLED_SDA), freq=400000)
oled = ssd1306.SSD1306_I2C(OLED_WIDTH, OLED_HEIGHT, i2c, OLED_ADDRESS)

def oled_show_lines(lines):
    oled.fill(0)
    for i, line in enumerate(lines):
        if i >= 4: break
        oled.text(str(line), 0, i * 8)
    oled.show()

def oled_clear():
    oled.fill(0)
    oled.show()

sta = network.WLAN(network.STA_IF)
sta.active(True)
sta.disconnect()
sta.config(channel=1)
e = espnow.ESPNow()
e.active(True)

try:
    e.add_peer(MAC_RECORD)
except OSError:
    pass

def send_cmd(mode, **kwargs):
    msg = {"type": "cmd", "mode": mode}
    msg.update(kwargs)
    try:
        payload = ujson.dumps(msg).encode()
        e.send(MAC_RECORD, payload)
        print("Sent CMD:", msg)
    except OSError as err:
        print("ESP-NOW send error:", err)

def check_msg():
    try:
        host, msg = e.recv(0) # 0 = Non-blocking
        if msg:
            obj = ujson.loads(msg.decode())
            return obj
    except:
        pass
    return None

MODES = [("tune", "Tune"), ("practice", "Practice"), ("showtime", "Showtime")]
CURRENT_MODE_INDEX = 0
CURRENT_SONG_INDEX = 0

STATE_MAIN = 0
STATE_SONG_SELECT = 1
STATE_COUNTDOWN = 2
STATE_WAITRESULT = 3
STATE_SHOWSCORE = 4
STATE_TUNE = 5
STATE_PRACTICE = 6

state = STATE_MAIN
last_state_change = time.ticks_ms()
last_countdown_step = None
last_result = None

tune_string_selected = None
tune_last_feedback = ""

def set_state(new_state):
    global state, last_state_change, last_countdown_step
    state = new_state
    last_state_change = time.ticks_ms()
    last_countdown_step = None
    print("STATE ->", new_state)

def get_current_song():
    if CURRENT_SONG_INDEX < 0 or CURRENT_SONG_INDEX >= len(SONGS):
        return SONGS[0]
    return SONGS[CURRENT_SONG_INDEX]

def update_main():
    global CURRENT_MODE_INDEX
    
    oled_show_lines([
        "Guitar Trainer",
        "",
        f"Mode: {MODES[CURRENT_MODE_INDEX][1]}",
        "A/B/C to change",
    ])

    key = read_key()
    if key == 'A': CURRENT_MODE_INDEX = 0
    elif key == 'B': CURRENT_MODE_INDEX = 1
    elif key == 'C': CURRENT_MODE_INDEX = 2
    elif key == 'D': esp3_connect.send_punish()
    elif key == '#':
        mode_val = MODES[CURRENT_MODE_INDEX][0]
        if mode_val == "tune":
            set_state(STATE_TUNE)
        else:
            set_state(STATE_SONG_SELECT)

def update_song_select():
    global CURRENT_SONG_INDEX, current_note, current_status
    song = get_current_song()
    
    oled_show_lines([
        f"{MODES[CURRENT_MODE_INDEX][1]} Mode",
        f"Song {CURRENT_SONG_INDEX+1}:",
        song["name"][:16],
        "*Back #Start"
    ])

    key = read_key()
    if key == '*': 
        set_state(STATE_MAIN)
    elif key in ['1','2','3','4','5']:
        idx = int(key) - 1
        if 0 <= idx < len(SONGS): CURRENT_SONG_INDEX = idx
    elif key == '#':
        mode_val = MODES[CURRENT_MODE_INDEX][0]        
        while check_msg(): 
            pass
        if mode_val == "practice":
            send_cmd("practice", song_id=song["id"])
            current_note = "?"
            current_status = "Waiting"
            set_state(STATE_PRACTICE)
        elif mode_val == "showtime":
            set_state(STATE_COUNTDOWN)

def update_tune():
    global tune_string_selected, tune_last_feedback
    
    msg = check_msg()
    if msg and msg.get('type') == 'tune_feed':
        diff = msg.get('diff', 0)
        if abs(diff) < 2:
          tune_last_feedback = "PERFECT!"
        elif diff < 0:
          tune_last_feedback = "Too Low"
        else:
          tune_last_feedback = "Too High"

    if tune_string_selected is None:
        oled_show_lines(["Select String:", "1(e) 2(B) 3(G)", "4(D) 5(A) 6(E)", "*: Back"])
    else:
        s_name = TUNING_TARGETS[tune_string_selected]['name']
        oled_show_lines([f"Tuning: {s_name}", tune_last_feedback, "", "*: Change String"])

    key = read_key()
    if key == '*':
        if tune_string_selected is not None:
            tune_string_selected = None
            tune_last_feedback = ""
            send_cmd("stop")
        else:
            set_state(STATE_MAIN)
    elif key in TUNING_TARGETS:
        tune_string_selected = key
        target = TUNING_TARGETS[key]
        tune_last_feedback = "Listening..."
        send_cmd("tune", target_freq=target['freq'])

current_note = "?"
current_status = "Waiting"

def update_practice():
    global current_note, current_status
    msg = check_msg()
    
    if msg and msg.get('type') == 'prac_step':
        current_note = msg.get('note', '?')
        current_status = msg.get('status', 'Waiting')

        if current_note == "DONE":
            oled_show_lines(["Practice Mode", "Song Finished!", "Great Job", ""])
            time.sleep(2)
            set_state(STATE_MAIN)
            send_cmd("stop")
            return

    display_lines = []

    if current_status == "Great!":
        display_lines = [
            "", 
            "    Great!", 
            "", 
            ""
        ]
    else:
        display_lines = [
            "Practice Mode", 
            f"Waiting: {current_note}",
            "", 
            "*: Stop"
        ]
    
    oled_show_lines(display_lines)
    
    if read_key() == '*':
        send_cmd("stop")
        set_state(STATE_MAIN)

def update_countdown():
    now = time.ticks_ms()
    elapsed = time.ticks_diff(now, last_state_change)
    
    step = 3 - int(elapsed / 1000)
    
    if step <= 0:
        song = get_current_song()
        send_cmd("showtime", song_id=song["id"])
        set_state(STATE_WAITRESULT)
    else:
        oled_show_lines(["Get Ready!", "", f"   {step}", ""])

def update_waitresult():
    msg = check_msg()
    if msg and msg.get('type') == 'result':
        global last_result
        last_result = msg
        set_state(STATE_SHOWSCORE)
        return

    oled_show_lines(["Playing...", "Play now!", "", "*: Cancel"])
    if read_key() == '*':
        send_cmd("stop")
        set_state(STATE_MAIN)

def update_showscore():
    score = last_result.get('score', 0) if last_result else 0
    oled_show_lines(["FINISHED!", f"Score: {score}%", "Press *", ""])
    if read_key() == '*':
        set_state(STATE_MAIN)

def main_loop():
    set_state(STATE_MAIN)
    while True:
        if state == STATE_MAIN:
          update_main()
        elif state == STATE_SONG_SELECT:
          update_song_select()
        elif state == STATE_TUNE:
          update_tune()
        elif state == STATE_PRACTICE:
          update_practice()
        elif state == STATE_COUNTDOWN:
          update_countdown()
        elif state == STATE_WAITRESULT:
          update_waitresult()
        elif state == STATE_SHOWSCORE:
          update_showscore()
        
        time.sleep_ms(20)

if __name__ == "__main__":
    try:
        main_loop()
    except KeyboardInterrupt:
        print("Stopped.")
        oled_clear()
        speaker_pwm.duty(0)