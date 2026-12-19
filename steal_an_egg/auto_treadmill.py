"""
Treadmill AFK helper - Steal an Egg (Roblox), Windows only.

Each cycle (timed from when the cycle starts):
  10:00  -> gimmick: jump, then hold 'a' to step back onto the treadmill
  20:30  -> return: walk from your spawn back to the treadmill
            (the game's own 20-minute timer sends you back to spawn)
  then the cycle starts over.

If the 20:30 return is OFF, the gimmick just repeats every 10:00.
If the 10:00 gimmick is OFF, the return still happens every 20:30.

Set SPAWN below (1-7) to match where you spawn.

Install:  pip install pydirectinput pynput
Controls:
  F6 = start / pause (timer restarts from 0)
  F7 = turn the 10:00 gimmick on / off
  F9 = turn the 20:30 return on / off
  F8 = quit
"""

import ctypes
import threading
import time

import pydirectinput
from pynput import keyboard

# ================= Settings =================
SPAWN = 4                    # your spawn position, 1-7

GIMMICK_AT = 10       # seconds into each cycle: jump + 'a'
RETURN_AT = 30     # seconds into each cycle: walk back to treadmill

GIMMICK_ON = False            # starting state (F7 flips it while running)
RETURN_ON = True             # starting state (F9 flips it while running)

SPACE_HOLD_TIME = 0.1
GAP_AFTER_JUMP = 0.05
A_HOLD_TIME = 0.5            # gimmick: how long 'a' is held after the jump

# Camera turning = hold right-click and drag the mouse sideways.
# How many pixels make a 90 degree turn depends on your Roblox camera
# sensitivity, so test and adjust this number.
CAMERA_PIXELS_PER_90 = 800

MOUSE_NUDGE = True           # 1px wiggle + left click before each action
WINDOW_TITLE = "Roblox"      # Roblox window title must contain this

# Walk from each spawn to the treadmill, done in order. Step types:
#   ("w", 1.0)         -> hold a key for N seconds (w / a / s / d / space)
#   ("camera", 90)     -> turn camera N degrees (positive = right, negative = left)
RETURN_PATHS = {
    1: None,  # TODO
    2: None,  # TODO
    3: None,  # TODO
    4: [("w", 0.8), ("d", 0.4), ("camera", 90)],
    5: None,  # TODO
    6: None,  # TODO
    7: None,  # TODO
}
# ============================================

pydirectinput.PAUSE = 0.0
user32 = ctypes.windll.user32

running = threading.Event()
stop_all = threading.Event()
gimmick_on = GIMMICK_ON
return_on = RETURN_ON
USED_KEYS = {"space", "a", "w", "s", "d"}


def stamp():
    return time.strftime("[%H:%M:%S]")


def onoff(flag):
    return "ON" if flag else "OFF"


def roblox_in_front() -> bool:
    hwnd = user32.GetForegroundWindow()
    length = user32.GetWindowTextLengthW(hwnd)
    buf = ctypes.create_unicode_buffer(length + 1)
    user32.GetWindowTextW(hwnd, buf, length + 1)
    return WINDOW_TITLE.lower() in buf.value.lower()


def release_all():
    for k in USED_KEYS:
        pydirectinput.keyUp(k)
    pydirectinput.mouseUp(button="right")


def hold(key, seconds):
    try:
        pydirectinput.keyDown(key)
        time.sleep(seconds)
    finally:
        pydirectinput.keyUp(key)


def turn_camera(degrees):
    """Hold right-click and drag sideways in small steps."""
    total = round(CAMERA_PIXELS_PER_90 * degrees / 90)
    step = 10 if total > 0 else -10
    moved = 0
    try:
        pydirectinput.mouseDown(button="right")
        time.sleep(0.05)
        while abs(moved) < abs(total):
            dx = step if abs(total - moved) >= abs(step) else total - moved
            pydirectinput.moveRel(dx, 0, relative=True)
            moved += dx
            time.sleep(0.005)
        time.sleep(0.05)
    finally:
        pydirectinput.mouseUp(button="right")


