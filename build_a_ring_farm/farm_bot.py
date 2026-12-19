import customtkinter as ctk
from data import RARITY_ORDER, SEED_DATABASE
from bot_logic import FarmBotLogic

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

class FarmAutomationApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        
        self.logic = FarmBotLogic(self)

        self.title("Ring Farm Automation")
        self.geometry("800x550")

        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(1, weight=1)

        self.sidebar_frame = ctk.CTkFrame(self, width=150, corner_radius=0, fg_color="#09090b")
        self.sidebar_frame.grid(row=0, column=0, sticky="nsew")
        self.sidebar_frame.grid_rowconfigure(5, weight=1)

        self.logo_label = ctk.CTkLabel(self.sidebar_frame, text="Farm Hub", font=ctk.CTkFont(size=20, weight="bold"), text_color="#ffffff")
        self.logo_label.grid(row=0, column=0, padx=20, pady=(20, 30))

        self.btn_main = ctk.CTkButton(self.sidebar_frame, text="Roll Seed", fg_color="#27272a", text_color="#ffffff", hover_color="#3f3f46", corner_radius=6)
        self.btn_main.grid(row=1, column=0, padx=20, pady=10)

        self.btn_shop = ctk.CTkButton(self.sidebar_frame, text="Shop Settings", fg_color="transparent", text_color="#a1a1aa", hover_color="#27272a", corner_radius=6)
        self.btn_shop.grid(row=2, column=0, padx=20, pady=10)

        self.main_frame = ctk.CTkFrame(self, fg_color="#000000")
        self.main_frame.grid(row=0, column=1, sticky="nsew")
        self.main_frame.grid_columnconfigure(0, weight=1)

        self.roll_frame = ctk.CTkFrame(self.main_frame, fg_color="#09090b", corner_radius=8)
        self.roll_frame.grid(row=0, column=0, padx=40, pady=40, sticky="nsew")
        self.roll_frame.grid_columnconfigure(0, weight=1)

        self.roll_label = ctk.CTkLabel(self.roll_frame, text="Roll Seed", font=ctk.CTkFont(size=18, weight="bold"), text_color="#ffffff")
        self.roll_label.grid(row=0, column=0, padx=20, pady=(20, 15), sticky="w")

        dropdown_kwargs = {
            "fg_color": "#18181b",
            "button_color": "#18181b",
            "button_hover_color": "#27272a",
            "text_color": "#ffffff",
            "dropdown_fg_color": "#18181b",
            "dropdown_hover_color": "#27272a",
            "dropdown_text_color": "#ffffff",
            "corner_radius": 6
        }

        self.lbl_target_rarity = ctk.CTkLabel(self.roll_frame, text="Target Rarity to Buy", text_color="#a1a1aa", font=ctk.CTkFont(size=13))
        self.lbl_target_rarity.grid(row=1, column=0, padx=20, pady=(10, 5), sticky="w")
        
        self.drop_rarity = ctk.CTkOptionMenu(
            self.roll_frame, 
            values=RARITY_ORDER,
            command=self.update_seed_dropdown,
            **dropdown_kwargs
        )
        self.drop_rarity.grid(row=2, column=0, padx=20, pady=(0, 15), sticky="ew")

        self.lbl_target_seed = ctk.CTkLabel(self.roll_frame, text="Target Seed to Buy", text_color="#a1a1aa", font=ctk.CTkFont(size=13))
        self.lbl_target_seed.grid(row=3, column=0, padx=20, pady=(10, 5), sticky="w")
        
        self.drop_seed = ctk.CTkOptionMenu(
            self.roll_frame, 
            values=["Any"],
            **dropdown_kwargs
        )
        self.drop_seed.grid(row=4, column=0, padx=20, pady=(0, 20), sticky="ew")

        self.lbl_delay = ctk.CTkLabel(self.roll_frame, text="Roll Delay (Seconds)", text_color="#a1a1aa", font=ctk.CTkFont(size=13))
        self.lbl_delay.grid(row=5, column=0, padx=20, pady=(10, 5), sticky="w")
        
        self.slider_delay = ctk.CTkSlider(
            self.roll_frame, 
            from_=1, to=10, number_of_steps=9, 
            button_color="#ffffff", button_hover_color="#d4d4d8",
            progress_color="#ffffff", fg_color="#27272a"
        )
        self.slider_delay.grid(row=6, column=0, padx=20, pady=(0, 20), sticky="ew")

        self.switch_auto = ctk.CTkSwitch(
            self.roll_frame, 
            text="Auto Roll",
            text_color="#ffffff",
            progress_color="#ffffff",
            button_color="#000000",
            button_hover_color="#27272a",
            command=self.logic.toggle_bot
        )
        self.switch_auto.grid(row=7, column=0, padx=20, pady=(10, 20), sticky="w")

        self.status_label = ctk.CTkLabel(self.roll_frame, text="Status Idle", text_color="#a1a1aa", font=ctk.CTkFont(size=13))
        self.status_label.grid(row=8, column=0, padx=20, pady=(0, 10), sticky="w")

        self.update_seed_dropdown("Any")

    def update_seed_dropdown(self, selected_rarity):
        new_seed_list = ["Any"]
        
        if selected_rarity == "Any":
            for rarity, seeds in SEED_DATABASE.items():
                new_seed_list.extend(seeds)
        else:
            start_index = RARITY_ORDER.index(selected_rarity)
            for i in range(start_index, len(RARITY_ORDER)):
                current_rarity = RARITY_ORDER[i]
                if current_rarity in SEED_DATABASE:
                    new_seed_list.extend(SEED_DATABASE[current_rarity])
        
        self.drop_seed.configure(values=new_seed_list)
        self.drop_seed.set("Any")

if __name__ == "__main__":
    app = FarmAutomationApp()
    app.mainloop()