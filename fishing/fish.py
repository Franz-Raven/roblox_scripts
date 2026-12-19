"""
Roblox Auto-Fishing Macro  (Windows only)
==========================================
Cycle:
  1. CAST    - hold left click for HOLD_TIME seconds
  2. WAIT    - do NOT click; watch the screen until the "Click Fast!" bar
               (red STOP button) appears. Waits as long as needed (2-10s+).
  3. REEL    - click CLICK_COUNT times, CLICK_INTERVAL seconds apart
  4. RESET   - wait until the bar disappears, short cooldown, go to step 1

Instead of guessing the 2-10 s wait with a timer, the script detects the
minigame bar, so a random bite time can't throw off the loop.

Hotkeys:
  F8  = start / pause
  F7  = print mouse position + detection info (for calibration)
  F10 = quit

Setup:
  pip install mss numpy
  Run Roblox in the SAME resolution you calibrated for (default 1920x1080),
  stand at the water, equip the rod, put the mouse over the game, press F8.
"""

import ctypes
import ctypes.wintypes
import time
import mss
import numpy as np

# ----------------------------------------------------------------- SETTINGS
HOLD_TIME       = 1.1    # seconds to hold left click when casting
CLICK_COUNT     = 12     # clicks during the minigame
CLICK_INTERVAL  = 0.10   # seconds between clicks (start-to-start)
CLICK_DOWN_TIME = 0.04   # how long each click is held down
EXTRA_CLICKS    = 40     # if the bar is STILL up after CLICK_COUNT, keep clicking (max this many)
BAR_GONE_TIME   = 0.30   # bar must be gone this long to count as closed (ignores flicker)
BITE_TIMEOUT    = 15.0   # recast if no bite after this many seconds
REACTION_DELAY  = 0.05   # delay after bar appears before first click
AFTER_CATCH     = 0.5    # pause after the HUD is back to normal before recasting
SCENE_WAIT_MAX  = 15.0   # max seconds to wait for the catch scene to end
SCENE_APPEAR_WAIT = 6.0  # after the bar closes, how long to watch for the catch scene to START
READY_STABLE    = 0.6    # HUD must look normal this long (continuously) before casting
PRE_CAST_DELAY  = 0.10   # tiny gap before pressing down to cast
POLL            = 0.015  # screen check interval (15 ms)

# "STOP" button region, measured on a 1920x1080 screen.
# (left, top, width, height). Auto-scaled to your screen size.
BASE_RES    = (1920, 1080)
STOP_REGION = (1378, 958, 112, 50)
RED_RATIO   = 0.08

SHOP_REGION = (28, 455, 172, 55)
GREEN_RATIO = 0.35
# --------------------------------------------------------------------------

user32 = ctypes.windll.user32
winmm = ctypes.windll.winmm
winmm.timeBeginPeriod(1)    

MOUSEEVENTF_LEFTDOWN = 0x0002
MOUSEEVENTF_LEFTUP   = 0x0004
VK_F6, VK_F7, VK_F8, VK_F10 = 0x75, 0x76, 0x77, 0x79


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [("dx", ctypes.c_long), ("dy", ctypes.c_long),
                ("mouseData", ctypes.c_ulong), ("dwFlags", ctypes.c_ulong),
                ("time", ctypes.c_ulong), ("dwExtraInfo", ctypes.POINTER(ctypes.c_ulong))]


class INPUT(ctypes.Structure):
    _fields_ = [("type", ctypes.c_ulong), ("mi", MOUSEINPUT)]


def _mouse(flag):
    inp = INPUT(type=0, mi=MOUSEINPUT(0, 0, 0, flag, 0, None))
    user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(inp))


def mouse_down(): _mouse(MOUSEEVENTF_LEFTDOWN)
def mouse_up():   _mouse(MOUSEEVENTF_LEFTUP)


def key_pressed(vk):
    """True once per press (edge-triggered)."""
    return user32.GetAsyncKeyState(vk) & 0x0001


class Stop(Exception):
    pass


