import os
import time
import feedparser
import requests
import yfinance as yf
from datetime import datetime, timedelta, timezone
from PyQt5.QtCore import QThread, pyqtSignal
from dotenv import load_dotenv
from app_config import NEWS_FEEDS, NEWS_KEYWORDS, parse_rss_date

load_dotenv()
FINNHUB_API_KEY = os.getenv("FINNHUB_API_KEY")


class DataWorker(QThread):
    data_received = pyqtSignal(dict)

    def __init__(self, pairs):
        super().__init__()
        self.pairs = pairs
        self.running = True
        self.sym_map = {
            "EUR/USD": "EURUSD=X",
            "EUR/JPY": "EURJPY=X",
            "XAU/USD": "XAUUSD=X",
            "GBP/USD": "GBPUSD=X",
            "CAD/USD": "CADUSD=X",
            "CHF/USD": "CHFUSD=X",
            "BTC/USD": "BTC-USD",
            "ETH/USD": "ETH-USD",
        }

    def run(self):
        while self.running:
            start_cycle = time.time()
            for display_sym, yf_sym in self.sym_map.items():
                try:
                    ticker = yf.Ticker(yf_sym)
                    price = ticker.fast_info.get("last_price")
                    if price is None:
                        price = ticker.fast_info.get("lastPrice")
                    if price is not None:
                        if yf_sym == "JPY=X":
                            price = 1.0 / price
                        self.data_received.emit({
                            "symbol": display_sym,
                            "last": price,
                            "time": datetime.now().strftime("%H:%M:%S"),
                        })
                except Exception:
                    pass
                time.sleep(0.4)
            elapsed = time.time() - start_cycle
            time.sleep(max(25.0 - elapsed, 5.0))


class NewsWorker(QThread):
    news_ready = pyqtSignal(list)

    def run(self):
        while True:
            articles = []
            for source, url in NEWS_FEEDS:
                try:
                    feed = feedparser.parse(url)
                    for entry in feed.entries[:30]:
                        title = entry.get("title", "")
                        if not title:
                            continue
                        if not any(k in title.lower() for k in NEWS_KEYWORDS):
                            continue
                        published = entry.get("published", "") or entry.get("updated", "")
                        published_dt = parse_rss_date(published)
                        articles.append({
                            "title": title,
                            "description": entry.get("summary", ""),
                            "source": source,
                            "publishedAt": published_dt.strftime("%Y-%m-%dT%H:%M:%SZ"),
                            "published_dt": published_dt,
                            "url": entry.get("link", ""),
                        })
                except Exception:
                    pass
            articles.sort(key=lambda x: x.get("published_dt", datetime.utcnow()), reverse=True)
            self.news_ready.emit(articles[:120])
            time.sleep(45)


class EconomicCalendarWorker(QThread):
    calendar_received = pyqtSignal(list)

    def run(self):
        while True:
            try:
                if not FINNHUB_API_KEY:
                    time.sleep(600)
                    continue
                today = datetime.now(timezone.utc).date()
                to_date = today + timedelta(days=7)
                url = (
                    "https://finnhub.io/api/v1/calendar/economic"
                    f"?from={today.isoformat()}&to={to_date.isoformat()}&token={FINNHUB_API_KEY}"
                )
                resp = requests.get(url, timeout=12)
                data = resp.json()
                events = data.get("economicCalendar", []) or data.get("calendar", [])
                self.calendar_received.emit(sorted(events, key=lambda x: x.get("time", ""))[:120])
            except Exception:
                pass
            time.sleep(600)
