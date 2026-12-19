import threading
import time
from pynput import mouse, keyboard
from pynput.mouse import Button, Controller
from pynput.keyboard import Key

# --- Configuration ---
CLICK_INTERVAL = 0.1
TOGGLE_BUTTON = Button.x1   # mouse button 3 (scroll-wheel click)
EXIT_KEY = Key.f10

# --- Global Variables ---
clicking = threading.Event()
quitting = threading.Event()
mouse_ctrl = Controller()


def clicker_loop():
    """Background loop that clicks the mouse while active."""
    while not quitting.is_set():
        if clicking.is_set():
            mouse_ctrl.click(Button.left)
            time.sleep(CLICK_INTERVAL)
        else:
            # Short sleep to prevent high CPU usage while idle
            time.sleep(0.01)


def toggle_clicking():
    """Toggles the clicking state and prints the status to the console."""
    if clicking.is_set():
        clicking.clear()
        print("⏸ Auto-clicker: STOPPED (Middle-click to start)")
    else:
        clicking.set()
        print("▶ Auto-clicker: RUNNING (Middle-click to stop)")


def on_click(x, y, button, pressed):
    """Toggle on middle mouse button press (ignores the release)."""
    if quitting.is_set():
        return False
    if button == TOGGLE_BUTTON and pressed:
        toggle_clicking()


def on_press(key):
    """Exit when F10 is pressed."""
    if key == EXIT_KEY:
        clicking.clear()
        quitting.set()
        print("Exiting...")
        return False  # stops the keyboard listener


if __name__ == "__main__":
    print("Auto-clicker initialized in background mode.")
    print("Toggle: [Middle mouse button]")
    print("Exit:   [F10]")

    # Start the clicking thread in the background
    click_thread = threading.Thread(target=clicker_loop, daemon=True)
    click_thread.start()

    # Mouse listener for the toggle, keyboard listener for exit
    mouse_listener = mouse.Listener(on_click=on_click)
    mouse_listener.start()

    try:
        with keyboard.Listener(on_press=on_press) as kb_listener:
            kb_listener.join()
    except KeyboardInterrupt:
        quitting.set()
    finally:
        mouse_listener.stop()
        click_thread.join(timeout=1)
        print("Auto-clicker closed.")