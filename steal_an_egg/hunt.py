"""
Roblox Auto Hunt + Key Rotation  (Windows)
===========================================
One mouse side button turns everything on/off:

  * KEY ROTATION  - presses KEYS one after another, CYCLE_TIME / len(KEYS) apart
  * AUTO HUNT     - finds things that are MOVING across the screen and walks
                    to the nearest one with W/A/S/D. If nothing has moved for
                    NO_TARGET_TURN seconds, the camera turns to look elsewhere.

  Never approached:
    - the dragons under the "DRAGON FORGE" label
    - the mammoth under the "SNOWFLAKE EXCHANGE" label
    (also anything that only animates in place - it has to actually travel)

  Overlay (for checking):
    RED box    = moving thing being tracked (a target)
    YELLOW box = no-go zone under a Dragon Forge / Snowflake Exchange label
    GREEN dot  = where the script thinks your character is (PLAYER_POS)

How hunting works:
  The camera follows your character, so while walking the whole screen moves
  and motion can't be detected. So the hunter works in short steps:
    LOOK (stand still, watch) -> GO (walk toward target) -> LOOK ...
  Walk time depends on distance: GO_MIN for a close enemy, longer the farther
  it is (GO_PER_1000PX), never more than GO_MAX.

Setup:
  pip install mss numpy opencv-python
  Roblox fullscreen/maximized on the main monitor (made for 1920x1080).
  Click into Roblox, then press the mouse side button.
  Quit: Ctrl+C in the console.
"""

import base64
import ctypes
import math
import signal
import sys
import threading
import time

import cv2
import mss
import numpy as np

# ============================================================== SETTINGS
# --- on/off
TOGGLE_BUTTON = 0x05     # 0x05 = side button 1 (Back), 0x06 = side button 2 (Forward)

# --- key rotation
KEYS          = [1, 3, 4]
CYCLE_TIME    = 1.1      # cooldown + safety margin
KEY_HOLD      = 0.03

# --- hunting
PLAYER_POS     = (960, 565)  # your character on screen (1920x1080 coords)
GO_MIN         = 0.35        # walk time for a close enemy (seconds)
GO_MAX         = 1.8         # walk time for a far enemy (cap) - then look again
GO_PER_1000PX  = 1.2         # extra walk seconds per 1000 px of distance to the enemy
SETTLE_TIME    = 0.25        # wait after stopping so the camera stops moving
ARRIVE_RADIUS  = 130         # px: close enough, stop walking (let the attacks hit)
NO_TARGET_TURN = 3.0         # s with nothing moving -> turn
TURN_KEY       = "right"     # "right" or "left" arrow key (rotates Roblox camera)
TURN_TIME      = 0.35        # how long the arrow key is held per turn
HORIZON_Y      = 185         # ignore anything above this y (sky / far scenery)
DEPTH_WEIGHT   = 2.5         # things higher on screen are farther away than they look

# --- overlay
SHOW_OVERLAY   = True

# --- detection tuning (1920x1080 units; usually no need to touch)
PROC_SCALE     = 0.5         # motion detection runs at half resolution (faster)
DIFF_THRESH    = 14
DIFF_GAP       = 0.2         # compare with the frame from 0.2 s ago (catches slow walkers)
# Sizes/distances below are for a monster NEXT TO the player. Higher on screen
# = farther away, so they shrink automatically with distance (see depth()).
MIN_BLOB_AREA  = 250         # px^2
MIN_BLOB_FLOOR = 25          # px^2, smallest blob ever accepted (far away)
MATCH_DIST     = 90
TRACK_WINDOW   = 2.0
MIN_HITS       = 6
MIN_TRAVEL     = 40          # px a thing must travel to count as "moving"
MIN_TRAVEL_FLOOR = 8         # px, far away
STRAIGHTNESS   = 0.45        # net travel / path length; flicker jumps around randomly
TRACK_TTL      = 1.0
GROUND_Y0      = 150         # y of the horizon in the default camera view (1080p)
CAMERA_MOVED   = 0.15        # >15% of the screen changed = camera moved, ignore frame
LABEL_INTERVAL = 1.5         # s between label scans
LABEL_THRESH   = 0.65
LABEL_MAX_Y    = 650

