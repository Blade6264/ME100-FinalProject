# main.py - ESP2 Record Node

import time
from comms import Comms
from audio import AudioListener
from songs import SONGS

WINDOW_MAX = 400
WINDOW_IGNORE = 600

comms = Comms()
audio = AudioListener()

current_mode = "IDLE"
current_song = None

game_active = False
game_start_time = 0
note_index = 0
total_score = 0
max_possible_score = 0

tuning_target_freq = 0.0

last_hit_time = -1

def run_tuner_logic(result):
    global tuning_target_freq
    if tuning_target_freq <= 0:
        return
    if not result or result['freq'] <= 0:
        return
    current_freq = result['freq']
    diff = current_freq - tuning_target_freq
    
    comms.send_feedback("tune_feed", diff=diff, note=result['note'], freq=current_freq)
    print(f"Tuner: Want {tuning_target_freq:.1f}, Got {current_freq:.1f} (Diff {diff:.1f})")

practice_cooldown_until = 0
practice_waiting_to_send = False

def run_practice_logic(result):
    global note_index, practice_cooldown_until, practice_waiting_to_send

    if not current_song:
        return
    notes = current_song["notes"]

    if practice_waiting_to_send:
        if time.ticks_ms() > practice_cooldown_until:
            practice_waiting_to_send = False
            if note_index >= len(notes):
                comms.send_feedback("prac_step", note="DONE", status="Finished")
            else:
                comms.send_feedback("prac_step", note=notes[note_index], status="Waiting")
        return

    if note_index >= len(notes):
        return

    target_note = notes[note_index]
    if not result:
        return

    played_note = result["note"]

    if played_note == target_note:
        comms.send_feedback("prac_step", note=target_note, status="Great!")
        note_index += 1

        practice_cooldown_until = time.ticks_ms() + 1000
        practice_waiting_to_send = True
    else:
        comms.send_feedback("prac_step", note=target_note, status="Try again")

def run_showtime_logic(audio_result):
    global game_active, game_start_time, note_index, total_score, max_possible_score, current_mode, last_hit_time
    
    if not current_song:
        return
    notes = current_song["notes"]

    if note_index >= len(notes):
        pct = int((total_score / max_possible_score) * 100) if max_possible_score > 0 else 0
        print(f"GAME OVER: {pct}%")
        comms.send_feedback("result", score=pct, total=total_score)

        if pct < 70:
            comms.send_punish()

        current_mode = "IDLE"
        return

    ms_per_beat = 60000 // current_song["bpm"]

    if audio_result:
        hit_time = audio_result.get("pluck_time", audio_result.get("time", time.ticks_ms()))
        if time.ticks_diff(hit_time, last_hit_time) < 30:
            return
        last_hit_time = hit_time
        played_note = audio_result["note"]

        if not game_active:
            expected0 = notes[0]
            if played_note == expected0:
                print(f"SHOWTIME START! First Note: {played_note}")
                game_active = True
                game_start_time = hit_time
                total_score += 100
                max_possible_score += 100
                note_index = 1
            return

        expected = notes[note_index]

        if expected == "REST":
            return

        target_time = game_start_time + note_index * ms_per_beat
        diff_ms = hit_time - target_time
        abs_diff = abs(diff_ms)

        if abs_diff > WINDOW_IGNORE:
            return
        if abs_diff > WINDOW_MAX:
            return
        if played_note == "Unknown":
            total_score += 50
            max_possible_score += 100
        else:
            timing_score = 0 if abs_diff > WINDOW_MAX else int(100 * (1 - (abs_diff / WINDOW_MAX)))
            pitch_score = 100 if played_note == expected else 0
            final_score = (timing_score + pitch_score) // 2

            print(f"Hit: {played_note} (Want {expected}) | Diff: {int(diff_ms)}ms | Score: {final_score}")

            total_score += final_score
            max_possible_score += 100

            if played_note == expected:
                game_start_time += int(diff_ms * 0.5)

        note_index += 1
        return

    if not game_active:
        return

    now = time.ticks_ms()
    expected = notes[note_index]
    target_time = game_start_time + note_index * ms_per_beat

    if expected == "REST":
        if now > target_time + ms_per_beat:
            print("REST Complete")
            note_index += 1
        return

    if now > target_time + WINDOW_MAX:
        print(f"MISS (Timeout) | Expected: {expected}")
        max_possible_score += 100
        note_index += 1

print("ESP2 Record Ready")

while True:
    msg_key, data = comms.read_json()
    
    if msg_key:
        mode = data.get('mode') if msg_key == 'cmd' else msg_key
        
        print(f"Received Command: {mode}")
        
        if mode == "stop":
            current_mode = "IDLE"
            tuning_target_freq = 0.0

        elif mode == "tune":
            current_mode = "tune"
            tuning_target_freq = data.get('target_freq', 0.0)
            print(f"Tuning Target Set: {tuning_target_freq}")

        elif mode == "practice":
            current_mode = "practice"
            sid = data.get('song_id', 0)
            current_song = next((s for s in SONGS if s["id"] == sid), SONGS[0])
            note_index = 0            
            practice_cooldown_until = 0
            practice_waiting_to_send = False
            comms.send_feedback("prac_step", note=current_song['notes'][0], status="Ready")
        elif mode == "showtime":
            current_mode = "showtime"
            sid = data.get('song_id', 0)
            current_song = next((s for s in SONGS if s["id"] == sid), SONGS[0])
            note_index = 0
            game_active = False
            game_start_time = 0
            last_hit_time = -1
            total_score = 0
            max_possible_score = 0

    result = audio.tick()
    
    if current_mode == "tune":
        run_tuner_logic(result)
    elif current_mode == "practice":
        run_practice_logic(result)
    elif current_mode == "showtime":
        run_showtime_logic(result)