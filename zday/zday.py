"""
Auto-train + auto-rebirth for the Roblox strength game.

What it does, in a loop:
  1. Left-clicks the center of the screen to train.
  2. Keeps watching the screen for the "REBIRTH!" button that shows up
     under the strength bar once you're MAXED.
  3. When it appears: stops clicking, clicks that button, waits for the
     Rebirth popup, clicks the big "REBIRTH!" confirm button.
  4. Goes back to clicking.

Hotkeys:
  F8   start / pause
  F10  quit

Setup (Windows):
  pip install pynput mss opencv-python numpy

Keep rebirth_button.png and confirm_button.png in the SAME folder as
this script. They were cut from your own 1920x1080 screenshots, so
the game needs to run at that same size (fullscreen or maximized) for
the buttons to be recognized.
"""

import ctypes
import os
import sys
import threading
import time

import cv2
import mss
import numpy as np
from pynput import keyboard, mouse

# ---------------- Settings ----------------
CLICK_INTERVAL = 0.05      # seconds between training clicks (~20/s)
CHECK_INTERVAL = 0.3       # how often to look for the Rebirth button
MATCH_THRESHOLD = 0.80     # 0-1, how closely the button must match
POPUP_TIMEOUT = 5.0        # seconds to wait for the Rebirth popup
AFTER_REBIRTH_WAIT = 2.0   # pause after confirming before clicking again

# Timing fixes for buttons that fade/slide in
STABLE_CHECKS = 3          # button must be seen this many times in a row...
STABLE_GAP = 0.12          # ...this many seconds apart, in the same spot
SETTLE_DELAY = 0.25        # extra wait once it's stable, before clicking
HOVER_TIME = 0.15          # hover on the button before pressing
GLIDE_STEPS = 20           # cursor moves to buttons in this many small steps
GLIDE_TIME = 0.15          # total seconds for that movement
HOLD_TIME = 0.06           # how long the mouse button is held down
MAX_ATTEMPTS = 3           # retries if a click doesn't register

TOGGLE_KEY = keyboard.Key.f8
QUIT_KEY = keyboard.Key.f10
# ------------------------------------------

# Make screen coordinates match real pixels on Windows display scaling
if sys.platform == "win32":
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass

HERE = os.path.dirname(os.path.abspath(__file__))


def load_template(name):
    path = os.path.join(HERE, name)
    img = cv2.imread(path, cv2.IMREAD_GRAYSCALE)
    if img is None:
        sys.exit(f"Missing {name} - put it next to this script.")
    return img


REBIRTH_TPL = load_template("rebirth_button.png")
CONFIRM_TPL = load_template("confirm_button.png")

ms = mouse.Controller()


# ---------- Real mouse input (what Roblox actually listens to) ----------
# pynput/SetCursorPos "teleports" the cursor without generating mouse-move
# events, so Roblox never notices it's hovering a button. SendInput creates
# genuine input events, exactly like a physical mouse.

if sys.platform == "win32":
    from ctypes import wintypes

    MOUSEEVENTF_MOVE = 0x0001
    MOUSEEVENTF_LEFTDOWN = 0x0002
    MOUSEEVENTF_LEFTUP = 0x0004
    MOUSEEVENTF_ABSOLUTE = 0x8000

    class MOUSEINPUT(ctypes.Structure):
        _fields_ = [("dx", wintypes.LONG), ("dy", wintypes.LONG),
                    ("mouseData", wintypes.DWORD), ("dwFlags", wintypes.DWORD),
                    ("time", wintypes.DWORD),
                    ("dwExtraInfo", ctypes.POINTER(wintypes.ULONG))]

    class INPUT(ctypes.Structure):
        class _U(ctypes.Union):
            _fields_ = [("mi", MOUSEINPUT),
                        ("pad", ctypes.c_byte * 32)]
        _anonymous_ = ("u",)
        _fields_ = [("type", wintypes.DWORD), ("u", _U)]

    _user32 = ctypes.windll.user32

    def _send(flags, dx=0, dy=0):
        inp = INPUT(type=0)  # INPUT_MOUSE
        inp.mi = MOUSEINPUT(dx, dy, 0, flags, 0, None)
        _user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(INPUT))

    def _move_abs(x, y):
        sw = _user32.GetSystemMetrics(0)
        sh = _user32.GetSystemMetrics(1)
        nx = int(x * 65535 / max(1, sw - 1))
        ny = int(y * 65535 / max(1, sh - 1))
        _send(MOUSEEVENTF_MOVE | MOUSEEVENTF_ABSOLUTE, nx, ny)

    def _move_rel(dx, dy):
        _send(MOUSEEVENTF_MOVE, dx, dy)

    def _down():
        _send(MOUSEEVENTF_LEFTDOWN)

    def _up():
        _send(MOUSEEVENTF_LEFTUP)

    def _get_pos():
        pt = wintypes.POINT()
        _user32.GetCursorPos(ctypes.byref(pt))
        return pt.x, pt.y
else:  # fallback for non-Windows (hover may not register)
    def _move_abs(x, y): ms.position = (x, y)
    def _move_rel(dx, dy): ms.move(dx, dy)
    def _down(): ms.press(mouse.Button.left)
    def _up(): ms.release(mouse.Button.left)
    def _get_pos(): return ms.position


