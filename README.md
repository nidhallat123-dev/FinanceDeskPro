# FinanceDesk Pro v1.0 Stable

FinanceDesk Pro is a realtime terminal-style trading dashboard built with PyQt5.

## Launch
1. Activate Python venv:
   - `cd "C:\Users\Wizards station\.gemini\tmp\system32\FinanceDeskPro"
   - `.venv\Scripts\activate`
2. Start app:
   - `python main_gui.py`

Or run the shortcut:
- `Lancer FinanceDesk Pro.bat`

## Requirements
- Python 3.11+
- see `requirements.txt`

## Features
- Live orderbook simulation for major FX pairs, XAU/USD and NAS100/USD
- Live news aggregation from Al Jazeera, CNN, Bloomberg and X feed mirror
- Universal converter powered by yfinance
- Economic calendar from Finnhub API
- Global market map tab (London/New York/Tokyo) with open/close in UTC-4
- French terminal-style interface

## Notes
- Set `FINNHUB_API_KEY` in `.env` to load economic events
- If calendar is empty, confirm API key and internet connection.

## Create a Desktop Launcher (Windows)
To avoid re-running commands manually:
1. Right-click `Lancer FinanceDesk Pro.bat` and choose **Create shortcut**.
2. Move the shortcut to your desktop.
3. Rename it (example: `FinanceDesk Pro`).
4. Double-click the desktop shortcut to launch the terminal directly.

## Release Notes v1.0 Stable
- Launched FinanceDesk Pro v1.0 stable with full terminal-style UI and 6 tabs.
- Fixed top-slot padding and full-screen tab alignment for maximum data visibility.
- Added robust live price feed with yfinance fallback and sentiment-enhanced news feed.
- Added economic calendar integration with Finnhub API and user-facing fallback message for access issues.
- Added help popup, status updates, and launch script `Lancer FinanceDesk Pro.bat`.
