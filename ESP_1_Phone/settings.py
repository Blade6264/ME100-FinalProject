# settings.py

MAC_PHONE  = b'\xF4\x65\x0B\x31\xBD\xB4'  
MAC_RECORD = b'\x14\x2B\x2F\xAF\x81\x88'
MAC_PUNISH = b'\x14\x2B\x2F\xAF\x3D\x9C' 

TUNING_TARGETS = {
    '1': {'name': 'e (High)', 'freq': 329.63},
    '2': {'name': 'B',        'freq': 246.94},
    '3': {'name': 'G',        'freq': 196.00},
    '4': {'name': 'D',        'freq': 146.83},
    '5': {'name': 'A',        'freq': 110.00},
    '6': {'name': 'E (Low)',  'freq': 82.41},
}

PIN_KEYPAD_ROWS = [13, 12, 27, 33]
PIN_KEYPAD_COLS = [26, 25, 4, 5]
PIN_SPEAKER     = 14
PIN_OLED_SCL    = 20
PIN_OLED_SDA    = 22
OLED_WIDTH = 128
OLED_HEIGHT = 32
OLED_ADDRESS = 0x3D
