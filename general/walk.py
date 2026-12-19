"""
Auto-walk + auto-click.

Hotkeys:
  F8   start / stop walking (holds W, alternates A / D) + left-click spam
  F10  quit the script

Setup:   pip install pynput
Run:     python auto_walk.py
"""

import random
import threading
import time

from pynput import keyboard, mouse

# ---- Settings ----
STRAFE_TIME = 0.5      # seconds each of A / D is held
STRAFE_JITTER = 0.0    # e.g. 0.03 for +/- 30 ms of randomness
CLICK_INTERVAL = 0.1   # seconds between left clicks
CLICK_JITTER = 0.0     # e.g. 0.02 for +/- 20 ms of randomness

TOGGLE_KEY = keyboard.Key.f8
QUIT_KEY = keyboard.Key.f10
# ------------------

kb = keyboard.Controller()
ms = mouse.Controller()

walking = threading.Event()
clicking = threading.Event()
quitting = threading.Event()


def release_walk_keys():
    for k in ("w", "a", "d"):
        kb.release(k)


def walk_loop():
    while not quitting.is_set():
        if not walking.wait(timeout=0.1):
            continue
        kb.press("w")
        side = "a"
        while walking.is_set() and not quitting.is_set():
            kb.press(side)
            hold = STRAFE_TIME + random.uniform(-STRAFE_JITTER, STRAFE_JITTER)
            end = time.time() + max(0.01, hold)
            # sleep in small steps so stopping is instant
            while time.time() < end and walking.is_set() and not quitting.is_set():
                time.sleep(0.01)
            kb.release(side)
            side = "d" if side == "a" else "a"
        release_walk_keys()


def click_loop():
    while not quitting.is_set():
        if not clicking.wait(timeout=0.1):
            continue
        ms.click(mouse.Button.left)
        delay = CLICK_INTERVAL + random.uniform(-CLICK_JITTER, CLICK_JITTER)
        time.sleep(max(0.01, delay))



def on_press(key):
    if key == TOGGLE_KEY:
        if walking.is_set():
            walking.clear()
            clicking.clear()
            print("Walking + clicking: OFF")
        else:
            walking.set()
            clicking.set()
            print("Walking + clicking: ON")
    elif key == QUIT_KEY:
        quitting.set()
        return False  # stops the listener


def main():
    print("F8 = walk + click on/off | F10 = quit")

    threads = [
        threading.Thread(target=walk_loop, daemon=True),
        threading.Thread(target=click_loop, daemon=True),
    ]
    for t in threads:
        t.start()

    try:
        with keyboard.Listener(on_press=on_press) as listener:
            listener.join()
    except KeyboardInterrupt:
        quitting.set()
    finally:
        walking.clear()
        clicking.clear()
        quitting.set()
        for t in threads:
            t.join(timeout=1)
        release_walk_keys()
        print("Quit, all keys released.")


if __name__ == "__main__":
    main()