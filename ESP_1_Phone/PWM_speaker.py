# pwm_speaker.py

from machine import Pin, PWM
import time

class Speaker:
    def __init__(self, pin=25, duty=650):
        self.pwm = PWM(Pin(pin))
        self.default_duty = duty
        self.pwm.duty(0)

    def play_tone(self, freq, duration_ms, duty=None):
        if duty is None:
            duty = self.default_duty
        self.pwm.freq(freq)
        self.pwm.duty(duty)
        time.sleep_ms(duration_ms)
        self.pwm.duty(0)

    def play_melody(self, melody, duty=None, gap_ms=40):
        for freq, dur in melody:
            self.play_tone(freq, dur, duty)
            time.sleep_ms(gap_ms)

    def play_insult(self):
        melody = [
            (900, 120),
            (720, 100),
            (1020, 110),
            (630, 140),
            (980, 90),
            (540, 200),
        ]
        self.play_melody(melody, duty=self.default_duty, gap_ms=40)

    def play_success(self):
        melody = [(523, 150), (659, 150), (784, 180), (1046, 260)]
        self.play_melody(melody, duty=self.default_duty, gap_ms=60)

    def stop(self):
        self.pwm.duty(0)
