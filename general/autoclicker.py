import tkinter as tk
import threading
import time
from pynput.mouse import Button, Controller
from pynput.keyboard import Listener, Key

class AutoClickerApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Python Auto Clicker")
        self.root.geometry("300x350")
        self.root.attributes('-topmost', True)

        self.mouse = Controller()
        self.clicking = False
        self.click_thread = None

        # UI Variables
        self.interval = tk.DoubleVar(value=1.0)
        self.click_type = tk.StringVar(value="quick")
        self.hold_duration = tk.DoubleVar(value=0.5)

        self.setup_ui()
        self.setup_hotkey()

    def setup_ui(self):
        # Interval Setting
        tk.Label(self.root, text="Click Interval (seconds):", font=("Arial", 10, "bold")).pack(pady=(15, 5))
        tk.Entry(self.root, textvariable=self.interval, justify="center").pack()

        # Click Type Setting
        tk.Label(self.root, text="Click Type:", font=("Arial", 10, "bold")).pack(pady=(15, 5))
        tk.Radiobutton(self.root, text="Quick Release", variable=self.click_type, value="quick", command=self.toggle_hold_entry).pack()
        tk.Radiobutton(self.root, text="Hold Click", variable=self.click_type, value="hold", command=self.toggle_hold_entry).pack()

        # Hold Duration Setting
        self.hold_label = tk.Label(self.root, text="Hold Duration (seconds):")
        self.hold_label.pack(pady=(15, 5))
        self.hold_entry = tk.Entry(self.root, textvariable=self.hold_duration, justify="center")
        self.hold_entry.pack()
        
        # Initialize the correct state for the hold entry box
        self.toggle_hold_entry()

        # Instructions & Status
        tk.Label(self.root, text="Press F8 to Start / Stop", font=("Arial", 11, "bold"), fg="blue").pack(pady=(20, 5))
        self.status_label = tk.Label(self.root, text="Status: Stopped", font=("Arial", 10), fg="red")
        self.status_label.pack()

    def toggle_hold_entry(self):
        """Enables or disables the hold duration input based on the radio button."""
        if self.click_type.get() == "hold":
            self.hold_entry.config(state="normal")
            self.hold_label.config(fg="black")
        else:
            self.hold_entry.config(state="disabled")
            self.hold_label.config(fg="gray")

    def setup_hotkey(self):
        """Starts a background listener for the F8 key."""
        self.listener = Listener(on_press=self.on_press)
        self.listener.start()

    def on_press(self, key):
        """Toggles the clicking state when F8 is pressed."""
        if key == Key.f8:
            if self.clicking:
                self.stop_clicking()
            else:
                self.start_clicking()

    def start_clicking(self):
        self.clicking = True
        self.status_label.config(text="Status: Running", fg="green")
        
        self.click_thread = threading.Thread(target=self.clicker_loop)
        self.click_thread.start()

    def stop_clicking(self):
        self.clicking = False
        self.status_label.config(text="Status: Stopped", fg="red")

    def clicker_loop(self):
        """The main loop that handles the automated mouse actions."""
        while self.clicking:
            try:
                interval_val = self.interval.get()
                
                if self.click_type.get() == "quick":
                    self.mouse.click(Button.left)
                    time.sleep(interval_val)
                    
                elif self.click_type.get() == "hold":
                    hold_val = self.hold_duration.get()
                    self.mouse.press(Button.left)
                    time.sleep(hold_val)
                    self.mouse.release(Button.left)
                    time.sleep(interval_val)
                    
            except tk.TclError:
                print("Invalid number format in settings.")
                self.stop_clicking()
                break

if __name__ == "__main__":
    root = tk.Tk()
    app = AutoClickerApp(root)
    root.mainloop()