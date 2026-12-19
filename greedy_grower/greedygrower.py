import customtkinter as ctk
import os
import threading
import time
import pyautogui
import pydirectinput
import cv2
import numpy as np
from PIL import ImageGrab

# Images live in the "images" folder next to this script, so it works
# no matter which folder you run it from.
IMAGE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "images")

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

class AutoBuyerApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("Seed Auto-Buyer Dashboard")
        self.geometry("950x600")
        
        self.grid_columnconfigure(1, weight=1) 
        self.grid_rowconfigure(0, weight=1)
        
        self.sidebar_frame = ctk.CTkFrame(self, width=150, corner_radius=0)
        self.sidebar_frame.grid(row=0, column=0, sticky="nsew")
        self.sidebar_frame.grid_rowconfigure(4, weight=1)
        
        self.logo_label = ctk.CTkLabel(self.sidebar_frame, text="AutoGrower\nPro", font=ctk.CTkFont(size=20, weight="bold"))
        self.logo_label.grid(row=0, column=0, padx=20, pady=(30, 10))
        
        self.main_frame = ctk.CTkFrame(self, corner_radius=10, fg_color="transparent")
        self.main_frame.grid(row=0, column=1, padx=20, pady=20, sticky="nsew")
        
        self.banner_frame = ctk.CTkFrame(self.main_frame, fg_color="#1e90ff", corner_radius=10, height=100)
        self.banner_frame.pack(fill="x", pady=(0, 20))
        self.banner_label = ctk.CTkLabel(self.banner_frame, text="Select Target Tiers", font=ctk.CTkFont(size=24, weight="bold"), text_color="white")
        self.banner_label.pack(side="left", padx=20, pady=30)
        
        self.checkbox_frame = ctk.CTkFrame(self.main_frame, fg_color="transparent")
        self.checkbox_frame.pack(fill="both", expand=True)
        
        self.tiers = [
            "Common", "Rare", "Epic", "Legendary", 
            "Mythic", "Celestial", "Secret", "Divine", 
            "Transcendent", "Ancient", "Ethereal", "Godly"
        ]
        self.selected_tiers = {tier: ctk.BooleanVar() for tier in self.tiers}
        
        for idx, tier in enumerate(self.tiers):
            chk = ctk.CTkCheckBox(
                self.checkbox_frame, 
                text=tier, 
                variable=self.selected_tiers[tier], 
                font=ctk.CTkFont(size=14)
            )
            chk.grid(row=idx//2, column=idx%2, padx=30, pady=15, sticky="w")
            
        self.right_frame = ctk.CTkFrame(self, width=250, corner_radius=0, fg_color="#1c1c1c")
        self.right_frame.grid(row=0, column=2, sticky="nsew")
        self.right_frame.grid_rowconfigure(2, weight=1) 
        
        self.slip_label = ctk.CTkLabel(self.right_frame, text="Automation Slip", font=ctk.CTkFont(size=16, weight="bold"))
        self.slip_label.grid(row=0, column=0, padx=20, pady=30)
        
        self.status_label = ctk.CTkLabel(self.right_frame, text="Status: Idle", text_color="gray", font=ctk.CTkFont(size=14))
        self.status_label.grid(row=1, column=0, padx=20, pady=10)
        
        self.btn_automate = ctk.CTkButton(
            self.right_frame, 
            text="Start Automating", 
            command=self.toggle_automation, 
            fg_color="#00a8ff", 
            hover_color="#0097e6",
            font=ctk.CTkFont(size=15, weight="bold"),
            height=40
        )
        self.btn_automate.grid(row=2, column=0, padx=20, pady=30, sticky="s")

        self.is_running = False

    def toggle_automation(self):
        if self.is_running:
            self.is_running = False
            self.btn_automate.configure(text="Start Automating", fg_color="#00a8ff", hover_color="#0097e6")
            self.status_label.configure(text="Status: Idle", text_color="gray")
        else:
            self.is_running = True
            self.btn_automate.configure(text="Stop Automating", fg_color="#e84118", hover_color="#c23616")
            self.status_label.configure(text="Status: Scanning...", text_color="#00a8ff")
            threading.Thread(target=self.automation_loop, daemon=True).start()

    def find_tier_ignoring_background(self, screen_cv, tier_filename):
        template = cv2.imread(os.path.join(IMAGE_DIR, tier_filename), cv2.IMREAD_UNCHANGED)
        
        if template is None:
            print(f"Missing file: {tier_filename}")
            return False

        estimated_scales = [0.25, 0.28, 0.32]
        
        for scale in estimated_scales:
            width = int(template.shape[1] * scale)
            height = int(template.shape[0] * scale)
            
            if width == 0 or height == 0:
                continue
            
            resized_template = cv2.resize(template, (width, height))

            if resized_template.shape[2] == 4:
                template_bgr = resized_template[:, :, :3]
                mask = resized_template[:, :, 3] 
            else:
                template_bgr = resized_template
                mask = None

            result = cv2.matchTemplate(screen_cv, template_bgr, cv2.TM_CCORR_NORMED, mask=mask)
            _, max_val, _, _ = cv2.minMaxLoc(result)

            if max_val >= 0.85:
                return True

        return False

    def automation_loop(self):
        while self.is_running:
            active_tiers = [tier.lower() for tier, var in self.selected_tiers.items() if var.get()]
            
            if not active_tiers:
                self.status_label.configure(text="Status: No Tiers Selected", text_color="#e67e22")
                time.sleep(1)
                continue
            
            try:
                buy_prompt = pyautogui.locateOnScreen(os.path.join(IMAGE_DIR, 'buy_prompt.png'), confidence=0.7)
                
                if buy_prompt is not None:
                    print("FOUND: 'E Buy' prompt! Taking screen capture for tier matching...") 
                    
                    screen_pil = pyautogui.screenshot()
                    screen_cv = cv2.cvtColor(np.array(screen_pil), cv2.COLOR_RGB2BGR)
                    
                    for tier in active_tiers:
                        image_filename = f"{tier}.png" 
                        
                        if self.find_tier_ignoring_background(screen_cv, image_filename):
                            print(f"SUCCESS: Matched colors for {image_filename}! Pressing 'E'.")
                            
                            pydirectinput.press('e')
                            self.status_label.configure(text=f"Bought: {tier.upper()}", text_color="#fbc531")
                            
                            time.sleep(2) 
                            break
                        else:
                            print(f"Could not match colors for {image_filename}.")
                            
            except pyautogui.ImageNotFoundException:
                pass
            except Exception as e:
                print(f"Error: {e}")
                
            time.sleep(0.1)

if __name__ == "__main__":
    app = AutoBuyerApp()
    app.mainloop()