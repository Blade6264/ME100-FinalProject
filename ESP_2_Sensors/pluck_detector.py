import machine
import time

ADC_PIN = 36
ADC_VREF = 3.3
ADC_RESOLUTION = 4095

RISE_THRESH_V = 0.045
RETURN_THRESH_V = 0.06
SETTLE_MS = 100

MAX_RING_TIME_MS = 400

BASELINE_ALPHA = 0.005     
MIN_REFRACT_MS = 100       
PLUCK_MAX = 3.0            

class PluckDetector:
    IDLE = 0
    ACTIVE = 1
    REARM = 2
    
    def __init__(self, adc_pin=ADC_PIN):
        self.adc = machine.ADC(machine.Pin(adc_pin))
        self.adc.atten(machine.ADC.ATTN_11DB)
        self._warmup()
        
        self.state = self.IDLE
        self.last_hit_ms = -10000
        self.settle_start_ms = None
        self.rearm_min_v = None
        self.rearm_start_ms = 0
        
        self.baseline = 0.0
        self.last_hit_voltage = 0.0
        self.hits_detected = 0
    
    def _warmup(self, samples=50, delay_ms=2):
        total = 0.0
        for _ in range(samples):
            total += self._read_voltage()
            time.sleep_ms(delay_ms)
        self.baseline = total / samples
        print("PluckDetector: baseline = {:.3f} V".format(self.baseline))
    
    def _read_voltage(self):
        raw = self.adc.read()
        return (raw / ADC_RESOLUTION) * ADC_VREF
    
    def poll(self):
        v = self._read_voltage()
        now = time.ticks_ms()
        delta = v - self.baseline
        
        if self.state == self.IDLE:
            self.baseline = (1.0 - BASELINE_ALPHA) * self.baseline + BASELINE_ALPHA * v
            
            if delta > RISE_THRESH_V and v < PLUCK_MAX:
                if time.ticks_diff(now, self.last_hit_ms) >= MIN_REFRACT_MS:
                    self.state = self.ACTIVE
                    self.last_hit_ms = now
                    self.last_hit_voltage = v
                    self.hits_detected += 1
                    return {"time_ms": now, "voltage": v, "retrigger": False}
        
        elif self.state == self.ACTIVE:
            if time.ticks_diff(now, self.last_hit_ms) >= MIN_REFRACT_MS:
                self.state = self.REARM
                self.settle_start_ms = None
                self.rearm_min_v = v
                self.rearm_start_ms = now
        
        elif self.state == self.REARM:
            if self.rearm_min_v is None or v < self.rearm_min_v:
                self.rearm_min_v = v
            
            rise_from_min = v - self.rearm_min_v
            
            if rise_from_min > RISE_THRESH_V and v < PLUCK_MAX:
                if time.ticks_diff(now, self.last_hit_ms) >= MIN_REFRACT_MS:
                    self.state = self.ACTIVE
                    self.last_hit_ms = now
                    self.last_hit_voltage = v
                    self.hits_detected += 1
                    return {"time_ms": now, "voltage": v, "retrigger": False}
            
            elif abs(delta) <= RETURN_THRESH_V:
                if self.settle_start_ms is None:
                    self.settle_start_ms = now
                elif time.ticks_diff(now, self.settle_start_ms) >= SETTLE_MS:
                    self.state = self.IDLE
                    self.settle_start_ms = None
            else:
                self.settle_start_ms = None
                
            if time.ticks_diff(now, self.rearm_start_ms) > MAX_RING_TIME_MS:
                self.state = self.IDLE
                self.settle_start_ms = None
        
        return None