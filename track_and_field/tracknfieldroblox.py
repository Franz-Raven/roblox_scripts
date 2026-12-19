import tkinter as tk
import threading
import time
from pynput.keyboard import Controller, Listener, Key

class KeyboardMacroApp:
    def __init__(self, root):
        self.root = root
        self.root.title("W-Hold & Q/E Tapper")
        self.root.geometry("300x250")
        self.root.attributes('-topmost', True)

        self.keyboard = Controller()
        self.running = False
        self.macro_thread = None

        # UI Variables
        self.interval = tk.DoubleVar(value=0.1)  # Default tapping speed (seconds)

        self.setup_ui()
        self.setup_hotkey()

        # Failsafe: Ensures keys are released if you X out of the window
        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)

    def setup_ui(self):
        # Interval Setting
        tk.Label(self.root, text="Q/E Tap Interval (seconds):", font=("Arial", 10, "bold")).pack(pady=(15, 5))
        tk.Entry(self.root, textvariable=self.interval, justify="center").pack()

        # Instructions & Status
        tk.Label(self.root, text="Press F4 to Start / Stop", font=("Arial", 11, "bold"), fg="blue").pack(pady=(25, 5))
        self.status_label = tk.Label(self.root, text="Status: Stopped", font=("Arial", 10), fg="red")
        self.status_label.pack()

    def setup_hotkey(self):
        """Starts a background listener for the F4 key."""
        self.listener = Listener(on_press=self.on_press)
        self.listener.start()

    def on_press(self, key):
        """Toggles the macro state when F4 is pressed."""
        if key == Key.f4:
            if self.running:
                self.stop_macro()
            else:
                self.start_macro()

    def start_macro(self):
        self.running = True
        self.status_label.config(text="Status: Running", fg="green")
        
        # 1. Press and hold 'w' immediately
        self.keyboard.press('w')
        
        # 2. Start the Q/E tapping in a background thread
        self.macro_thread = threading.Thread(target=self.macro_loop)
        self.macro_thread.start()

    def stop_macro(self):
        self.running = False
        self.status_label.config(text="Status: Stopped", fg="red")
        
        # Release 'w' when stopped
        self.keyboard.release('w')

    def macro_loop(self):
        """The main loop that handles the alternating q and e taps."""
        q_next = True
        
        while self.running:
            try:
                interval_val = self.interval.get()
                
                # Tap either q or e
                if q_next:
                    self.keyboard.press('q')
                    self.keyboard.release('q')
                else:
                    self.keyboard.press('e')
                    self.keyboard.release('e')
                
                # Flip the toggle for the next loop
                q_next = not q_next
                
                # Wait before the next tap
                time.sleep(interval_val)
                
            except tk.TclError:
                print("Invalid number format in settings.")
                self.stop_macro()
                break

    def on_closing(self):
        """Failsafe to clean up and release keys when exiting the program."""
        self.running = False
        self.keyboard.release('w')  # Prevents 'w' from getting stuck down
        self.listener.stop()
        self.root.destroy()

if __name__ == "__main__":
    root = tk.Tk()
    app = KeyboardMacroApp(root)
    root.mainloop()