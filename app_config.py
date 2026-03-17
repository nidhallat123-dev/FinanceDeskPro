import os
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

import feedparser

# Theme colors
COLOR_BG = "#000000"
COLOR_SIDEBAR = "#000000"
COLOR_TEXT = "#FFFFFF"
COLOR_YELLOW = "#f0b90b"
COLOR_GREEN = "#0ecb81"
COLOR_RED = "#f6465d"
COLOR_GRAY = "#848e9c"

KEYWORD_FILTER = [
    "forex", "gold", "oil", "fed", "war", "inflation",
    "interest rate", "economy", "market", "dollar", "euro", "yen"
]

NEWS_FEEDS = [
    ("Reuters", "https://feeds.reuters.com/reuters/businessNews"),
    ("ForexLive", "https://www.forexlive.com/feed/news"),
    ("MarketWatch", "https://feeds.marketwatch.com/marketwatch/topstories"),
    ("BBC Business", "https://feeds.bbci.co.uk/news/business/rss.xml"),
    ("FXStreet", "https://www.fxstreet.com/rss/news"),
]

NEWS_KEYWORDS = [
    "forex", "gold", "oil", "fed", "war", "inflation",
    "interest rate", "economy", "market", "dollar", "euro", "yen",
    "rate", "bank", "gdp", "cpi", "nfp", "tariff", "crude", "xau", "usd"
]

CURRENCY_ICONS = {
    "USD": "flags/USD.png",
    "EUR": "flags/EUR.png",
    "GBP": "flags/GBP.png",
    "CAD": "flags/CAD.png",
    "CHF": "flags/CHF.png",
    "JPY": "flags/JPY.png",
}

def parse_rss_date(date_str: str):
    if not date_str:
        return datetime.utcnow().replace(tzinfo=None)
    try:
        dt = parsedate_to_datetime(date_str)
        if dt is not None:
            if dt.tzinfo is not None:
                dt = dt.astimezone(timezone.utc).replace(tzinfo=None)
            return dt
    except Exception:
        pass
    try:
        if date_str.endswith("Z"):
            date_str = date_str[:-1] + "+0000"
        for fmt in ["%Y-%m-%dT%H:%M:%S%z", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S"]:
            try:
                dt = datetime.strptime(date_str, fmt)
                if dt.tzinfo is not None:
                    dt = dt.astimezone(timezone.utc).replace(tzinfo=None)
                return dt
            except Exception:
                continue
    except Exception:
        pass
    return datetime.utcnow().replace(tzinfo=None)
