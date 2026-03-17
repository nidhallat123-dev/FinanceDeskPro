import tkinter as tk
import customtkinter as ctk
import os
import random
import requests
import threading
import time
from dotenv import load_dotenv

# Configuration de l'apparence
ctk.set_appearance_mode("Dark")
ctk.set_default_color_theme("blue")

# Chargement API
load_dotenv()
API_KEY = os.getenv("ALPHA_VANTAGE_API_KEY")
BASE_URL = "https://www.alphavantage.co/query"

class OrderBookApp(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("Finance Desk Pro - Professional Order Book")
        self.geometry("900x650")
        self.configure(fg_color="#0b0e11") # Fond Binance profond

        # Symboles
        self.pairs = [("XAU", "USD"), ("EUR", "USD"), ("EUR", "JPY")]
        self.current_pair = self.pairs[0]
        self.data_store = {f"{p[0]}{p[1]}": {"bid": 0, "ask": 0, "last": 0} for p in self.pairs}

        self.setup_ui()
        
        # Lancement du thread de mise à jour des données
        self.update_thread = threading.Thread(target=self.fetch_data_loop, daemon=True)
        self.update_thread.start()

    def setup_ui(self):
        # Header
        self.header = ctk.CTkFrame(self, fg_color="#1e2329", height=60, corner_radius=0)
        self.header.pack(fill="x", side="top")
        
        self.title_label = ctk.CTkLabel(self.header, text="FINANCE DESK PRO", font=("Inter", 22, "bold"), text_color="#f0b90b") # Jaune Binance
        self.title_label.pack(side="left", padx=20, pady=10)

        # Onglets des paires
        self.tab_frame = ctk.CTkFrame(self, fg_color="#0b0e11", height=40)
        self.tab_frame.pack(fill="x")

        self.tabs = {}
        for pair in self.pairs:
            pair_name = f"{pair[0]}/{pair[1]}"
            btn = ctk.CTkButton(self.tab_frame, text=pair_name, width=120, height=35, 
                               fg_color="#1e2329", hover_color="#2b3139",
                               command=lambda p=pair: self.switch_pair(p))
            btn.pack(side="left", padx=5, pady=5)
            self.tabs[pair_name] = btn

        # Main Order Book Container
        self.main_container = ctk.CTkFrame(self, fg_color="transparent")
        self.main_container.pack(expand=True, fill="both", padx=10, pady=10)

        # Labels de colonnes (Headers)
        self.labels_frame = ctk.CTkFrame(self.main_container, fg_color="transparent")
        self.labels_frame.pack(fill="x")
        
        # Colonne gauche (Bids)
        ctk.CTkLabel(self.labels_frame, text="COUNT", width=100, text_color="#707a8a").grid(row=0, column=0)
        ctk.CTkLabel(self.labels_frame, text="AMOUNT", width=120, text_color="#707a8a").grid(row=0, column=1)
        ctk.CTkLabel(self.labels_frame, text="TOTAL", width=120, text_color="#707a8a").grid(row=0, column=2)
        ctk.CTkLabel(self.labels_frame, text="BID PRICE", width=120, text_color="#0ecb81").grid(row=0, column=3)

        # Colonne droite (Asks)
        ctk.CTkLabel(self.labels_frame, text="ASK PRICE", width=120, text_color="#f6465d").grid(row=0, column=4)
        ctk.CTkLabel(self.labels_frame, text="TOTAL", width=120, text_color="#707a8a").grid(row=0, column=5)
        ctk.CTkLabel(self.labels_frame, text="AMOUNT", width=120, text_color="#707a8a").grid(row=0, column=6)
        ctk.CTkLabel(self.labels_frame, text="COUNT", width=100, text_color="#707a8a").grid(row=0, column=7)

        # Tableaux de données
        self.book_frame = ctk.CTkFrame(self.main_container, fg_color="transparent")
        self.book_frame.pack(expand=True, fill="both")

        self.bids_rows = []
        self.asks_rows = []

        for i in range(15): # 15 niveaux de profondeur
            # Bids (Vert)
            bid_cols = []
            for j in range(4):
                lbl = ctk.CTkLabel(self.book_frame, text="---", width=100 if j==0 else 120, 
                                  text_color="#0ecb81" if j==3 else "white", font=("Courier", 13))
                lbl.grid(row=i, column=j, pady=1)
                bid_cols.append(lbl)
            self.bids_rows.append(bid_cols)

            # Asks (Rouge)
            ask_cols = []
            for j in range(4):
                lbl = ctk.CTkLabel(self.book_frame, text="---", width=120 if j<3 else 100,
                                  text_color="#f6465d" if j==0 else "white", font=("Courier", 13))
                lbl.grid(row=i, column=j+4, pady=1)
                ask_cols.append(lbl)
            self.asks_rows.append(ask_cols)

        # Status Bar
        self.status = ctk.CTkLabel(self, text="Status: Initializing...", font=("Inter", 12), text_color="gray")
        self.status.pack(side="bottom", pady=5)

    def switch_pair(self, pair):
        self.current_pair = pair
        self.status.configure(text=f"Switched to {pair[0]}/{pair[1]}. Waiting for update...")

    def fetch_data_loop(self):
        while True:
            for pair in self.pairs:
                self.update_price_data(pair)
                # On alterne entre les paires pour ne pas saturer l'API
                time.sleep(12) 

    def update_price_data(self, pair):
        symbol = f"{pair[0]}{pair[1]}"
        params = {
            "function": "CURRENCY_EXCHANGE_RATE",
            "from_currency": pair[0],
            "to_currency": pair[1],
            "apikey": API_KEY
        }
        
        try:
            response = requests.get(BASE_URL, params=params)
            data = response.json()
            
            if "Realtime Currency Exchange Rate" in data:
                rate_info = data["Realtime Currency Exchange Rate"]
                price = float(rate_info["5. Exchange Rate"])
                self.data_store[symbol]["last"] = price
                self.data_store[symbol]["bid"] = float(rate_info.get("8. Bid Price", price * 0.9999))
                self.data_store[symbol]["ask"] = float(rate_info.get("9. Ask Price", price * 1.0001))
                
                # Mise à jour immédiate si c'est la paire affichée
                if self.current_pair == pair:
                    self.refresh_ui()
                
                self.after(0, lambda: self.status.configure(text=f"Updated: {symbol} at {price}", text_color="white"))
            elif "Note" in data:
                self.after(0, lambda: self.status.configure(text="API Limit Reached. Waiting...", text_color="orange"))
        except Exception as e:
            self.after(0, lambda: self.status.configure(text=f"Error: {str(e)}", text_color="red"))

    def refresh_ui(self):
        pair_key = f"{self.current_pair[0]}{self.current_pair[1]}"
        base_price = self.data_store[pair_key]["last"]
        if base_price == 0: return

        fmt = "9.2f" if "XAU" in pair_key else ("9.3f" if "JPY" in pair_key else "9.5f")
        
        # Simulation de carnet d'ordres réaliste (Binance style)
        total_bid = 0
        total_ask = 0
        
        for i in range(15):
            # BIDS (Achat)
            spread_offset = (i + 1) * (0.01 if "XAU" in pair_key else 0.00005)
            bid_price = self.data_store[pair_key]["bid"] - spread_offset
            amount = random.uniform(0.1, 5.0) if "XAU" in pair_key else random.uniform(1000, 50000)
            count = random.randint(1, 10)
            total_bid += amount
            
            # Mise à jour GUI (Bids)
            self.bids_rows[i][0].configure(text=str(count))
            self.bids_rows[i][1].configure(text=f"{amount:,.2f}")
            self.bids_rows[i][2].configure(text=f"{total_bid:,.2f}")
            self.bids_rows[i][3].configure(text=f"{bid_price:{fmt}}")

            # ASKS (Vente)
            ask_price = self.data_store[pair_key]["ask"] + spread_offset
            amount_ask = random.uniform(0.1, 5.0) if "XAU" in pair_key else random.uniform(1000, 50000)
            count_ask = random.randint(1, 10)
            total_ask += amount_ask

            # Mise à jour GUI (Asks)
            self.asks_rows[i][0].configure(text=f"{ask_price:{fmt}}")
            self.asks_rows[i][1].configure(text=f"{total_ask:,.2f}")
            self.asks_rows[i][2].configure(text=f"{amount_ask:,.2f}")
            self.asks_rows[i][3].configure(text=str(count_ask))

if __name__ == "__main__":
    app = OrderBookApp()
    app.mainloop()
