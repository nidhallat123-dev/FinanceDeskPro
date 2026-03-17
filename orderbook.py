import time
import os
import requests
from dotenv import load_dotenv
from colorama import Fore, Style, init

# Configuration
load_dotenv()
API_KEY = os.getenv("ALPHA_VANTAGE_API_KEY")
BASE_URL = "https://www.alphavantage.co/query"

# Initialisation de colorama
init(autoreset=True)

class AlphaVantageTrader:
    def __init__(self, api_key):
        self.api_key = api_key

    def get_forex_rate(self, from_symbol, to_symbol):
        params = {
            "function": "CURRENCY_EXCHANGE_RATE",
            "from_currency": from_symbol,
            "to_currency": to_symbol,
            "apikey": self.api_key
        }
        
        try:
            response = requests.get(BASE_URL, params=params)
            data = response.json()
            
            if "Realtime Currency Exchange Rate" in data:
                rate_data = data["Realtime Currency Exchange Rate"]
                mid_price = float(rate_data["5. Exchange Rate"])
                bid = float(rate_data.get("8. Bid Price", mid_price))
                ask = float(rate_data.get("9. Ask Price", mid_price))
                
                if bid == ask:
                    # Simulation de spread réaliste
                    spread_factor = 0.00015
                    if from_symbol == "XAU": spread_factor = 0.50
                    elif to_symbol == "JPY": spread_factor = 0.02
                    
                    bid = mid_price - (spread_factor / 2)
                    ask = mid_price + (spread_factor / 2)
                
                return {
                    "symbol": f"{from_symbol}{to_symbol}",
                    "bid": bid,
                    "ask": ask,
                    "spread": ask - bid,
                    "last_refreshed": rate_data.get("6. Last Refreshed", "N/A")
                }
            elif "Note" in data:
                return "API_LIMIT"
            elif "Error Message" in data:
                return f"API_ERROR: Invalid Symbol {from_symbol}"
            else:
                return "UNKNOWN_RESPONSE"
        except Exception as e:
            return f"SYSTEM_ERROR: {str(e)}"

def display_orderbook():
    trader = AlphaVantageTrader(API_KEY)
    # On garde XAU pour l'instant, mais on gère l'erreur d'affichage
    symbols = [("XAU", "USD"), ("EUR", "USD"), ("EUR", "JPY")]
    
    masked_key = f"{API_KEY[:4]}...{API_KEY[-4:]}" if API_KEY else "Non définie"
    
    print(f"{Fore.CYAN}{'='*65}")
    print(f"{Fore.CYAN}    FINANCE DESK PRO - ALPHA VANTAGE REAL-TIME FEED")
    print(f"{Fore.WHITE}    API KEY: {masked_key}")
    print(f"{Fore.CYAN}{'='*65}")
    
    try:
        while True:
            # On n'efface pas l'écran pour voir les logs d'erreurs éventuels au début
            print(f"\n{Fore.YELLOW}Symbol    | Bid       | Ask       | Spread    | Last Update")
            print("-" * 65)
            
            for from_sym, to_sym in symbols:
                data = trader.get_forex_rate(from_sym, to_sym)
                
                if data == "API_LIMIT":
                    print(f"{Fore.RED}Limite API atteinte. Attente 15s...")
                    time.sleep(15)
                    continue
                
                if isinstance(data, dict):
                    symbol = data['symbol']
                    # Sécurisation du formatage
                    if "XAU" in symbol: fmt = "9.2f"
                    elif "JPY" in symbol: fmt = "9.3f"
                    else: fmt = "9.5f"
                    
                    print(f"{Fore.WHITE}{symbol: <9} | "
                          f"{Fore.GREEN}{data['bid']: >{fmt}} | "
                          f"{Fore.RED}{data['ask']: >{fmt}} | "
                          f"{Fore.YELLOW}{data['spread']: >9.5f} | "
                          f"{Fore.BLUE}{data['last_refreshed'].split()[-1] if ' ' in data['last_refreshed'] else data['last_refreshed']}")
                else:
                    print(f"{Fore.RED}{from_sym}{to_sym: <6} | ERREUR: {data}")
                
                time.sleep(2) # Respect des limites API
            
            print(f"\n{Fore.WHITE}Cycle terminé. Prochain rafraîchissement dans 20s...")
            time.sleep(20)
            
    except KeyboardInterrupt:
        print(f"\n{Fore.CYAN}Fermeture du Finance Desk Pro...")

if __name__ == "__main__":
    display_orderbook()