def mouse_nudge():
    # 1px there and back: no camera turn unless right-click is held or Shift Lock is on
    pydirectinput.moveRel(1, 0, relative=True)
    time.sleep(0.05)
    pydirectinput.moveRel(-1, 0, relative=True)
    time.sleep(0.05)
    pydirectinput.click()
    time.sleep(0.1)


def run_action(name, steps_fn):
    if not roblox_in_front():
        print(stamp(), f"Roblox not in front - skipped {name}.")
        return
    print(stamp(), name)
    try:
        if MOUSE_NUDGE:
            mouse_nudge()
        steps_fn()
    finally:
        release_all()


def gimmick():
    hold("space", SPACE_HOLD_TIME)
    time.sleep(GAP_AFTER_JUMP)
    hold("a", A_HOLD_TIME)


def return_to_treadmill():
    for kind, value in RETURN_PATHS[SPAWN]:
        if kind == "camera":
            turn_camera(value)
        else:
            hold(kind, value)
        time.sleep(0.05)


def key_loop():
    while not stop_all.is_set():
        if not running.is_set():
            time.sleep(0.05)
            continue

        cycle_start = time.monotonic()
        gimmick_done = False
        print(stamp(), f"Cycle started. 10:00 gimmick {onoff(gimmick_on)}, "
                       f"20:30 return {onoff(return_on)}")

        while running.is_set() and not stop_all.is_set():
            elapsed = time.monotonic() - cycle_start

            if return_on:
                if gimmick_on and not gimmick_done and elapsed >= GIMMICK_AT:
                    run_action("Gimmick: jump -> 'a'", gimmick)
                    gimmick_done = True
                if elapsed >= RETURN_AT:
                    run_action(f"Return to treadmill from spawn {SPAWN}",
                               return_to_treadmill)
                    break  # start next cycle
            else:
                # No return: gimmick just repeats every GIMMICK_AT
                if elapsed >= GIMMICK_AT:
                    if gimmick_on:
                        run_action("Gimmick: jump -> 'a'", gimmick)
                    break

            time.sleep(0.1)


def on_press(key):
    global gimmick_on, return_on
    if key == keyboard.Key.f6:
        if running.is_set():
            running.clear()
            release_all()
            print("[PAUSED]  F6 to resume (timer restarts from 0)")
        else:
            running.set()
            print("[RUNNING] F6 = pause, F7/F9 = toggle timers, F8 = quit")
    elif key == keyboard.Key.f7:
        gimmick_on = not gimmick_on
        print(stamp(), f"10:00 gimmick {onoff(gimmick_on)}")
    elif key == keyboard.Key.f9:
        return_on = not return_on
        print(stamp(), f"20:30 return {onoff(return_on)}")
    elif key == keyboard.Key.f8:
        running.clear()
        stop_all.set()
        return False


def main():
    if RETURN_PATHS.get(SPAWN) is None:
        raise SystemExit(f"No return path set for spawn {SPAWN}. Fill it in RETURN_PATHS.")
    if not GIMMICK_AT < RETURN_AT:
        raise SystemExit("GIMMICK_AT must be smaller than RETURN_AT.")

    print(f"Treadmill AFK helper - spawn {SPAWN}")
    print(f"  10:00 gimmick {onoff(gimmick_on)} | 20:30 return {onoff(return_on)}")
    print("  F6 = start / pause   F7 = gimmick on/off   F9 = return on/off   F8 = quit")
    print("Stand on the treadmill, click into Roblox, then press F6.\n")

    worker = threading.Thread(target=key_loop, daemon=True)
    worker.start()
    try:
        with keyboard.Listener(on_press=on_press) as listener:
            listener.join()
    finally:
        stop_all.set()
        worker.join(timeout=2)
        release_all()
        print("Stopped.")


if __name__ == "__main__":
    main()