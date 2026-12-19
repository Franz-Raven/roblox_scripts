"""
Roblox Key Rotation Macro  (Windows only, no extra installs needed)
====================================================================
Presses the keys in KEYS one after another, spread evenly across the
cooldown, so every key fires again right as its cooldown ends:

    interval = CYCLE_TIME / len(KEYS)

    KEYS = [1, 3]       -> 0.55 s apart  (each key every 1.1 s)
    KEYS = [1, 3, 4]    -> 0.367 s apart (each key every 1.1 s)

Hotkey:
  Mouse side button = start / stop  (see TOGGLE_BUTTON)
  Close the window or press Ctrl+C in the console to quit.
"""

import ctypes
import time

# ----------------------------------------------------------------- SETTINGS
KEYS       = [1, 3, 4, 5, 6, 7]   # add more numbers here, e.g. [1, 3, 4, 5, 6]
CYCLE_TIME = 1.1         # cooldown + safety margin (actual cooldown is 1.0 s)
KEY_HOLD   = 0.03        # how long each key is held down

# Start/stop button: mouse side buttons
#   0x05 = side button 1 ("Back", usually the one closer to you)
#   0x06 = side button 2 ("Forward", usually the one further forward)
TOGGLE_BUTTON = 0x05
# --------------------------------------------------------------------------

user32 = ctypes.windll.user32
winmm = ctypes.windll.winmm
winmm.timeBeginPeriod(1)            # 1 ms sleep precision instead of ~15 ms

KEYEVENTF_KEYUP    = 0x0002
KEYEVENTF_SCANCODE = 0x0008

# Hardware scan codes for the number row (Roblox reads these, not virtual keys)
SCAN = {1: 0x02, 2: 0x03, 3: 0x04, 4: 0x05, 5: 0x06,
        6: 0x07, 7: 0x08, 8: 0x09, 9: 0x0A, 0: 0x0B}

PUL = ctypes.POINTER(ctypes.c_ulong)


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [("wVk", ctypes.c_ushort), ("wScan", ctypes.c_ushort),
                ("dwFlags", ctypes.c_ulong), ("time", ctypes.c_ulong),
                ("dwExtraInfo", PUL)]


class MOUSEINPUT(ctypes.Structure):   # only here so the union has the right size
    _fields_ = [("dx", ctypes.c_long), ("dy", ctypes.c_long),
                ("mouseData", ctypes.c_ulong), ("dwFlags", ctypes.c_ulong),
                ("time", ctypes.c_ulong), ("dwExtraInfo", PUL)]


class _INPUTUNION(ctypes.Union):
    _fields_ = [("ki", KEYBDINPUT), ("mi", MOUSEINPUT)]


class INPUT(ctypes.Structure):
    _fields_ = [("type", ctypes.c_ulong), ("u", _INPUTUNION)]


def _key(scan, up=False):
    flags = KEYEVENTF_SCANCODE | (KEYEVENTF_KEYUP if up else 0)
    inp = INPUT(type=1, u=_INPUTUNION(ki=KEYBDINPUT(0, scan, flags, 0, None)))
    user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(inp))


def press(num):
    scan = SCAN[num]
    _key(scan)
    time.sleep(KEY_HOLD)
    _key(scan, up=True)


_was_down = False


def toggle_pressed():
    """True once each time the side button goes down (not while held)."""
    global _was_down
    down = bool(user32.GetAsyncKeyState(TOGGLE_BUTTON) & 0x8000)
    fired = down and not _was_down
    _was_down = down
    return fired


def main():
    for k in KEYS:
        if k not in SCAN:
            raise ValueError(f"Key {k} is not a number key 0-9")
    interval = CYCLE_TIME / len(KEYS)
    print(f"Keys {KEYS} | {interval:.3f}s between presses | "
          f"each key every {CYCLE_TIME}s")
    side = "1 (Back)" if TOGGLE_BUTTON == 0x05 else "2 (Forward)"
    print(f"Mouse side button {side} = start / stop | Ctrl+C to quit")

    toggle_pressed()                # read initial state
    running = False
    start = 0.0
    n = 0                           # how many presses since start

    while True:
        if toggle_pressed():
            running = not running
            if running:
                start = time.perf_counter()
                n = 0
                print("RUNNING")
            else:
                print("STOPPED")

        if running:
            due = start + n * interval      # scheduled from start, so no drift
            now = time.perf_counter()
            if now >= due:
                press(KEYS[n % len(KEYS)])
                n += 1
            else:
                time.sleep(min(0.005, due - now))
        else:
            time.sleep(0.02)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("Quit.")
    finally:
        winmm.timeEndPeriod(1)