# Screen areas that are HUD, never treated as moving things (1920x1080)
HUD_BOXES = [(0, 0, 1920, 110),       # top bar + Roblox buttons
             (0, 430, 300, 680),      # Shop / Index / Slow Mode
             (0, 760, 420, 1080),     # snowflakes / speed / money / friend boost
             (620, 990, 1300, 1080),  # hotbar
             (1600, 330, 1920, 780),  # right-side buttons
             (1600, 920, 1920, 1080), # bottom-right timers
             (1730, 50, 1920, 90)]    # top-right bar
PLAYER_MASK_R = 70
BASE = (1920, 1080)
# ======================================================================

try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)   # real pixel coordinates
except Exception:
    pass
try:
    user32 = ctypes.windll.user32
    winmm = ctypes.windll.winmm
except AttributeError:          # not Windows (lets the detector be tested elsewhere)
    user32 = winmm = None

# ---------------------------------------------------------------- input
KEYEVENTF_EXTENDEDKEY = 0x0001
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_SCANCODE = 0x0008
SCAN_NUM = {1: 0x02, 2: 0x03, 3: 0x04, 4: 0x05, 5: 0x06, 6: 0x07, 7: 0x08, 8: 0x09, 9: 0x0A, 0: 0x0B}
SCAN_W, SCAN_A, SCAN_S, SCAN_D = 0x11, 0x1E, 0x1F, 0x20
SCAN_LEFT, SCAN_RIGHT = 0x4B, 0x4D          # arrow keys (extended)
PUL = ctypes.POINTER(ctypes.c_ulong)


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [("wVk", ctypes.c_ushort), ("wScan", ctypes.c_ushort), ("dwFlags", ctypes.c_ulong),
                ("time", ctypes.c_ulong), ("dwExtraInfo", PUL)]


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [("dx", ctypes.c_long), ("dy", ctypes.c_long), ("mouseData", ctypes.c_ulong),
                ("dwFlags", ctypes.c_ulong), ("time", ctypes.c_ulong), ("dwExtraInfo", PUL)]


class _U(ctypes.Union):
    _fields_ = [("ki", KEYBDINPUT), ("mi", MOUSEINPUT)]


class INPUT(ctypes.Structure):
    _fields_ = [("type", ctypes.c_ulong), ("u", _U)]


def send_key(scan, up=False, extended=False):
    flags = KEYEVENTF_SCANCODE | (KEYEVENTF_KEYUP if up else 0) | (KEYEVENTF_EXTENDEDKEY if extended else 0)
    inp = INPUT(type=1, u=_U(ki=KEYBDINPUT(0, scan, flags, 0, None)))
    user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(inp))


class Movement:
    """Keeps track of which W/A/S/D keys are held so they can be changed cleanly."""
    def __init__(self):
        self.held = set()
        self.lock = threading.Lock()

    def set(self, scans):
        with self.lock:
            for s in self.held - set(scans):
                send_key(s, up=True)
            for s in set(scans) - self.held:
                send_key(s)
            self.held = set(scans)

    def release(self):
        self.set([])


# ---------------------------------------------------------------- detection
def hud_mask(w, h):
    sx, sy = w / BASE[0], h / BASE[1]
    m = np.full((h, w), 255, np.uint8)
    for x0, y0, x1, y1 in HUD_BOXES:
        m[int(y0 * sy):int(y1 * sy), int(x0 * sx):int(x1 * sx)] = 0
    return m


def depth(y_1080):
    """1.0 at the player's distance, smaller for things higher up (farther away)."""
    return min(2.0, max(0.12, (y_1080 - GROUND_Y0) / (PLAYER_POS[1] - GROUND_Y0)))


