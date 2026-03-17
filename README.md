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
- Live FX/metal/crypto orderbook simulation
- Reuters/MarketWatch/BBC news aggregation with live filtering
- Universal converter powered by yfinance
- Economic calendar from Finnhub API
- French terminal-style interface

## Notes
- Set `FINNHUB_API_KEY` in `.env` to load economic events
- If calendar is empty, confirm API key and internet connection.

## Release Notes v1.0 Stable
- Launched FinanceDesk Pro v1.0 stable with full terminal-style UI and 6 tabs.
- Fixed top-slot padding and full-screen tab alignment for maximum data visibility.
- Added robust live price feed with yfinance fallback and sentiment-enhanced news feed.
- Added economic calendar integration with Finnhub API and user-facing fallback message for access issues.
- Added help popup, status updates, and launch script `Lancer FinanceDesk Pro.bat`.
