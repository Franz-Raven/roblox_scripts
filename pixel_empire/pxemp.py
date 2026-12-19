"""
Auto Macro - a small window app with two tabs.

Auto Clicker tab:
  Left-clicks wherever your cursor is, every <interval> seconds.

Movement tab:
  Line        : A (left), D (right), repeat
  Square      : S (down), A (left), W (up), D (right), repeat
  Diagonal ↘  : S+D (to bottom-right), W+A (back to top-left), repeat
  Diagonal ↙  : S+A (to bottom-left), W+D (back to top-right), repeat

Controls (act on whichever tab is open):
  Start button       start / stop
  Mouse button 4     start / stop  (back side button)
  Mouse button 5     close the script (front side button)

Setup:   pip install pynput
Run:     python auto_move.py
"""

import ctypes
import sys
import threading
import time
import tkinter as tk
from tkinter import ttk

from pynput import keyboard, mouse

# ---------------- Settings ----------------
# Each step is a string of keys held together ("sd" = S + D at once).
PATTERNS = {
    "Line (left ↔ right)": ["a", "d"],
    "Square (down → left → up → right)": ["s", "a", "w", "d"],
    "Diagonal ↘ (top-left ↔ bottom-right)": ["sd", "wa"],
    "Diagonal ↙ (top-right ↔ bottom-left)": ["sa", "wd"],
}
MOVE_PRESETS = ["0.5", "1", "2"]
CLICK_PRESETS = ["0.01", "0.05", "0.1", "0.5", "1"]
# Mouse 4 / Mouse 5 (side buttons). Windows/macOS call them x1/x2,
# Linux calls them button8/button9.
TOGGLE_BUTTON = getattr(mouse.Button, "x1", None) or getattr(mouse.Button, "button8", None)
CLOSE_BUTTON = getattr(mouse.Button, "x2", None) or getattr(mouse.Button, "button9", None)
# ------------------------------------------


# ---------- Real key and mouse input (what Roblox listens to) ----------
if sys.platform == "win32":
    from ctypes import wintypes

    KEYEVENTF_KEYUP = 0x0002
    KEYEVENTF_SCANCODE = 0x0008
    MOUSEEVENTF_LEFTDOWN = 0x0002
    MOUSEEVENTF_LEFTUP = 0x0004
    SCANCODES = {"w": 0x11, "a": 0x1E, "s": 0x1F, "d": 0x20}

    class KEYBDINPUT(ctypes.Structure):
        _fields_ = [("wVk", wintypes.WORD), ("wScan", wintypes.WORD),
                    ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD),
                    ("dwExtraInfo", ctypes.POINTER(wintypes.ULONG))]

    class MOUSEINPUT(ctypes.Structure):
        _fields_ = [("dx", wintypes.LONG), ("dy", wintypes.LONG),
                    ("mouseData", wintypes.DWORD), ("dwFlags", wintypes.DWORD),
                    ("time", wintypes.DWORD),
                    ("dwExtraInfo", ctypes.POINTER(wintypes.ULONG))]

    class INPUT(ctypes.Structure):
        class _U(ctypes.Union):
            _fields_ = [("ki", KEYBDINPUT), ("mi", MOUSEINPUT),
                        ("pad", ctypes.c_byte * 32)]
        _anonymous_ = ("u",)
        _fields_ = [("type", wintypes.DWORD), ("u", _U)]

    def _send(inp):
        ctypes.windll.user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(INPUT))

    def _send_key(key, up):
        inp = INPUT(type=1)  # INPUT_KEYBOARD
        flags = KEYEVENTF_SCANCODE | (KEYEVENTF_KEYUP if up else 0)
        inp.ki = KEYBDINPUT(0, SCANCODES[key], flags, 0, None)
        _send(inp)

    def _send_mouse(flags):
        inp = INPUT(type=0)  # INPUT_MOUSE
        inp.mi = MOUSEINPUT(0, 0, 0, flags, 0, None)
        _send(inp)

    def key_down(key): _send_key(key, False)
    def key_up(key): _send_key(key, True)
    def left_down(): _send_mouse(MOUSEEVENTF_LEFTDOWN)
    def left_up(): _send_mouse(MOUSEEVENTF_LEFTUP)
else:
    _kb = keyboard.Controller()
    _ms = mouse.Controller()
    def key_down(key): _kb.press(key)
    def key_up(key): _kb.release(key)
    def left_down(): _ms.press(mouse.Button.left)
    def left_up(): _ms.release(mouse.Button.left)


def release_all():
    for k in ("w", "a", "s", "d"):
        try:
            key_up(k)
        except Exception:
            pass


