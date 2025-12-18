# settings.py
MAC_PHONE  = b'\xF4\x65\x0B\x31\xBD\xB4'  
MAC_RECORD = b'\x14\x2B\x2F\xAF\x81\x88'
MAC_PUNISH = b'\x14\x2B\x2F\xAF\x3D\x9C' 

PIN_I2S_WS  = 15
PIN_I2S_SD  = 32
PIN_I2S_SCK = 14
PIN_PIEZO   = 36

TUNING_TARGETS = {
    '1': {'name': 'e (High)', 'freq': 329.63},
    '2': {'name': 'B',        'freq': 246.94},
    '3': {'name': 'G',        'freq': 196.00},
    '4': {'name': 'D',        'freq': 146.83},
    '5': {'name': 'A',        'freq': 110.00},
    '6': {'name': 'E (Low)',  'freq': 82.41},
}