# Roblox Scripts

A collection of Python macros and auto-clickers for various Roblox games.
Each folder is a separate script for one game, plus a `general` folder of
utilities that work anywhere.

> **Windows only.** Most scripts use Windows APIs (`ctypes.windll`) or
> DirectInput key presses, and the screen-detection scripts are calibrated
> for a **1920x1080** display with Roblox fullscreen or maximized.

## Setup

1. Install [Python 3.13](https://www.python.org/downloads/) (3.10+ should also work).
2. Create and activate a virtual environment, then install the packages:

   ```bash
   python -m venv venv
   venv\Scripts\activate
   pip install -r requirements.txt
   ```

3. Run a script from its folder, for example:

   ```bash
   python zday/zday.py
   ```

4. Click into the Roblox window, then use the script's start hotkey.

## Scripts

| Folder | Script | What it does | Controls |
|---|---|---|---|
| `general` | `autoclicker.py` | Auto clicker window with adjustable interval, quick clicks or held clicks | **F8** start / stop |
| `general` | `digncleanclicker.py` | Background auto clicker, no window | **Mouse side button (Back)** start / stop, **F10** quit |
| `general` | `walk.py` | Holds W and alternates A / D while spamming left click | **F8** start / stop, **F10** quit |
| `fishing` | `fish.py` | Auto fishing: casts, watches for the "Click Fast!" bar, reels, repeats | **F8** start / pause, **F7** calibration info, **F10** quit |
| `greedy_grower` | `greedygrower.py` | Seed auto-buyer window: picks rarity tiers and buys matching seeds using image matching | **Start Automating** button |
| `build_a_ring_farm` | `farm_bot.py` | Seed farm window with seed and rarity selection *(work in progress, see below)* | Switch in the window |
| `loot_to_forge` | `ltf.py` | Presses W, D, S, A in a loop to stay active | **Shift + Space** start / stop |
| `pixel_empire` | `pxemp.py` | Window with an auto clicker tab and a movement tab (line, square, diagonal patterns) | **Start** button or **Mouse 4** start / stop, **Mouse 5** close |
| `steal_an_egg` | `auto_treadmill.py` | Treadmill AFK helper: jumps back on every 10:00 and walks back from spawn every 20:30 | **F6** start / pause, **F7** / **F9** toggle timers, **F8** quit |
| `steal_an_egg` | `hunt.py` | Auto hunt: finds moving targets on screen and walks to them, plus ability key rotation | **Mouse side button (Back)** on / off, **Ctrl+C** quit |
| `steal_an_egg` | `numcycler.py` | Presses number keys in rotation, timed to their cooldown | **Mouse side button (Back)** start / stop, **Ctrl+C** quit |
| `steal_an_egg` | `stealanegg.py` | Simpler treadmill helper: Space then A every 10 minutes | **Shift + Space** start / stop |
| `track_and_field` | `tracknfieldroblox.py` | Holds W and taps Q / E | **F4** start / stop |
| `word_hunt` | `wh.py` | Reads a 5x5 letter board with OCR and finds words *(needs extra setup, see below)* | Runs on launch |
| `zday` | `zday.py` | Clicks to train and auto-rebirths when the Rebirth button appears | **F8** start / pause, **F10** quit |

Settings such as click speed, keys and timings are constants near the top of
each script. Edit them there.

## Notes

- **Screen resolution:** `fish.py`, `hunt.py`, `zday.py` and `greedygrower.py`
  find things on screen by position or by matching images. The images and
  coordinates were taken at 1920x1080, so other resolutions may need
  recalibrating.
- **word_hunt** needs [Tesseract OCR](https://github.com/UB-Mannheim/tesseract/wiki)
  installed at `C:\Program Files\Tesseract-OCR\` and a `words.txt` word list
  (one word per line) in the folder you run it from. The word list is not
  included in this repo.
- **build_a_ring_farm** is not finished: the seed detection always reports
  "not found", so it only presses E on a loop for now.
- Use these at your own risk. Automation may be against the rules of some
  Roblox games.