# ---------- Workers ----------
class Worker:
    """Runs _loop() in a background thread until stopped."""

    def __init__(self):
        self.running = threading.Event()
        self.thread = None

    def start(self, **settings):
        if self.running.is_set():
            return
        self.settings = settings
        self.running.set()
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    def stop(self):
        self.running.clear()
        if self.thread:
            self.thread.join(timeout=3)
        self.cleanup()

    def _run(self):
        try:
            self._loop()
        finally:
            self.running.clear()
            self.cleanup()

    def _wait(self, seconds):
        """Sleep that ends early when stopped. Returns False if stopped."""
        end = time.time() + seconds
        while time.time() < end:
            if not self.running.is_set():
                return False
            time.sleep(min(0.01, max(0.0, end - time.time())))
        return self.running.is_set()

    def _loop(self):
        raise NotImplementedError

    def cleanup(self):
        pass


class Mover(Worker):
    def _loop(self):
        keys = self.settings["keys"]
        hold = self.settings["hold"]
        interval = self.settings["interval"]
        i = 0
        while self.running.is_set():
            step = keys[i % len(keys)]   # e.g. "a" or "sd"
            for key in step:
                key_down(key)
            ok = self._wait(hold)
            for key in step:
                key_up(key)
            if not ok:
                break
            if interval > 0 and not self._wait(interval):
                break
            i += 1

    def cleanup(self):
        release_all()


class Clicker(Worker):
    def _loop(self):
        interval = self.settings["interval"]
        press = min(0.01, interval / 2)   # how long each click is held
        next_click = time.time()
        while self.running.is_set():
            left_down()
            time.sleep(press)
            left_up()
            # aim for fixed click times so the rate matches the interval
            next_click = max(next_click + interval, time.time())
            if not self._wait(next_click - time.time()):
                break

    def cleanup(self):
        try:
            left_up()
        except Exception:
            pass