def glide_to(x, y, steps=GLIDE_STEPS, duration=GLIDE_TIME):
    """Move the cursor to (x, y) in small real steps, like a hand would."""
    sx, sy = _get_pos()
    for i in range(1, steps + 1):
        t = i / steps
        _move_abs(round(sx + (x - sx) * t), round(sy + (y - sy) * t))
        time.sleep(duration / steps)
    # small wiggle so the game definitely registers the hover
    for dx, dy in ((2, 0), (0, 2), (-2, 0), (0, -2)):
        _move_rel(dx, dy)
        time.sleep(0.015)
    _move_abs(x, y)


running = threading.Event()
quitting = threading.Event()


def grab_screen(sct, monitor):
    shot = np.array(sct.grab(monitor))  # BGRA
    return cv2.cvtColor(shot, cv2.COLOR_BGRA2GRAY)


def find(sct, monitor, template):
    """Return the screen (x, y) center of template, or None."""
    screen = grab_screen(sct, monitor)
    result = cv2.matchTemplate(screen, template, cv2.TM_CCOEFF_NORMED)
    _, score, _, loc = cv2.minMaxLoc(result)
    if score < MATCH_THRESHOLD:
        return None
    h, w = template.shape
    return (monitor["left"] + loc[0] + w // 2,
            monitor["top"] + loc[1] + h // 2)


def click_at(x, y):
    # Glide onto the button with real input so Roblox sees the hover
    # (cursor turns into the pointing hand), then press and release.
    glide_to(x, y)
    time.sleep(HOVER_TIME)
    _down()
    time.sleep(HOLD_TIME)
    _up()


def quick_click():
    _down()
    time.sleep(0.01)
    _up()


def wait_until_stable(sct, monitor, template, timeout):
    """Wait until the button is seen STABLE_CHECKS times in a row in the
    same place (i.e. it has finished animating in). Returns its center."""
    end = time.time() + timeout
    last, streak = None, 0
    while time.time() < end and not quitting.is_set():
        pos = find(sct, monitor, template)
        if pos and last and abs(pos[0] - last[0]) <= 3 and abs(pos[1] - last[1]) <= 3:
            streak += 1
        else:
            streak = 1 if pos else 0
        last = pos
        if streak >= STABLE_CHECKS:
            time.sleep(SETTLE_DELAY)
            return pos
        time.sleep(STABLE_GAP)
    return None


def wait_until_gone(sct, monitor, template, timeout):
    end = time.time() + timeout
    while time.time() < end and not quitting.is_set():
        if not find(sct, monitor, template):
            return True
        time.sleep(0.1)
    return False


def do_rebirth(sct, monitor):
    print("Maxed! Waiting for the Rebirth button to settle...")

    # Step 1: click the small Rebirth button until the popup opens
    confirm = None
    for attempt in range(1, MAX_ATTEMPTS + 1):
        button = wait_until_stable(sct, monitor, REBIRTH_TPL, POPUP_TIMEOUT)
        if not button:
            # Popup may already be open from a previous click
            break
        print(f"Clicking Rebirth (try {attempt})")
        click_at(*button)
        confirm = wait_until_stable(sct, monitor, CONFIRM_TPL, POPUP_TIMEOUT)
        if confirm:
            break

    if not confirm:
        confirm = wait_until_stable(sct, monitor, CONFIRM_TPL, 1.0)
    if not confirm:
        print("Popup never opened - going back to clicking.")
        return False

    # Step 2: click the confirm button until the popup closes
    for attempt in range(1, MAX_ATTEMPTS + 1):
        print(f"Confirming Rebirth (try {attempt})")
        click_at(*confirm)
        if wait_until_gone(sct, monitor, CONFIRM_TPL, 2.0):
            print("Rebirth confirmed.")
            time.sleep(AFTER_REBIRTH_WAIT)
            return True
        confirm = find(sct, monitor, CONFIRM_TPL) or confirm

    print("Confirm click didn't register - will try again.")
    return False


def worker():
    rebirths = 0
    with mss.mss() as sct:
        monitor = sct.monitors[1]  # primary screen
        center = (monitor["left"] + monitor["width"] // 2,
                  monitor["top"] + monitor["height"] // 2)
        last_check = 0.0

        while not quitting.is_set():
            if not running.wait(timeout=0.1):
                continue

            now = time.time()
            if now - last_check >= CHECK_INTERVAL:
                last_check = now
                if find(sct, monitor, REBIRTH_TPL) or find(sct, monitor, CONFIRM_TPL):
                    if do_rebirth(sct, monitor):
                        rebirths += 1
                        print(f"Total rebirths this session: {rebirths}")
                    last_check = time.time()
                    continue

            if _get_pos() != center:
                glide_to(*center, steps=8, duration=0.08)
            quick_click()
            time.sleep(CLICK_INTERVAL)


def on_press(key):
    if key == TOGGLE_KEY:
        if running.is_set():
            running.clear()
            print("Paused.")
        else:
            running.set()
            print("Running.")
    elif key == QUIT_KEY:
        quitting.set()
        return False


def main():
    print("F8 = start/pause | F10 = quit")
    t = threading.Thread(target=worker, daemon=True)
    t.start()
    try:
        with keyboard.Listener(on_press=on_press) as listener:
            listener.join()
    except KeyboardInterrupt:
        pass
    finally:
        running.clear()
        quitting.set()
        t.join(timeout=2)
        print("Quit.")


if __name__ == "__main__":
    main()