class Macro:
    def __init__(self):
        self.sct = mss.mss()
        sw, sh = user32.GetSystemMetrics(0), user32.GetSystemMetrics(1)
        sx, sy = sw / BASE_RES[0], sh / BASE_RES[1]
        def scale(reg):
            l, t, w, h = reg
            return {"left": int(l * sx), "top": int(t * sy),
                    "width": max(1, int(w * sx)), "height": max(1, int(h * sy))}
        self.region = scale(STOP_REGION)
        self.shop_region = scale(SHOP_REGION)
        self.running = False
        self.logging = False
        self.catches = 0
        print(f"Screen {sw}x{sh}, watching region {self.region}")

    def red_ratio(self):
        img = np.asarray(self.sct.grab(self.region))  
        b, g, r = img[..., 0].astype(int), img[..., 1].astype(int), img[..., 2].astype(int)
        return float(((r > 170) & (g < 90) & (b < 110)).mean())

    def bar_visible(self):
        return self.red_ratio() >= RED_RATIO

    def green_ratio(self):
        img = np.asarray(self.sct.grab(self.shop_region))
        b, g, r = img[..., 0].astype(int), img[..., 1].astype(int), img[..., 2].astype(int)
        return float(((g > 190) & (r < 160) & (b < 90)).mean())

    def hud_normal(self):
        """False while the catch scene dims the screen."""
        return self.green_ratio() >= GREEN_RATIO

    def wait_until_ready(self):
        """Block (without clicking) until the catch scene is over."""
        if self.hud_normal():
            return True
        print("[SCENE] catch scene showing, waiting...")
        t0 = time.perf_counter()
        steady_since = None
        while time.perf_counter() - t0 < SCENE_WAIT_MAX:
            if self.hud_normal():
                steady_since = steady_since or time.perf_counter()
                if time.perf_counter() - steady_since >= READY_STABLE: 
                    print(f"[SCENE] ended after {time.perf_counter() - t0:.1f}s")
                    return True
            else:
                steady_since = None
            self.sleep_until(time.perf_counter() + POLL)
        print("[SCENE] still dimmed after timeout, check SHOP_REGION with F7")
        return False

    def check_keys(self):
        if key_pressed(VK_F10):
            raise SystemExit
        if key_pressed(VK_F8):
            self.running = not self.running
            print("RUNNING" if self.running else "PAUSED")
            if not self.running:
                mouse_up()
                raise Stop
        if key_pressed(VK_F7):
            p = ctypes.wintypes.POINT()
            user32.GetCursorPos(ctypes.byref(p))
            print(f"mouse=({p.x},{p.y})  red={self.red_ratio():.3f} (bar={self.bar_visible()})  "
                  f"green={self.green_ratio():.3f} (hud_normal={self.hud_normal()})")

    def sleep_until(self, t_end):
        """Precise sleep that still responds to hotkeys."""
        while True:
            now = time.perf_counter()
            if now >= t_end:
                return
            self.check_keys()
            time.sleep(min(0.005, t_end - now))

    def cycle(self):
        if self.bar_visible():
            print("[CAST] bar still on screen, finishing it first")
            self.reel()
            return

        if not self.wait_until_ready():
            return

        # 1. CAST
        print("[CAST] holding")
        self.sleep_until(time.perf_counter() + PRE_CAST_DELAY)
        mouse_down()
        try:
            self.sleep_until(time.perf_counter() + HOLD_TIME)
        finally:
            mouse_up()

        print("[WAIT] watching for bite")
        t0 = time.perf_counter()
        while not self.bar_visible():
            if time.perf_counter() - t0 > BITE_TIMEOUT:
                print("No bite detected, recasting")
                return
            self.sleep_until(time.perf_counter() + POLL)
        print(f"Bite after {time.perf_counter() - t0:.2f}s")

        # 3. REEL
        self.sleep_until(time.perf_counter() + REACTION_DELAY)
        self.reel()

    def click(self):
        mouse_down()
        time.sleep(CLICK_DOWN_TIME)
        mouse_up()

    def wait_bar_closed(self, timeout):
        """True once the bar has been gone for BAR_GONE_TIME continuously."""
        t0 = time.perf_counter()
        gone_since = None
        while time.perf_counter() - t0 < timeout:
            if self.bar_visible():
                gone_since = None
            else:
                gone_since = gone_since or time.perf_counter()
                if time.perf_counter() - gone_since >= BAR_GONE_TIME:
                    return True
            self.sleep_until(time.perf_counter() + POLL)
        return False

    def reel(self):
        print("[REEL] clicking")
        start = time.perf_counter()
        for i in range(CLICK_COUNT):
            self.sleep_until(start + i * CLICK_INTERVAL)
            self.click()

        extra = 0
        self.sleep_until(time.perf_counter() + CLICK_INTERVAL)
        while self.bar_visible() and extra < EXTRA_CLICKS:
            self.click()
            extra += 1
            self.sleep_until(time.perf_counter() + CLICK_INTERVAL)
        if extra:
            print(f"[REEL] needed {extra} extra clicks")

        if not self.wait_bar_closed(timeout=6):
            print("[RESET] bar never closed, check STOP_REGION with F7")
        t0 = time.perf_counter()
        appeared = False
        while time.perf_counter() - t0 < SCENE_APPEAR_WAIT:
            if not self.hud_normal():
                appeared = True
                print(f"[SCENE] started {time.perf_counter() - t0:.2f}s after bar closed")
                break
            self.sleep_until(time.perf_counter() + POLL)
        if not appeared:
            print(f"[SCENE] none seen within {SCENE_APPEAR_WAIT}s (fish escaped?)")
        self.wait_until_ready()

        self.catches += 1
        print(f"[DONE] cycle {self.catches}, recasting in {AFTER_CATCH}s")
        self.sleep_until(time.perf_counter() + AFTER_CATCH)

    def run(self):
        print("F8 = start/pause | F6 = live log (no clicks) | F7 = one reading | F10 = quit")
        log_t0 = None
        while True:
            try:
                if self.running:
                    self.cycle()
                else:
                    self.check_keys()
                    if key_pressed(VK_F6):
                        self.logging = not self.logging
                        log_t0 = time.perf_counter()
                        print("LOG ON (fish manually, watch the numbers)" if self.logging else "LOG OFF")
                    if self.logging:
                        print(f"t={time.perf_counter() - log_t0:6.2f}s  "
                              f"bar={'YES' if self.bar_visible() else ' - '}  "
                              f"hud={'normal' if self.hud_normal() else 'DIMMED'}  "
                              f"(red={self.red_ratio():.2f} green={self.green_ratio():.2f})")
                        time.sleep(0.1)
                    else:
                        time.sleep(0.02)
            except Stop:
                pass


if __name__ == "__main__":
    try:
        Macro().run()
    except (SystemExit, KeyboardInterrupt):
        mouse_up()
        print("Quit.")
    finally:
        winmm.timeEndPeriod(1)