# ---------- Window ----------
class App:
    def __init__(self, root):
        self.root = root
        self.workers = {"clicker": Clicker(), "movement": Mover()}
        self.active = None            # which worker is running
        self.toggle_request = threading.Event()
        self.close_request = threading.Event()

        root.title("Auto Macro")
        root.resizable(False, False)
        outer = ttk.Frame(root, padding=12)
        outer.grid()

        self.tabs = ttk.Notebook(outer)
        self.tabs.grid(row=0, column=0, sticky="ew")
        self.clicker_tab = self.build_clicker_tab()
        self.move_tab = self.build_movement_tab()
        self.tabs.add(self.clicker_tab, text="  Auto Clicker  ")
        self.tabs.add(self.move_tab, text="  Movement  ")

        # Shared Start button + status
        self.start_btn = ttk.Button(outer, text="Start", command=self.toggle)
        self.start_btn.grid(row=1, column=0, sticky="ew", pady=(12, 6), ipady=4)
        self.status = ttk.Label(outer, text="Stopped", foreground="gray")
        self.status.grid(row=2, column=0)
        ttk.Label(outer, text="Start / Mouse 4 run the open tab  •  Mouse 5 = close",
                  foreground="gray").grid(row=3, column=0, pady=(6, 0))

        # Mouse side buttons (listener runs in its own thread, so it only
        # sets flags; the window checks them every 50 ms)
        self.listener = mouse.Listener(on_click=self.on_click)
        self.listener.start()
        root.protocol("WM_DELETE_WINDOW", self.close)
        root.after(50, self.poll)

    # ----- Tabs -----
    def build_clicker_tab(self):
        tab = ttk.Frame(self.tabs, padding=14)
        ttk.Label(tab, text="Left-clicks wherever your cursor is.").grid(
            row=0, column=0, columnspan=2, sticky="w", pady=(0, 10))
        ttk.Label(tab, text="Click interval (seconds):").grid(row=1, column=0, sticky="w", pady=3)
        self.click_interval = ttk.Combobox(tab, values=CLICK_PRESETS, width=10)
        self.click_interval.set("0.1")
        self.click_interval.grid(row=1, column=1, sticky="w", padx=(8, 0))
        self.click_rate = ttk.Label(tab, foreground="gray")
        self.click_rate.grid(row=2, column=0, columnspan=2, sticky="w", pady=(4, 0))
        for ev in ("<<ComboboxSelected>>", "<KeyRelease>"):
            self.click_interval.bind(ev, lambda e: self.update_rate())
        self.update_rate()
        self.clicker_inputs = [self.click_interval]
        return tab

    def build_movement_tab(self):
        tab = ttk.Frame(self.tabs, padding=14)
        ttk.Label(tab, text="Movement pattern", font=("Segoe UI", 10, "bold")).grid(
            row=0, column=0, columnspan=2, sticky="w")
        self.pattern = tk.StringVar(value=list(PATTERNS)[0])
        pat_frame = ttk.Frame(tab)
        pat_frame.grid(row=1, column=0, columnspan=2, sticky="w")
        radios = []
        for name in PATTERNS:
            rb = ttk.Radiobutton(pat_frame, text=name, value=name, variable=self.pattern)
            rb.pack(anchor="w", pady=1)
            radios.append(rb)

        ttk.Separator(tab).grid(row=2, column=0, columnspan=2, sticky="ew", pady=10)

        ttk.Label(tab, text="Timing (seconds)", font=("Segoe UI", 10, "bold")).grid(
            row=3, column=0, columnspan=2, sticky="w")
        ttk.Label(tab, text="Key hold:").grid(row=4, column=0, sticky="w", pady=3)
        self.hold = ttk.Combobox(tab, values=MOVE_PRESETS, width=10)
        self.hold.set("1")
        self.hold.grid(row=4, column=1, sticky="w")

        ttk.Label(tab, text="Interval between presses:").grid(row=5, column=0, sticky="w", pady=3)
        self.move_interval = ttk.Combobox(tab, values=["0"] + MOVE_PRESETS, width=10)
        self.move_interval.set("0")
        self.move_interval.grid(row=5, column=1, sticky="w")

        ttk.Label(tab, text="Pick a value or type your own (e.g. 0.75)",
                  foreground="gray").grid(row=6, column=0, columnspan=2, sticky="w")
        self.movement_inputs = [self.hold, self.move_interval] + radios
        return tab

    def update_rate(self):
        try:
            v = float(self.click_interval.get())
            text = f"≈ {1 / v:.1f} clicks per second" if v > 0 else ""
        except ValueError:
            text = ""
        self.click_rate.config(text=text)

    # ----- Start / stop -----
    def current_tab(self):
        return "clicker" if self.tabs.index(self.tabs.select()) == 0 else "movement"

    @staticmethod
    def read_number(box, name, allow_zero):
        try:
            v = float(box.get())
        except ValueError:
            raise ValueError(f"{name} must be a number")
        if v < 0 or (v == 0 and not allow_zero):
            raise ValueError(f"{name} must be {'0 or more' if allow_zero else 'more than 0'}")
        return v

    def toggle(self):
        if self.active:
            self.workers[self.active].stop()
            self.set_running(None)
            return

        which = self.current_tab()
        try:
            if which == "clicker":
                interval = self.read_number(self.click_interval, "Click interval", allow_zero=False)
                self.workers["clicker"].start(interval=interval)
            else:
                hold = self.read_number(self.hold, "Key hold", allow_zero=False)
                interval = self.read_number(self.move_interval, "Interval", allow_zero=True)
                self.workers["movement"].start(
                    keys=PATTERNS[self.pattern.get()], hold=hold, interval=interval)
        except ValueError as e:
            self.status.config(text=str(e), foreground="red")
            return
        self.set_running(which)

    def set_running(self, which):
        self.active = which
        on = which is not None
        self.start_btn.config(text="Stop" if on else "Start")
        if on:
            label = "Auto clicker" if which == "clicker" else "Movement"
            self.status.config(text=f"{label}: running...", foreground="green")
        else:
            self.status.config(text="Stopped", foreground="gray")

        # Lock the running tab's settings and the other tab while running
        for w in self.clicker_inputs + self.movement_inputs:
            w.config(state="disabled" if on else "normal")
        for i in range(2):
            locked = on and self.tabs.index(self.tabs.select()) != i
            self.tabs.tab(i, state="disabled" if locked else "normal")

    # ----- Mouse buttons + housekeeping -----
    def on_click(self, x, y, button, pressed):
        if not pressed:
            return
        if button == TOGGLE_BUTTON:
            self.toggle_request.set()
        elif button == CLOSE_BUTTON:
            self.close_request.set()

    def poll(self):
        if self.close_request.is_set():
            self.close()
            return
        if self.toggle_request.is_set():
            self.toggle_request.clear()
            self.toggle()
        # keep the button in sync if a worker stopped on its own
        if self.active and not self.workers[self.active].running.is_set():
            self.set_running(None)
        self.root.after(50, self.poll)

    def close(self):
        for w in self.workers.values():
            w.stop()
        self.listener.stop()
        self.root.destroy()


if __name__ == "__main__":
    if sys.platform == "win32":
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(2)  # crisp window
        except Exception:
            pass
    root = tk.Tk()
    App(root)
    root.mainloop()