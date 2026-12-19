import threading
import time
import pyautogui

class FarmBotLogic:
    def __init__(self, ui_app):
        self.ui = ui_app
        self.bot_running = False

    def toggle_bot(self):
        if self.ui.switch_auto.get() == 1:
            self.bot_running = True
            self.ui.status_label.configure(text="Status Running...", text_color="#4ade80")
            threading.Thread(target=self.automation_loop, daemon=True).start()
        else:
            self.bot_running = False
            self.ui.status_label.configure(text="Status Stopping...", text_color="#f87171")

    def automation_loop(self):
        while self.bot_running:
            delay = self.ui.slider_delay.get()
            target = self.ui.drop_seed.get()
            
            print(f"Scanning screen for {target}")
            seed_found = False 
            
            if seed_found:
                print("Target found Executing buy sequence...")
                self.ui.switch_auto.deselect() 
                self.bot_running = False
                self.ui.status_label.configure(text="Status Target Acquired Idle.", text_color="#a1a1aa")
                break
                
            else:
                print("Target not found Pulling lever...")
                pyautogui.press('e') 
            
            time.sleep(delay)
            
        if not self.bot_running:
            self.ui.status_label.configure(text="Status Idle", text_color="#a1a1aa")