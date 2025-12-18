# audio.py

from machine import Pin, I2S
from time import ticks_ms
from array import array
from math import log
from ulab import numpy as np
import gc
import settings
from pluck_detector import PluckDetector

FS = 16000
FRAME_SAMPLES = 1024
CHUNK_SAMPLES = 256
CHUNK_BYTES = CHUNK_SAMPLES * 4
FRAME_BYTES = FRAME_SAMPLES * 4
CHUNKS_PER_FRAME = FRAME_SAMPLES // CHUNK_SAMPLES

SKIP_CHUNKS = 1      
CONF_MIN = 0.75    
ENERGY_MIN = 500000  
NOTE_NAMES = ['C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B']

STATE_IDLE = 0
STATE_WAITING = 1
STATE_CAPTURING = 2
STATE_PROCESSING = 3

class AudioListener:
    def __init__(self):
        self.i2s = I2S(0, sck=Pin(settings.PIN_I2S_SCK), ws=Pin(settings.PIN_I2S_WS), sd=Pin(settings.PIN_I2S_SD),
                       mode=I2S.RX, bits=32, format=I2S.MONO, rate=FS, ibuf=5000)
        
        self.chunk_buf = bytearray(CHUNK_BYTES)
        self.full_frame_buffer = bytearray(FRAME_BYTES)
        self._gc_ctr = 0
        self.detector = PluckDetector(adc_pin=settings.PIN_PIEZO)

        self.state = STATE_IDLE
        self.chunks_collected = 0
        self.hit_timestamp = 0

    def get_samples_from_buffer(self, byte_data):
        samples_int = array('i', byte_data)
        samples = np.array(samples_int, dtype=np.float)
        samples /= 256.0
        return samples

    def freq_to_note(self, f):
        if f is None or f <= 0: return "Unknown"
        semitones = 12 * log(f / 440.0, 2)
        n = int(round(semitones))
        note = NOTE_NAMES[(n + 69) % 12]
        octave = (n + 69) // 12 - 1
        return f"{note}{octave}"

    def yin_pitch(self, samples):
        samples = samples[::2]
        fs_eff = FS / 2 
        F_MIN, F_MAX = 70, 1000
        tau_min = int(fs_eff // F_MAX)
        tau_max = int(fs_eff // F_MIN)
        
        samples = samples - np.mean(samples)
        if np.sum(samples * samples) < ENERGY_MIN: return None, 0.0
        
        max_tau_idx = tau_max + 2
        yin_buffer = np.zeros(max_tau_idx)
        
        for tau in range(1, max_tau_idx):
            if tau >= len(samples): break
            diff = samples[:-tau] - samples[tau:]
            yin_buffer[tau] = np.sum(diff * diff)
        
        running_sum = 0.0
        yin_buffer[0] = 1.0
        for tau in range(1, max_tau_idx):
            running_sum += yin_buffer[tau]
            if running_sum == 0: yin_buffer[tau] = 1.0
            else: yin_buffer[tau] *= tau / running_sum
        
        tau_est = -1
        best_dip = 1.0
        for tau in range(tau_min, tau_max):
            if yin_buffer[tau] < 0.2:
                if (tau + 1 < max_tau_idx) and (yin_buffer[tau + 1] >= yin_buffer[tau]):
                    if yin_buffer[tau] < 0.1: 
                        tau_est = tau
                        break
                    elif tau_est == -1 or yin_buffer[tau] < best_dip:
                        tau_est = tau
                        best_dip = yin_buffer[tau]
        
        if tau_est == -1: return None, 0.0
        if 0 < tau_est < max_tau_idx - 1:
            s0 = yin_buffer[tau_est - 1]
            s1 = yin_buffer[tau_est]
            s2 = yin_buffer[tau_est + 1]
            denom = (2 * s1 - s2 - s0)
            if denom != 0: tau_est += (s2 - s0) / (2 * denom)
            
        return fs_eff / tau_est, (1.0 - yin_buffer[int(tau_est)])

    def tick(self):
        self.i2s.readinto(self.chunk_buf)
        self._gc_ctr = (self._gc_ctr + 1) % 20
        if self._gc_ctr == 0 and self.state == STATE_IDLE:
            gc.collect()
            
        pluck = self.detector.poll()
        
        if self.state == STATE_IDLE:
            if pluck and not pluck.get("retrigger"):
                self.hit_timestamp = pluck["time_ms"]
                self.state = STATE_WAITING
                self.chunks_collected = 0
        
        elif self.state == STATE_WAITING:
            self.chunks_collected += 1
            if self.chunks_collected >= SKIP_CHUNKS:
                self.state = STATE_CAPTURING
                self.chunks_collected = 0
        
        elif self.state == STATE_CAPTURING:
            offset = self.chunks_collected * CHUNK_BYTES
            self.full_frame_buffer[offset : offset + CHUNK_BYTES] = self.chunk_buf
            self.chunks_collected += 1
            if self.chunks_collected >= CHUNKS_PER_FRAME:
                self.state = STATE_PROCESSING
        
        elif self.state == STATE_PROCESSING:
            current_frame = self.get_samples_from_buffer(self.full_frame_buffer)

            f, c = self.yin_pitch(current_frame)

            if (not f) or (c < CONF_MIN):
                f2, c2 = self.yin_pitch(current_frame[256:768])
                if f2 and c2 > c:
                    f, c = f2, c2

            played_note = "Unknown"
            if f and c >= CONF_MIN:
                note_str = self.freq_to_note(f)
                if note_str:
                    played_note = note_str

            self.state = STATE_IDLE

            return {
                'time': self.hit_timestamp,
                'note': played_note,
                'freq': f if f else 0,
                'conf': c
            }
