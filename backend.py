import argparse
import json
import random
import threading
import time
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import Dict, List, Optional, Tuple

import requests
import yfinance as yf


@dataclass
class Article:
    title: str
    source: str
    date: str
    url: str
    asset: Optional[str] = None


PRICE_ASSETS: Dict[str, str] = {
    "EUR/USD": "EURUSD=X",
    "EUR/JPY": "EURJPY=X",
    "XAU/USD": "XAUUSD=X",
}

RSS_SOURCES: List[Tuple[str, str]] = [
    ("https://www.aljazeera.com/xml/rss/all.xml", "Al Jazeera"),
    ("https://www.reuters.com/rssFeed/topNews", "Reuters"),
    ("https://finance.yahoo.com/news/rssindex", "Yahoo Finance News"),
]


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _safe_iso_date(s: str) -> str:
    """
    RSS feeds often return pubDate in various formats.
    For now we keep the original string if parsing fails.
    """
    if not s:
        return _utc_now_iso()
    return s


def fetch_prices() -> List[Article]:
    """Retrieve latest prices for key assets via Yahoo Finance."""
    out: List[Article] = []
    for asset, yf_sym in PRICE_ASSETS.items():
        try:
            t = yf.Ticker(yf_sym)
            info = t.fast_info
            last = info.get("last_price")
            if not last:
                continue
            prev = info.get("previous_close") or last
            pct = ((last - prev) / prev * 100.0) if prev else 0.0
            title = f"{asset} {last:,.4f} ({pct:+.2f}%)"
            out.append(
                Article(
                    title=title,
                    source="Yahoo Finance Prices",
                    date=_utc_now_iso(),
                    url="",
                    asset=asset,
                )
            )
        except Exception:
            continue
    return out


def parse_rss(url: str, source_name: str, limit: int = 30) -> List[Article]:
    """Parse a simple RSS feed into a list of uniform articles."""
    from xml.etree import ElementTree as ET

    try:
        resp = requests.get(url, timeout=15)
        if resp.status_code != 200:
            return []
        root = ET.fromstring(resp.content)

        channel = root.find("channel")
        items = channel.findall("item") if channel is not None else root.findall(".//item")

        out: List[Article] = []
        for item in items[:limit]:
            title_el = item.find("title")
            link_el = item.find("link")
            date_el = item.find("pubDate")
            if date_el is None:
                date_el = item.find("date")

            title = title_el.text.strip() if title_el is not None and title_el.text else ""
            if not title:
                continue
            link = link_el.text.strip() if link_el is not None and link_el.text else ""
            date = date_el.text.strip() if date_el is not None and date_el.text else ""

            out.append(
                Article(
                    title=title,
                    source=source_name,
                    date=_safe_iso_date(date),
                    url=link,
                    asset=None,
                )
            )
        return out
    except Exception:
        return []


def simulated_articles(label: str, asset: Optional[str] = None, count: int = 3) -> List[Article]:
    """Fallback simulated articles if a source is unavailable."""
    now = datetime.now(timezone.utc)
    verbs = ["surveille", "impacte", "secoue", "influence", "met sous pression"]
    topics = ["les marchés", "le forex", "l’or", "les taux", "la macro"]

    out: List[Article] = []
    for i in range(count):
        dt = now - timedelta(minutes=7 * i)
        if asset:
            title = f"{asset}: volatilité {random.choice(verbs)} {random.choice(topics)} ({label})"
        else:
            title = f"{label}: point macro — {random.choice(verbs)} {random.choice(topics)}"
        out.append(
            Article(
                title=title,
                source=f"Simulated {label}",
                date=dt.isoformat(),
                url="",
                asset=asset,
            )
        )
    return out


def build_news_payload() -> List[Dict]:
    """
    Merge:
    - Price articles (EUR/USD, EUR/JPY, XAU/USD)
    - RSS news (Al Jazeera, Reuters, Yahoo Finance News)

    Returns a list of dicts with fields:
      title, source, date, url, asset
    """
    articles: List[Article] = []

    prices = fetch_prices()
    if not prices:
        prices = (
            simulated_articles("FX/Metals", "EUR/USD", 1)
            + simulated_articles("FX/Metals", "EUR/JPY", 1)
            + simulated_articles("FX/Metals", "XAU/USD", 1)
        )
    articles.extend(prices)

    for url, name in RSS_SOURCES:
        rss_items = parse_rss(url, name)
        if not rss_items:
            rss_items = simulated_articles(name, None, 3)
        articles.extend(rss_items)

    if not articles:
        articles = simulated_articles("Backend", None, 5)

    return [asdict(a) for a in articles]


class _Cache:
    def __init__(self):
        self.lock = threading.Lock()
        self.data: List[Dict] = []
        self.updated_at: str = ""

    def set(self, payload: List[Dict]):
        with self.lock:
            self.data = payload
            self.updated_at = _utc_now_iso()

    def get(self) -> Dict:
        with self.lock:
            return {"updated_at": self.updated_at, "articles": self.data}


def serve_http(host: str = "127.0.0.1", port: int = 8787):
    """
    Minimal HTTP API:
    - GET /health
    - GET /news -> {"updated_at": "...", "articles": [ ... ]}
    """
    cache = _Cache()

    def refresher():
        # Prices every 45s; news every 150s. We rebuild the full payload every 150s,
        # but keep a quicker warm-up at startup.
        cache.set(build_news_payload())
        while True:
            time.sleep(150)
            cache.set(build_news_payload())

    t = threading.Thread(target=refresher, daemon=True)
    t.start()

    class Handler(BaseHTTPRequestHandler):
        def _json(self, obj, code=200):
            raw = json.dumps(obj, ensure_ascii=False).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self):
            if self.path.startswith("/health"):
                self._json({"ok": True})
                return
            if self.path.startswith("/news"):
                self._json(cache.get())
                return
            self._json({"error": "not found"}, code=404)

        # Silence default logging
        def log_message(self, format, *args):
            return

    server = HTTPServer((host, port), Handler)
    print(f"[backend] Serving on http://{host}:{port}")
    server.serve_forever()


def main():
    parser = argparse.ArgumentParser(description="FinanceDesk Pro backend (prices + RSS news)")
    parser.add_argument("--once", action="store_true", help="Print JSON payload to stdout once")
    parser.add_argument("--serve", action="store_true", help="Run a minimal HTTP API server")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8787)
    args = parser.parse_args()

    if args.serve:
        serve_http(args.host, args.port)
        return

    payload = {"updated_at": _utc_now_iso(), "articles": build_news_payload()}
    print(json.dumps(payload, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

