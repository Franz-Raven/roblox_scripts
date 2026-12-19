import threading
import time
from pynput.keyboard import Controller, Listener, Key

GIMMICK_INTERVAL = 600  # 10 minutes in seconds
SPACE_HOLD_TIME = 0.1
A_HOLD_TIME = 0.5

running = False
keyboard_controller = Controller()
current_keys = set()
combo_pressed = False

def key_loop():
    while True:
        if running:
            # Wait 10 minutes (checked in 0.1s chunks so Shift + Space stops it immediately)
            sleep_remaining = GIMMICK_INTERVAL
            while sleep_remaining > 0 and running:
                step = min(0.1, sleep_remaining)
                time.sleep(step)
                sleep_remaining -= step

            if not running:
                continue

            print("⚡ Triggering: Space -> 'a' (1s)")
            # Tap Space (Jump)
            keyboard_controller.press(Key.space)
            time.sleep(SPACE_HOLD_TIME)
            keyboard_controller.release(Key.space)

            time.sleep(0.05)

            # Hold 'a' for 1 second
            keyboard_controller.press('a')
            time.sleep(A_HOLD_TIME)
            keyboard_controller.release('a')
        else:
            time.sleep(0.01)

def toggle_running():
    global running
    running = not running
    if running:
        print("▶ Auto-presser: RUNNING (Press Shift + Space to stop)")
    else:
        print("⏸ Auto-presser: STOPPED (Press Shift + Space to start)")

def on_press(key):
    global combo_pressed
    current_keys.add(key)

    shift_pressed = any(k in current_keys for k in (Key.shift, Key.shift_l, Key.shift_r))
    space_pressed = Key.space in current_keys

    if shift_pressed and space_pressed:
        if not combo_pressed:
            toggle_running()
            combo_pressed = True

def on_release(key):
    global combo_pressed
    if key in current_keys:
        current_keys.remove(key)

    shift_pressed = any(k in current_keys for k in (Key.shift, Key.shift_l, Key.shift_r))
    space_pressed = Key.space in current_keys

    if not (shift_pressed and space_pressed):
        combo_pressed = False

if __name__ == "__main__":
    print("Auto-presser initialized.")
    print("Toggle: [Shift] + [Space]")

    click_thread = threading.Thread(target=key_loop, daemon=True)
    click_thread.start()

    with Listener(on_press=on_press, on_release=on_release) as listener:
        listener.join()