class Track:
    _next = 0

    def __init__(self, t, c, box, s):
        Track._next += 1
        self.id, self.s = Track._next, s
        self.hist = [(t, c, box)]

    @property
    def last(self):
        return self.hist[-1]

    def add(self, t, c, box):
        self.hist.append((t, c, box))
        self.hist = [h for h in self.hist if t - h[0] <= TRACK_WINDOW]

    def moving(self):
        if len(self.hist) < MIN_HITS:
            return False
        pts = [h[1] for h in self.hist]
        a, b = pts[:3], pts[-3:]
        ax = sum(p[0] for p in a) / 3; ay = sum(p[1] for p in a) / 3
        bx = sum(p[0] for p in b) / 3; by = sum(p[1] for p in b) / 3
        net = math.hypot(bx - ax, by - ay)
        f = depth(by / self.s)
        if net < max(MIN_TRAVEL_FLOOR, MIN_TRAVEL * f) * self.s:
            return False
        # walkers go roughly one way; flicker (flames, snow, crystals) and things
        # animating in place jump back and forth -> long path, little net travel
        step = max(1, len(pts) // 6)
        sub = pts[::step] + [pts[-1]]
        path = sum(math.hypot(q[0] - p[0], q[1] - p[1]) for p, q in zip(sub, sub[1:]))
        return path > 0 and net / path >= STRAIGHTNESS


class MotionTracker:
    def __init__(self, w, h):
        self.s = ((w / BASE[0]) + (h / BASE[1])) / 2
        self.mask = hud_mask(w, h)
        cv2.circle(self.mask, (int(PLAYER_POS[0] * w / BASE[0]), int(PLAYER_POS[1] * h / BASE[1])),
                   int(PLAYER_MASK_R * self.s), 0, -1)
        self.mask_px = max(1, cv2.countNonZero(self.mask))
        self.k = np.ones((max(3, int(12 * self.s) | 1),) * 2, np.uint8)
        self.reset()

    def reset(self):
        self.buf = []            # (t, gray) recent frames
        self.tracks = []

    def update(self, bgr, t):
        """Returns (moving_tracks, camera_moved)."""
        gray = cv2.GaussianBlur(cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY), (5, 5), 0)
        self.buf.append((t, gray))
        while len(self.buf) > 2 and t - self.buf[1][0] >= DIFF_GAP:
            self.buf.pop(0)
        if t - self.buf[0][0] < DIFF_GAP * 0.5:
            return [], False
        d = cv2.absdiff(gray, self.buf[0][1])
        _, th = cv2.threshold(d, DIFF_THRESH, 255, cv2.THRESH_BINARY)
        th = cv2.bitwise_and(th, self.mask)
        if cv2.countNonZero(th) / self.mask_px > CAMERA_MOVED:
            self.tracks = []
            return [], True
        th = cv2.morphologyEx(th, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
        th = cv2.dilate(th, self.k)
        n, _, st, cen = cv2.connectedComponentsWithStats(th)
        blobs = []
        for i in range(1, n):
            x, y, w, h, a = st[i]
            f = depth(cen[i][1] / self.s)
            if a >= max(MIN_BLOB_FLOOR, MIN_BLOB_AREA * f * f) * self.s * self.s:
                blobs.append(((float(cen[i][0]), float(cen[i][1])), (int(x), int(y), int(w), int(h))))
        used = set()
        for c, box in sorted(blobs, key=lambda b: -b[1][2] * b[1][3]):
            best, bd = None, MATCH_DIST * self.s
            for tr in self.tracks:
                if tr.id in used:
                    continue
                d = math.hypot(c[0] - tr.last[1][0], c[1] - tr.last[1][1])
                if d < bd:
                    best, bd = tr, d
            if best is None:
                best = Track(t, c, box, self.s)
                self.tracks.append(best)
            else:
                best.add(t, c, box)
            used.add(best.id)
        self.tracks = [tr for tr in self.tracks if t - tr.last[0] <= TRACK_TTL]
        return [tr for tr in self.tracks if tr.moving()], False


class LabelFinder:
    """Finds the 'DRAGON FORGE' / 'SNOWFLAKE EXCHANGE' floating labels."""
    TEMPLATES = [("dragon", "dragon_s", (0.75, 1.2)), ("dragon", "dragon_m", (0.85, 1.15)),
                 ("dragon", "dragon", (0.9, 1.5)), ("snow", "snow", (0.6, 1.25)),
                 ("snow", "snow_big", (0.8, 1.6))]

    def __init__(self):
        self.tpls = []
        for name, key, (lo, hi) in self.TEMPLATES:
            buf = np.frombuffer(base64.b64decode(TEMPLATE_DATA[key]), np.uint8)
            self.tpls.append((name, cv2.imdecode(buf, cv2.IMREAD_GRAYSCALE), np.arange(lo, hi + 1e-6, 0.03)))

    def find(self, bgr):
        H, W = bgr.shape[:2]
        sx, sy = W / BASE[0], H / BASE[1]
        g = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
        g = cv2.bitwise_and(g, hud_mask(W, H))[:int(LABEL_MAX_Y * sy)]
        rs = (sx + sy) / 2
        best = {}
        for name, tpl, scales in self.tpls:
            for s in scales:
                f = s * rs
                t = cv2.resize(tpl, None, fx=f, fy=f, interpolation=cv2.INTER_AREA if f < 1 else cv2.INTER_LINEAR)
                if t.shape[0] < 5 or t.shape[0] > g.shape[0] or t.shape[1] > g.shape[1]:
                    continue
                _, mx, _, loc = cv2.minMaxLoc(cv2.matchTemplate(g, t, cv2.TM_CCOEFF_NORMED))
                if mx > best.get(name, (0,))[0]:
                    best[name] = (mx, (loc[0], loc[1], t.shape[1], t.shape[0]))
        return [(n, sc, b) for n, (sc, b) in best.items() if sc >= LABEL_THRESH]


def exclusion_zone(label_box, W, H):
    """No-go area under a label, scaled with label size (closer = bigger)."""
    x, y, w, h = label_box
    zw, zh = max(w * 2.8, 240), max(h * 16, 220)
    cx = x + w / 2
    x0, x1 = max(0, cx - zw / 2), min(W, cx + zw / 2)
    y0, y1 = max(0, y + h * 1.2), min(H, y + zh)      # starts just under the title
    return (int(x0), int(y0), int(x1 - x0), int(y1 - y0))


def in_zone(pt, zones):
    return any(zx <= pt[0] <= zx + zw and zy <= pt[1] <= zy + zh for zx, zy, zw, zh in zones)


def ground_dist(dx, dy):
    """Screen offset -> rough real distance (up on screen = farther)."""
    return math.hypot(dx, dy * DEPTH_WEIGHT if dy < 0 else dy)


def move_keys(dx, dy):
    """8-direction W/A/S/D toward a screen offset (screen up = forward)."""
    ang = math.degrees(math.atan2(-dy, dx))          # 0 = right, 90 = up
    sector = int(round(ang / 45.0)) % 8
    return [[SCAN_D], [SCAN_W, SCAN_D], [SCAN_W], [SCAN_W, SCAN_A],
            [SCAN_A], [SCAN_S, SCAN_A], [SCAN_S], [SCAN_S, SCAN_D]][sector]


# ---------------------------------------------------------------- shared state
class State:
    def __init__(self):
        self.lock = threading.Lock()
        self.running = False
        self.quit = False
        self.targets = []        # screen boxes (x, y, w, h)
        self.zones = []          # screen boxes
        self.status = "OFF"
        self.look_frame = None   # latest full-res frame taken while standing still


S = State()
MOVE = Movement() if user32 else None


# ---------------------------------------------------------------- threads
def key_rotation_thread():
    interval = CYCLE_TIME / len(KEYS)
    was_running, start, n = False, 0.0, 0
    while not S.quit:
        if S.running:
            if not was_running:
                start, n, was_running = time.perf_counter(), 0, True
            due = start + n * interval
            now = time.perf_counter()
            if now >= due:
                scan = SCAN_NUM[KEYS[n % len(KEYS)]]
                send_key(scan); time.sleep(KEY_HOLD); send_key(scan, up=True)
                n += 1
            else:
                time.sleep(min(0.005, due - now))
        else:
            was_running = False
            time.sleep(0.02)


def label_thread():
    finder = LabelFinder()
    while not S.quit:
        frame = S.look_frame
        if S.running and frame is not None:
            H, W = frame.shape[:2]
            zones = [exclusion_zone(b, W, H) for _, _, b in finder.find(frame)]
            with S.lock:
                S.zones = zones
        time.sleep(LABEL_INTERVAL)


def hunter_thread():
    sct = mss.mss()
    mon = sct.monitors[1]
    W, H = mon["width"], mon["height"]
    pw, ph = int(W * PROC_SCALE), int(H * PROC_SCALE)
    tracker = MotionTracker(pw, ph)
    px, py = PLAYER_POS[0] * W / BASE[0], PLAYER_POS[1] * H / BASE[1]
    sc = ((W / BASE[0]) + (H / BASE[1])) / 2
    turn_scan = SCAN_RIGHT if TURN_KEY == "right" else SCAN_LEFT

    state, until, last_seen, was_running = "LOOK", 0.0, 0.0, False
    while not S.quit:
        now = time.perf_counter()
        if not S.running:
            if was_running:
                MOVE.release(); send_key(turn_scan, up=True, extended=True)
                tracker.reset()
                with S.lock:
                    S.targets, S.status = [], "OFF"
                was_running = False
            time.sleep(0.02)
            continue
        if not was_running:
            was_running, state, last_seen = True, "LOOK", now
            tracker.reset()

        frame = np.asarray(sct.grab(mon))[:, :, :3]

        if state == "SETTLE":
            if now >= until:
                tracker.reset()
                state = "LOOK"

        elif state == "LOOK":
            S.look_frame = frame
            small = cv2.resize(frame, (pw, ph), interpolation=cv2.INTER_AREA)
            moving, cam = tracker.update(small, now)
            with S.lock:
                zones = list(S.zones)
            targets = []
            for tr in moving:
                x, y, w, h = [v / PROC_SCALE for v in tr.last[2]]
                c = (tr.last[1][0] / PROC_SCALE, tr.last[1][1] / PROC_SCALE)
                if c[1] < HORIZON_Y * sc or in_zone(c, zones):
                    continue
                targets.append(((x, y, w, h), c))
            with S.lock:
                S.targets = [b for b, _ in targets]
                S.status = "LOOK (camera moving)" if cam else f"LOOK  targets={len(targets)}"
            if targets:
                last_seen = now
                box, c = min(targets, key=lambda t: ground_dist(t[1][0] - px, t[1][1] - py))
                dx, dy = c[0] - px, c[1] - py
                if math.hypot(dx, dy) > ARRIVE_RADIUS * sc:
                    # farther enemy = longer walk (distance in 1080p px, depth-weighted)
                    dist = ground_dist(dx / sc, dy / sc)
                    walk = min(GO_MAX, max(GO_MIN, GO_MIN + (dist - ARRIVE_RADIUS) / 1000.0 * GO_PER_1000PX))
                    MOVE.set(move_keys(dx, dy))
                    state, until = "GO", now + walk
                    with S.lock:
                        S.status = f"GO {walk:.1f}s"
            elif now - last_seen >= NO_TARGET_TURN:
                send_key(turn_scan, extended=True)
                state, until = "TURN", now + TURN_TIME
                with S.lock:
                    S.status, S.targets = "TURN", []

        elif state == "GO":
            if now >= until:
                MOVE.release()
                state, until = "SETTLE", now + SETTLE_TIME

        elif state == "TURN":
            if now >= until:
                send_key(turn_scan, up=True, extended=True)
                last_seen = now
                state, until = "SETTLE", now + SETTLE_TIME

        time.sleep(0.005)


def toggle_thread():
    was_down = bool(user32.GetAsyncKeyState(TOGGLE_BUTTON) & 0x8000)
    while not S.quit:
        down = bool(user32.GetAsyncKeyState(TOGGLE_BUTTON) & 0x8000)
        if down and not was_down:
            S.running = not S.running
            print("ON" if S.running else "OFF")
        was_down = down
        time.sleep(0.01)


# ---------------------------------------------------------------- overlay
def run_overlay():
    import tkinter as tk
    root = tk.Tk()
    W, H = root.winfo_screenwidth(), root.winfo_screenheight()
    root.overrideredirect(True)
    root.geometry(f"{W}x{H}+0+0")
    root.attributes("-topmost", True)
    root.config(bg="black")
    root.attributes("-transparentcolor", "black")
    cv_ = tk.Canvas(root, width=W, height=H, bg="black", highlightthickness=0)
    cv_.pack()
    root.update()

    hwnd = user32.GetAncestor(root.winfo_id(), 2)
    GWL_EXSTYLE = -20
    style = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
    # layered + click-through + no taskbar + never takes focus
    user32.SetWindowLongW(hwnd, GWL_EXSTYLE, style | 0x80000 | 0x20 | 0x80 | 0x08000000)
    # hide the overlay from screen capture so the boxes don't look like movement
    draw_boxes = bool(user32.SetWindowDisplayAffinity(hwnd, 0x11))
    if not draw_boxes:
        print("WARNING: this Windows version can't hide the overlay from capture; "
              "boxes disabled (status text only). Needs Windows 10 2004 or newer.")

    pxy = (PLAYER_POS[0] * W / BASE[0], PLAYER_POS[1] * H / BASE[1])

    def tick():
        if S.quit:
            root.destroy()
            return
        cv_.delete("all")
        with S.lock:
            targets, zones, status = list(S.targets), list(S.zones), S.status
        if S.running and draw_boxes:
            for x, y, w, h in zones:
                cv_.create_rectangle(x, y, x + w, y + h, outline="#ffff00", width=2)
            for x, y, w, h in targets:
                cv_.create_rectangle(x, y, x + w, y + h, outline="#ff2020", width=3)
            cv_.create_oval(pxy[0] - 6, pxy[1] - 6, pxy[0] + 6, pxy[1] + 6, outline="#00ff00", width=2)
        cv_.create_text(W // 2, 130, text=f"AUTO HUNT: {status}", fill="#00ff66",
                        font=("Segoe UI", 14, "bold"))
        root.after(50, tick)

    tick()
    root.mainloop()


# ---------------------------------------------------------------- main
def main():
    if user32 is None:
        sys.exit("This script only runs on Windows.")
    winmm.timeBeginPeriod(1)
    signal.signal(signal.SIGINT, lambda *a: setattr(S, "quit", True))
    print(f"Keys {KEYS} every {CYCLE_TIME / len(KEYS):.3f}s | side button = on/off | Ctrl+C = quit")
    for fn in (key_rotation_thread, label_thread, hunter_thread, toggle_thread):
        threading.Thread(target=fn, daemon=True).start()
    try:
        if SHOW_OVERLAY:
            run_overlay()
        else:
            while not S.quit:
                time.sleep(0.1)
    finally:
        S.quit = True
        S.running = False
        time.sleep(0.1)
        MOVE.release()
        send_key(SCAN_RIGHT, up=True, extended=True)
        send_key(SCAN_LEFT, up=True, extended=True)
        winmm.timeEndPeriod(1)
        print("Quit.")


# Label templates (grayscale PNG, cut from your 1080p recording)
TEMPLATE_DATA = {
    "dragon_s": (
        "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"
    ),
    "dragon_m": (
        "iVBORw0KGgoAAAANSUhEUgAAAJsAAAATCAAAAACi6SDlAAAJ+klEQVRIxxWWd5BX1RXHb33l93u/sqzLwhaXIqMiq0iLKyo2cEBj"
        "YlCIEU2MqDOWIZao0YwlMWIjMcGuEA3YewFxQI0mRkcUBUekuMLCsu3XX3/vttx9f713z7v3e+aUz7nwEiihgiILA8ghQBBIvQD0"
        "C5RAIYiQ5AxmG4jlLrOZlA4GMLS5UErbKQltWM4ppJBTt00PEqvmWANrkEuxiZVQQAlGqUA4yUp9DoCQ4CSCxERAAaCUlFRrj6qB"
        "WCHZL1LFba0ApJJK4aNTxg3DUFxZDQQzo2sIY6z3Qqj3A0AoxZLirPpsZtpCFSI4F4BsxbSwUBJLmEFI/yqNiOsPaUah/BxB7a4S"
        "nHMBidYBBqAMJ6IZCCGpY2RSalCDYDi6E2gZJWEBGrFSSYyJ4IwL/UjSV/ZoNsqhtnZgCrgNxq6yuCx2OGbelwAdrEvpdXYRp2RS"
        "bu2seUan2UpM0IQCHHvuMMmPGZuTadTbB8b8JMPZR8M+CBCxVD3a1pokQqGCxNkWvXlfGGCz1Yo60FCvEzMmEC3kDkOG5FD61QZs"
        "yjfn+iHpw0CMZg0CFyJDp1LKglBHThJf9Y/mUersmhMnj68RvmcnjSxB22ZjSrxvqtZIasjizGs6gsMC852/xwlPCT7/wna1fo2H"
        "6ZIVyd2fepwU5joEfLlHAQGtCEKUSaZ2/69P2JHOQut0S+zq0xIpRTGiE2ZkfOejoVhbqJWeVkv31YgYDaSuGAC/IxwaQg59uCpu"
        "m7kl+Qa1VJESIxtW2fMdJjcX32wJ8cI9i0l2/1YSrziltVDdeW/t4QkM3fn58sX5lPz3Ftn6hLl8fZN374bHc9eevQKD34pOot6v"
        "fZG3fBxYJC4vi3l4waJjkTq06RF5Rv6ND8faqU462/PPdybMDLbwCy47zLJ3ffZgPLG4zfqymBAGEEs9EFYbbsV169XhDjwO4koS"
        "+JE/2Ij7C10XL11AXiy5QeNjPPPyJWONn5f8ej0QZfet5k2f3HDGwTDwfa9a/SPq3tg5WHJ/MFqfHLux2khv7bnwgl9kQTUYiev1"
        "cjUonWBO+sZzG26j3qguyCwoBKWqCAbLXpX3FlvHHLl7uN5oVOtx6QHUBWG9FGvN2G8MIwWtdKSSIEm/PrFOoJNEslaiCTH3mv1w"
        "0JieVSk+pmWksb92zGOGF3p+1VInvvZ8fe/TFtTSQpAbV+3a7FFbtWxpfMD8DI1CYBRFCmQlS/PCQRHiYz6dIkBQdkOce+aSnQpn"
        "ZHow8BvUb/vMadtyOE2DCsaBc+U6ZhclcnG572CpPICkqvTPOrbnGYrpKtUsI5V8P2nGtJdClLsphbsnWhwrRC+sJCPqPjvMvTSv"
        "+1FPWVPb37+8AMM3T5p7c4zxuV2bbQOXyJSrX6vRIPWVBoahO7AIt96zduXqZ28/sNqM4h/Pn9Hzoay3XDc+VDK3Z+Hc7itcWzQt"
        "vitvgE3zZp/9PZHx6aeENWk6b8ycd9xRc+YiCXK9vHvGqu8AOaxtSFMjPzTlBP7IIRrNKo2I5Z1KDkv0m3SggKYiZ+9Xr5x030sD"
        "g2556yxku8unvjztXcTGntOXGKgT53/fAkFBWigxI0QhVWT3X1fe/+Btz6sek+K5u87quKxs+2OOBDIbgr6W0zd/4gJ07HzlDV3F"
        "ZvctHPqh4R/EOEdUNSkc3jV+KhEanImL7bomXhFJTBPHHXCbctBm5h54TsD3bFtq5Sf1vKko4vvnPLQpul4TdGo5scId2WWqdXck"
        "s5IhIUaBuHqZqGrWaXJomqIkLjegGZIacUI2xCePq4OBvIVzCpQVzA85iNqCp8D0U2VurdDjdLfmjCQI84kaCIsqJgomABqKxDBy"
        "miTwLASHDuBbHCS+Cg/NKCJ4J77Azva8XEBIIPDCrhtOZWYI1460JE7etwp5V8kgowTgigF88jKUCz0FQmpAnOLovOMIY/n3/qJd"
        "GbEAMmCksVzJhJlEBHJ7d3eSwG+XcBvCvuLaLo6z9Vu+RaS1sniWtEH4b+0bRWCUJ9yqRQCZEszeA4VpcP4PSu40XPKBUQ2yF63X"
        "YVGhsxUsawGUkx2buMk9Kmsa6UhKbVPKLwB65QgDYyGMjAqAWGXIHN8A0bIHIOAydRJgMcKIhUCS6exDGJpJ/tALd5OUU3DS/BzD"
        "meCI77hqGJO6UrtKO/VgC4iygUrRyOj8gzoZuCkr4uGrWHXMDOF8zNUXDpkjfA5h1s+pgQT50oiblK0RbZAEcCeIoZ6NIJgj6bTZ"
        "UnuqMsDR80eGkLcgIxNrCBMhfV8GlIWhnq8gwg5PBZC9vxqRQYOEacVLcJTqGqWcRp5bqUaNXgJB1ifzDiqbtQ1kEJAsU9mbm5RX"
        "X7++aMPlqbI6XobjUGRd9BwRqUBLNp3lXHe1SDFP3JSB/okNrQWJDVOJRf+6S7Wrqq5sAgwuDWHv/5Y5DfMtIIEw07hQMZSidqKI"
        "MLzdZjuMyZp+KyEYwbadC/3XT0iJnkqKFdf9SY9pERAoBDVMluQdX1W1AcPdvyTfCHJapp+eZ9ugexpnJCvveBH6Ju6o3/rCfwpm"
        "lQ8XGJFHgO0nRhOaE3uw4AlGgHrgzGyBYVsWDMbzpcQMPrgJOTqoNFYiXyjVh1nRTAIOqfBGlkYrrquPXfEslZxmoDd9azDOE9KD"
        "zOTlWmiSWnOCFFOSPbax/biQuTulwgj4fng/4Lk3f2ifINO0EkVWyjJjJqABC42p37Oj4yQ/F6ST9yk0/uwXz10zH5ju1yEQUh9U"
        "vksiIJiIAKyFtm591rLolIULzkQ7gKR3xK/1Lm0vq/IPWZmAtA7X7W7mhdvTXoLzN4afxhe3p4V6WRhS5ABzK2E/IyITnfA2sg8X"
        "OHhIr2ehyLcdfORaO502q5A36/96CmS85g28+frrb16fa16zLZ9pgqWN6U9Xri6gh0d4oRWCLfuXbtL3PAgXv3rOz2gMeGKyDFM8"
        "l2BLNuk7XNdtr2TEkrn1fBfP8s2lkrBdjjp6353AxblrVzw+hV9zXrkwKc25jw9mvUhaZ01HVSvdhwIOMj3zOluh/9hzutz9KPGK"
        "k9GtosZuvxAK/9EFZ/Qc//0A8Y/B21cKHxx/9JSM9/qTZzarJ1A10z4xH7obbzJPRdL2Ajpn4Z27hJHG0AOSA80mH7XKiIXdh24t"
        "Jfbk6S3Ectf9qd1KdEhkYcrfBs1c84177+6FcHz3kVE08OdnpzCQhWzSxBNPPrZnMUp47AdD8sdXpz9MT9VFHAXb2eHgPV1x5tEQ"
        "7OLRVZeuIO+VkuJ4+FTHKyOcHfh47urfdTQtf/uId6oOqG5d+Gv2h7GwHqsakIvqV9QT6ZtU2TnlxnKQNwBjJJ7yzswHtzc868AL"
        "x9+sw1CVwuM8b61oRI1pEzfMXXmAhcG+h456ek4LxIcClDaVdWtF/wfRxLnhW5+zPgAAAABJRU5ErkJggg=="
    ),
    "dragon": (
        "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"
        "BkFZd/0XeZ9PbSpq9Q8AAAAASUVORK5CYII="
    ),
    "snow": (
        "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"
        "SUVORK5CYII="
    ),
    "snow_big": (
        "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"
    ),
}

if __name__ == "__main__":
    main()