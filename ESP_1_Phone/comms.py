# comms.py
import network
import espnow
import ujson
import settings

class Comms:
    def __init__(self):
        self.sta = network.WLAN(network.STA_IF)
        self.sta.active(True)
        self.sta.disconnect()
        self.sta.config(channel=1)
        
        self.enow = espnow.ESPNow()
        self.enow.active(True)
        
        self._add_peer(settings.MAC_PHONE)
        self._add_peer(settings.MAC_RECORD)
        self._add_peer(settings.MAC_PUNISH)

    def _add_peer(self, mac):
        if not mac: return
        try:
            self.enow.add_peer(mac)
        except OSError:
            pass

    def send(self, target_mac, msg_dict):
        try:
            payload = ujson.dumps(msg_dict).encode('utf-8')
            self.enow.send(target_mac, payload)
        except OSError as e:
            print("Send Error:", e)

    def read_json(self):
        try:
            host, msg = self.enow.recv(0)
            if msg:
                obj = ujson.loads(msg.decode('utf-8'))
                key = obj.get('type') or obj.get('mode')
                return key, obj
        except:
            pass
        return None, None
    
    def send_cmd(self, mode, **kwargs):
        msg = {"type": "cmd", "mode": mode}
        msg.update(kwargs)
        self.send(settings.MAC_RECORD, msg)

    def send_feedback(self, type_str, **kwargs):
        msg = {"type": type_str}
        msg.update(kwargs)
        self.send(settings.MAC_PHONE, msg)

    def send_punish(self):
        msg = {"type": "punish", "cmd": "spray"}
        self.send(settings.MAC_PUNISH, msg)