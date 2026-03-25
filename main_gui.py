import sys
import os
import requests
import random
import time
import yfinance as yf
from datetime import datetime, timedelta, timezone
from dotenv import load_dotenv
from PyQt5.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, 
                             QHBoxLayout, QLabel, QTabWidget, QTableWidget, 
                             QTableWidgetItem, QHeaderView, QFrame, QPushButton,
                             QLineEdit, QComboBox, QTextEdit)
from PyQt5.QtCore import Qt, QThread, pyqtSignal, QTimer, QSize
from PyQt5.QtGui import QFont, QColor, QPalette, QLinearGradient, QBrush, QIcon, QPixmap
import pyqtgraph as pg

# Configuration
load_dotenv()
NEWS_API_KEY = os.getenv("NEWS_API_KEY")
FINNHUB_API_KEY = os.getenv("FINNHUB_API_KEY")

# Pure Full Black Theme
COLOR_BG = "#000000"
COLOR_SIDEBAR = "#000000"
COLOR_TEXT = "#FFFFFF"
COLOR_YELLOW = "#f0b90b"
COLOR_GREEN = "#0ecb81"
COLOR_RED = "#f6465d"
COLOR_GRAY = "#848e9c"

class DataWorker(QThread):
    data_received = pyqtSignal(dict)
    
    def __init__(self, pairs):
        super().__init__()
        self.pairs = pairs
        self.running = True
        self.sym_map = {
            "EUR/USD": "EURUSD=X",
            "USD/JPY": "JPY=X",
            "GBP/USD": "GBPUSD=X",
            "AUD/USD": "AUDUSD=X",
            "XAU/USD": "GC=F",
            "NAS100/USD": "NQ=F",
        }

    def run(self):
        # Periodically fetch FX/metal/crypto prices from Yahoo Finance.
        # Target refresh window: roughly every 30–60 seconds for each asset.
        while self.running:
            start_cycle = time.time()
            for display_sym, yf_sym in self.sym_map.items():
                try:
                    ticker = yf.Ticker(yf_sym)
                    price = ticker.fast_info.get("last_price")
                    if price:
                        if yf_sym == "JPY=X":
                            price = 1.0 / price
                        self.data_received.emit(
                            {
                                "symbol": display_sym,
                                "last": price,
                                "time": datetime.now().strftime("%H:%M:%S"),
                            }
                        )
                    time.sleep(0.5)
                except Exception:
                    continue
            elapsed = time.time() - start_cycle
            sleep_for = max(30.0 - elapsed, 5.0)
            time.sleep(sleep_for)

class NewsWorker(QThread):
    """
    Aggregates real financial news from RSS feeds only.
    """

    news_received = pyqtSignal(list)

    def fetch_rss(self, url, source_name):
        """Parse a simple RSS feed into the unified article structure."""
        articles = []
        try:
            resp = requests.get(url, timeout=15)
            if resp.status_code != 200:
                return []
            from xml.etree import ElementTree as ET

            root = ET.fromstring(resp.content)
            # Typical RSS 2.0: <rss><channel><item>...
            channel = root.find("channel")
            if channel is None:
                items = root.findall(".//item")
            else:
                items = channel.findall("item")

            for item in items[:30]:
                title_el = item.find("title")
                link_el = item.find("link")
                date_el = (
                    item.find("pubDate")
                    or item.find("{http://www.w3.org/2005/Atom}updated")
                    or item.find("date")
                )
                title = title_el.text.strip() if title_el is not None and title_el.text else ""
                if not title:
                    continue
                url_val = link_el.text.strip() if link_el is not None and link_el.text else ""
                date_val = date_el.text.strip() if date_el is not None and date_el.text else ""
                articles.append(
                    {
                        "title": title,
                        "source": source_name,
                        "date": date_val,
                        "url": url_val,
                        "asset": None,
                    }
                )
        except Exception:
            return []
        return articles

    def run(self):
        # Refresh cadence for news: every 5 minutes
        feeds = [
            ("https://www.aljazeera.com/xml/rss/all.xml", "Al Jazeera"),
            ("http://rss.cnn.com/rss/edition.rss", "CNN"),
            ("https://feeds.bloomberg.com/markets/news.rss", "Bloomberg"),
            ("https://nitter.net/ForexLive/rss", "X (ForexLive)"),
        ]

        while True:
            all_articles = []
            for url, source_name in feeds:
                all_articles.extend(self.fetch_rss(url, source_name))
            if not all_articles:
                all_articles = [
                    {
                        "title": "Unable to load RSS news. Check network.",
                        "source": "RSS Feed",
                        "date": datetime.now(timezone.utc).isoformat(),
                        "url": "",
                        "asset": None,
                    }
                ]
            self.news_received.emit(all_articles[:100])
            time.sleep(300)


class EconomicCalendarWorker(QThread):
    calendar_received = pyqtSignal(list)

    def run(self):
        # Poll ForexFactory free calendar JSON for upcoming events
        while True:
            try:
                url = "https://nfs.faireconomy.media/ff_calendar_thisweek.json"
                resp = requests.get(url, timeout=15)
                if resp.status_code != 200:
                    raise Exception(f"Free calendar status {resp.status_code}")
                data = resp.json()
                events = []
                if isinstance(data, list):
                    events = data
                elif isinstance(data, dict) and "data" in data:
                    events = data.get("data", [])
                if not isinstance(events, list):
                    events = []
                parsed = []
                for ev in events:
                    if not isinstance(ev, dict):
                        continue
                    title = ev.get("title", "")
                    country = ev.get("country", "")
                    date = ev.get("date", "")
                    # Use fields date/time if present
                    time_str = ev.get("time", "")
                    if not time_str and "T" in date:
                        try:
                            time_str = datetime.fromisoformat(date).strftime("%H:%M")
                        except:
                            time_str = ""
                    impact = ev.get("impact", "")
                    forecast = ev.get("forecast", "")
                    previous = ev.get("previous", "")
                    parsed.append({
                        "time": time_str,
                        "country": country,
                        "event": title,
                        "actual": "",
                        "forecast": forecast,
                        "previous": previous,
                        "impact": impact,
                    })
                if len(parsed) == 0:
                    parsed = [{"time":"--","country":"--","event":"No calendar events this week","actual":"","forecast":"","previous":"","impact":""}]
                self.calendar_received.emit(parsed)
                time.sleep(900)
            except Exception as e:
                self.calendar_received.emit(
                    [{"time":"--","country":"--","event":f"Calendar error: {str(e)}","actual":"","forecast":"","previous":"","impact":""}]
                )
                time.sleep(120)


class EconomicCalendarWidget(QWidget):
    def __init__(self):
        super().__init__()
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout()
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self.table = QTableWidget(0, 7)
        self.table.setHorizontalHeaderLabels(
            ["Time", "Country", "Event", "Actual", "Forecast", "Previous", "Impact"]
        )
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.Stretch)
        for i in range(1, 7):
            if i != 2:
                header.setSectionResizeMode(i, QHeaderView.ResizeToContents)

        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setShowGrid(False)
        self.table.setStyleSheet(
            f"QTableWidget {{ background: {COLOR_BG}; color: {COLOR_TEXT}; border: none; }}"
            "QHeaderView::section { background: #000000; color: #848e9c; padding: 6px; border: 1px solid #222; }"
        )

        layout.addWidget(self.table)
        self.setLayout(layout)

    def update_events(self, events):
        self.table.setRowCount(0)
        if not isinstance(events, list) or len(events) == 0:
            self.table.setRowCount(1)
            item = QTableWidgetItem("No events available. Check FINNHUB_API_KEY and network.")
            item.setForeground(QColor(COLOR_TEXT))
            item.setTextAlignment(Qt.AlignCenter)
            self.table.setItem(0, 0, item)
            for c in range(1, 7):
                self.table.setItem(0, c, QTableWidgetItem(""))
            return

        for ev in events:
            if not isinstance(ev, dict):
                continue
            row = self.table.rowCount()
            self.table.insertRow(row)

            time_str = ev.get("time") or ev.get("releaseTime") or ev.get("date") or ""
            country = ev.get("country") or ev.get("countryName") or ev.get("impact") or ""
            event = ev.get("event") or ev.get("title") or ""
            actual = ev.get("actual", "")
            forecast = ev.get("forecast", "")
            previous = ev.get("previous", "")
            impact = ev.get("impact", "")

            values = [time_str, country, event, str(actual), str(forecast), str(previous), impact]
            for col, val in enumerate(values):
                item = QTableWidgetItem(val if val is not None else "")
                item.setForeground(QColor(COLOR_TEXT))
                if col in (0, 1, 3, 4, 5, 6):
                    item.setTextAlignment(Qt.AlignCenter)
                self.table.setItem(row, col, item)

class OrderBookWidget(QWidget):
    def __init__(self, symbol="EUR/USD"):
        super().__init__()
        self.symbol = symbol
        self.last_price = 0
        self.reference_price = 1.0850
        if "JPY" in symbol: self.reference_price = 151.50
        if "XAU" in symbol: self.reference_price = 2150.00
        if "NAS100" in symbol: self.reference_price = 19500.00
        
        self.config = {
            "EUR/USD": (0.0001, 100, 2000),
            "USD/JPY": (0.01, 100, 2000),
            "GBP/USD": (0.0001, 100, 2200),
            "AUD/USD": (0.0001, 100, 2200),
            "XAU/USD": (0.10, 1, 200),
            "NAS100/USD": (1.0, 1, 100),
        }
        self.asset_cfg = self.config.get(symbol, (0.0001, 10, 100))
        self.init_ui()
        
        self.ui_timer = QTimer()
        self.ui_timer.timeout.connect(self.refresh_ui)
        self.ui_timer.start(1000)

    def init_ui(self):
        layout = QVBoxLayout()
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # 1. Percentage Bar
        self.perc_label = QLabel("50.00% ████████░░░░ 50.00%")
        self.perc_label.setAlignment(Qt.AlignCenter)
        self.perc_label.setStyleSheet(f"color: {COLOR_GRAY}; font-family: 'Consolas'; font-size: 12px; padding: 5px; background: {COLOR_BG};")
        layout.addWidget(self.perc_label)

        # 2. Tables Header
        header_layout = QHBoxLayout()
        header_layout.addWidget(self.create_header_label("Price"), 1)
        header_layout.addWidget(self.create_header_label("Amount"), 1)
        header_layout.addWidget(self.create_header_label("Total"), 1)
        header_layout.addWidget(self.create_header_label("Price"), 1)
        header_layout.addWidget(self.create_header_label("Amount"), 1)
        header_layout.addWidget(self.create_header_label("Total"), 1)
        layout.addLayout(header_layout)

        # 3. Main Tables
        tables_layout = QHBoxLayout()
        self.bids_table = self.create_table(True)
        self.asks_table = self.create_table(False)
        tables_layout.addWidget(self.bids_table)
        tables_layout.addWidget(self.asks_table)
        layout.addLayout(tables_layout)

        # 4. Center Mid Price
        self.mid_price_label = QLabel("---.---")
        self.mid_price_label.setFont(QFont("Inter", 24, QFont.Bold))
        self.mid_price_label.setAlignment(Qt.AlignCenter)
        self.mid_price_label.setStyleSheet(f"color: {COLOR_TEXT}; background: {COLOR_BG}; padding: 10px; border-top: 1px solid #222; border-bottom: 1px solid #222;")
        layout.addWidget(self.mid_price_label)

        self.setLayout(layout)

    def create_header_label(self, text):
        lbl = QLabel(text)
        lbl.setStyleSheet(f"color: {COLOR_GRAY}; font-size: 11px; padding: 5px; text-transform: uppercase; background: {COLOR_BG};")
        lbl.setAlignment(Qt.AlignCenter)
        return lbl

    def create_table(self, is_bid):
        table = QTableWidget(20, 3)
        table.horizontalHeader().setVisible(False)
        table.verticalHeader().setVisible(False)
        table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        table.setEditTriggers(QTableWidget.NoEditTriggers)
        table.setShowGrid(False)
        table.setSelectionMode(QTableWidget.NoSelection)
        table.setStyleSheet(f"background: {COLOR_BG}; border: none;")
        return table

    def update_data(self, data):
        if data['symbol'] != self.symbol: return
        new_price = data['last']
        self.arrow = "↑" if new_price > self.last_price else "↓"
        self.last_price = new_price
        self.reference_price = new_price
        self.mid_price_label.setText(f"{new_price:,.4f} {self.arrow}")
        self.mid_price_label.setStyleSheet(f"color: {COLOR_GREEN if self.arrow == '↑' else COLOR_RED}; background: {COLOR_BG}; padding: 10px;")

    def refresh_ui(self):
        tick, vol_min, vol_max = self.asset_cfg
        fmt = "9.4f" if "JPY" not in self.symbol else "9.2f"
        
        # Simulated Data
        bids = []
        asks = []
        total_bid_vol = 0
        total_ask_vol = 0
        
        for i in range(20):
            # Bids (Descending)
            price_b = self.reference_price - (i * tick) - random.uniform(0, tick*0.5)
            vol_b = random.uniform(vol_min, vol_max)
            total_bid_vol += vol_b
            bids.append((price_b, vol_b, total_bid_vol))
            
            # Asks (Ascending)
            price_a = self.reference_price + (i * tick) + random.uniform(0, tick*0.5)
            vol_a = random.uniform(vol_min, vol_max)
            total_ask_vol += vol_a
            asks.append((price_a, vol_a, total_ask_vol))

        # Fill Tables
        self.fill_table(self.bids_table, bids, COLOR_GREEN, True)
        self.fill_table(self.asks_table, asks, COLOR_RED, False)

        # Update % Bar
        total = total_bid_vol + total_ask_vol
        bp = (total_bid_vol / total) * 100
        ap = 100 - bp
        bar = "█" * int(bp/10) + "░" * int(ap/10)
        self.perc_label.setText(f"{bp:.2f}% {bar} {ap:.2f}%")

    def fill_table(self, table, data, color, is_bid):
        max_total = data[-1][2]
        for i, (p, v, t) in enumerate(data):
            # Price
            if "NAS100" in self.symbol:
                price_txt = f"{p:,.2f}"
            elif "JPY" in self.symbol:
                price_txt = f"{p:,.3f}"
            else:
                price_txt = f"{p:,.4f}"
            item_p = QTableWidgetItem(price_txt)
            item_p.setForeground(QColor(color))
            item_p.setTextAlignment(Qt.AlignLeft | Qt.AlignVCenter)
            
            # Amount
            item_v = QTableWidgetItem(f"{v:,.2f}")
            item_v.setForeground(QColor("#FFFFFF"))
            item_v.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            
            # Total
            item_t = QTableWidgetItem(f"{t:,.2f}")
            item_t.setForeground(QColor("#FFFFFF"))
            item_t.setFont(QFont("Consolas", 10, QFont.Bold))
            item_t.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            
            # Depth Bar (Gradient)
            ratio = t / max_total
            alpha = int(ratio * 100)
            bg_color = QColor(color)
            bg_color.setAlpha(alpha)
            
            table.setItem(i, 0, item_p)
            table.setItem(i, 1, item_v)
            table.setItem(i, 2, item_t)
            
            for col in range(3):
                table.item(i, col).setBackground(QBrush(bg_color))

class CandlestickChartWidget(QWidget):
    def __init__(self):
        super().__init__()
        self.init_ui()
        self.load_candles()

    def init_ui(self):
        self.layout = QVBoxLayout()
        self.layout.setContentsMargins(0, 0, 0, 0)
        self.layout.setSpacing(8)

        self.title = QLabel("Graphique EUR/USD (5m, dernieres 100 chandelles)")
        self.title.setStyleSheet("color: #f0b90b; font-size: 13px; font-weight: bold;")
        self.title.setAlignment(Qt.AlignLeft)
        self.layout.addWidget(self.title)

        self.price_plot = pg.PlotWidget(title="EUR/USD Price")
        self.price_plot.setBackground(COLOR_BG)
        self.price_plot.showGrid(x=True, y=True, alpha=0.3)
        self.price_plot.getAxis('left').setPen(pg.mkPen('#FFFFFF'))
        self.price_plot.getAxis('bottom').setPen(pg.mkPen('#FFFFFF'))
        self.price_plot.getAxis('left').setTextPen(pg.mkPen('#FFFFFF'))
        self.price_plot.getAxis('bottom').setTextPen(pg.mkPen('#FFFFFF'))
        self.price_plot.setLabel('left', 'Price')
        self.price_plot.setLabel('bottom', 'Bars')
        self.layout.addWidget(self.price_plot, 4)

        self.volume_plot = pg.PlotWidget(title="Volume")
        self.volume_plot.setBackground(COLOR_BG)
        self.volume_plot.showGrid(x=True, y=True, alpha=0.3)
        self.volume_plot.getAxis('left').setPen(pg.mkPen('#FFFFFF'))
        self.volume_plot.getAxis('bottom').setPen(pg.mkPen('#FFFFFF'))
        self.volume_plot.getAxis('left').setTextPen(pg.mkPen('#FFFFFF'))
        self.volume_plot.getAxis('bottom').setTextPen(pg.mkPen('#FFFFFF'))
        self.volume_plot.setLabel('left', 'Volume')
        self.volume_plot.setLabel('bottom', 'Bars')
        self.layout.addWidget(self.volume_plot, 1)

        self.setLayout(self.layout)

    def load_candles(self):
        try:
            df = yf.download('EURUSD=X', period='1d', interval='5m', progress=False)
            if df is None or df.empty:
                raise ValueError('No candle data')
            df = df.tail(100)
            df['SMA20'] = df['Close'].rolling(window=20, min_periods=1).mean()
            df.reset_index(inplace=True)

            xs = list(range(len(df)))
            low = df['Low'].values
            high = df['High'].values
            open_p = df['Open'].values
            close_p = df['Close'].values
            sma = df['SMA20'].values
            volume = df['Volume'].values

            self.price_plot.clear()
            self.volume_plot.clear()

            # Draw candlesticks
            for i in xs:
                line = pg.PlotCurveItem([i, i], [low[i], high[i]], pen=pg.mkPen('#FFFFFF'))
                self.price_plot.addItem(line)
                o = open_p[i]
                c = close_p[i]
                top = max(o, c)
                bottom = min(o, c)
                color = '#0ecb81' if c >= o else '#f6465d'
                body = pg.BarGraphItem(x=[i], height=[top - bottom], width=0.6, y0=[bottom], brush=color, pen=pg.mkPen(color))
                self.price_plot.addItem(body)

            # SMA line
            self.price_plot.plot(xs, sma, pen=pg.mkPen('#f0b90b', width=2), name='SMA20')

            # Volume bars
            volume_color = '#5a5a5a'
            self.volume_plot.addItem(pg.BarGraphItem(x=xs, height=volume, width=0.6, brush=volume_color, pen=pg.mkPen(volume_color)))
            self.volume_plot.setXLink(self.price_plot)

        except Exception as e:
            self.price_plot.clear()
            self.volume_plot.clear()
            self.title.setText(f"Erreur chargement graphique: {e}")

class ConverterWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.current_rate = None
        self.fetcher = None
        self._build_ui()
        self._fetch_rate()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._fetch_rate)
        self.timer.start(30000)

    def _build_ui(self):
        outer = QVBoxLayout(self)
        outer.setAlignment(Qt.AlignCenter)
        outer.setContentsMargins(0, 0, 0, 0)
        card = QFrame()
        card.setFixedWidth(560)
        card.setStyleSheet("QFrame { background-color: #111111; border-radius: 16px; border: 1px solid #2a2a2a; }")
        card_layout = QVBoxLayout(card)
        card_layout.setSpacing(16)
        card_layout.setContentsMargins(32, 28, 32, 28)
        self.rate_title = QLabel("Taux de change moyen du marché")
        self.rate_title.setAlignment(Qt.AlignCenter)
        self.rate_title.setStyleSheet("color: #f0b90b; font-size: 12px; border: none;")
        self.rate_display = QLabel("Chargement...")
        self.rate_display.setAlignment(Qt.AlignCenter)
        self.rate_display.setStyleSheet("color: white; font-size: 18px; font-weight: bold; border: none;")
        card_layout.addWidget(self.rate_title)
        card_layout.addWidget(self.rate_display)
        lbl_from = QLabel("Montant")
        lbl_from.setStyleSheet("color: #888; font-size: 12px; border: none;")
        card_layout.addWidget(lbl_from)
        from_row = QHBoxLayout()
        self.amount_input = QLineEdit("1")
        self.amount_input.setStyleSheet("QLineEdit { background: #1a1a1a; color: white; border: 1px solid #333; border-radius: 10px; padding: 14px 16px; font-size: 28px; font-weight: bold; } QLineEdit:focus { border: 1px solid #f0b90b; }")
        self.amount_input.textChanged.connect(self._on_amount_changed)
        self.from_combo = self._make_combo()
        self.from_combo.setCurrentIndex(1)
        self.from_combo.currentIndexChanged.connect(self._on_currency_changed)
        from_row.addWidget(self.amount_input, 3)
        from_row.addWidget(self.from_combo, 2)
        card_layout.addLayout(from_row)
        swap_row = QHBoxLayout()
        swap_btn = QPushButton("⇅")
        swap_btn.setFixedSize(44, 44)
        swap_btn.setStyleSheet("QPushButton { background: #1a1a1a; color: #f0b90b; border: 1px solid #333; border-radius: 22px; font-size: 18px; } QPushButton:hover { background: #f0b90b; color: black; }")
        swap_btn.clicked.connect(self._swap)
        swap_row.addWidget(swap_btn)
        swap_row.addStretch()
        card_layout.addLayout(swap_row)
        lbl_to = QLabel("Vers")
        lbl_to.setStyleSheet("color: #888; font-size: 12px; border: none;")
        card_layout.addWidget(lbl_to)
        to_row = QHBoxLayout()
        self.result_label = QLabel("---")
        self.result_label.setStyleSheet("background: #1a1a1a; color: #f0b90b; border: 1px solid #333; border-radius: 10px; padding: 14px 16px; font-size: 28px; font-weight: bold;")
        self.result_label.setMinimumHeight(62)
        self.to_combo = self._make_combo()
        self.to_combo.setCurrentIndex(0)
        self.to_combo.currentIndexChanged.connect(self._on_currency_changed)
        to_row.addWidget(self.result_label, 3)
        to_row.addWidget(self.to_combo, 2)
        card_layout.addLayout(to_row)
        self.status_label = QLabel("Initialisation...")
        self.status_label.setAlignment(Qt.AlignCenter)
        self.status_label.setStyleSheet("color: #555; font-size: 11px; border: none;")
        card_layout.addWidget(self.status_label)
        outer.addWidget(card)

    def _make_combo(self):
        CURRENCIES = [
            ("USD", "Dollar Américain"),
            ("EUR", "Euro"),
            ("GBP", "Livre Sterling"),
            ("CAD", "Dollar Canadien"),
            ("CHF", "Franc Suisse"),
            ("JPY", "Yen Japonais"),
            ("AUD", "Dollar Australien"),
            ("XAU", "Or"),
            ("BTC", "Bitcoin"),
            ("ETH", "Ethereum"),
        ]
        
        combo = QComboBox()
        combo.setIconSize(QSize(24, 18))
        combo.setFont(QFont("Segoe UI Emoji", 12))
        combo.setStyleSheet("""
            QComboBox { background: #1a1a1a; color: white; border: 1px solid #333; border-radius: 10px; padding: 8px 12px; font-size: 14px; min-height: 44px; } 
            QComboBox:hover { border: 1px solid #f0b90b; } 
            QComboBox QAbstractItemView { background: #1a1a1a; color: white; border: 1px solid #333; selection-background-color: #f0b90b; selection-color: black; }
        """)
        
        FLAGS_FOLDER = os.path.join(os.path.dirname(__file__), "flags")
        
        for code, nom in CURRENCIES:
            icon_path = os.path.join(FLAGS_FOLDER, f"{code}.png")
            if os.path.exists(icon_path):
                combo.addItem(QIcon(icon_path), f" {code}  {nom}", code)
            else:
                emoji = "🪙" if code == "XAU" else ("₿" if code == "BTC" else "⟠")
                combo.addItem(f"{emoji} {code}  {nom}", code)
                
        return combo

    def _get_from_code(self): return self.from_combo.currentData()
    def _get_to_code(self): return self.to_combo.currentData()

    def _on_amount_changed(self): self._calculate()
    def _on_currency_changed(self):
        self.current_rate = None
        self.status_label.setText("Mise à jour...")
        self._fetch_rate()

    def _fetch_rate(self):
        import threading
        def fetch():
            try:
                import yfinance as yf
                from_cur = self._get_from_code()
                to_cur = self._get_to_code()
                if from_cur == to_cur:
                    self.current_rate = 1.0
                    self.rate_display.setText(f"1 {from_cur} = 1.000000 {to_cur}")
                    self.status_label.setText("● LIVE")
                    self._calculate()
                    return
                symbol_map = {
                    "XAU": "GC=F", "BTC": "BTC-USD", "ETH": "ETH-USD"
                }
                def to_usd(cur):
                    if cur == "USD": return 1.0
                    sym = symbol_map.get(cur, f"{cur}=X")
                    if cur in symbol_map:
                        t = yf.Ticker(sym)
                        p = t.fast_info.get("lastPrice") or t.fast_info.get("last_price")
                        return float(p) if p else None
                    else:
                        t = yf.Ticker(f"{cur}USD=X")
                        p = t.fast_info.get("lastPrice") or t.fast_info.get("last_price")
                        return float(p) if p else None
                def from_usd(cur):
                    if cur == "USD": return 1.0
                    sym = symbol_map.get(cur, f"USD{cur}=X")
                    if cur in symbol_map:
                        t = yf.Ticker(sym)
                        p = t.fast_info.get("lastPrice") or t.fast_info.get("last_price")
                        return float(p) if p else None
                    else:
                        t = yf.Ticker(f"USD{cur}=X")
                        p = t.fast_info.get("lastPrice") or t.fast_info.get("last_price")
                        return float(p) if p else None
                r1 = to_usd(from_cur)
                r2 = from_usd(to_cur)
                if r1 and r2:
                    rate = r1 * r2
                    self.current_rate = rate
                    if rate >= 1000: rs = f"{rate:,.2f}"
                    elif rate >= 1: rs = f"{rate:.4f}"
                    else: rs = f"{rate:.6f}"
                    self.rate_display.setText(f"1 {from_cur} = {rs} {to_cur}")
                    self.status_label.setText("● LIVE")
                    self.status_label.setStyleSheet("color: #00c896; font-size: 11px; border: none;")
                    self._calculate()
                else:
                    self.status_label.setText("⚠ Erreur taux")
            except Exception as e:
                self.status_label.setText(f"⚠ {str(e)[:30]}")
        threading.Thread(target=fetch, daemon=True).start()

    def _calculate(self):
        if self.current_rate is None: return
        try:
            txt = self.amount_input.text().replace(",", ".").strip()
            amount = float(txt) if txt else 0.0
            result = amount * self.current_rate
            to_cur = self._get_to_code()
            if to_cur in ("BTC", "ETH"): rs = f"{result:.6f}"
            elif to_cur == "JPY": rs = f"{result:,.0f}"
            else: rs = f"{result:,.2f}"
            self.result_label.setText(rs)
        except: self.result_label.setText("---")

    def _swap(self):
        fi = self.from_combo.currentIndex()
        ti = self.to_combo.currentIndex()
        self.from_combo.blockSignals(True)
        self.to_combo.blockSignals(True)
        self.from_combo.setCurrentIndex(ti)
        self.to_combo.setCurrentIndex(fi)
        self.from_combo.blockSignals(False)
        self.to_combo.blockSignals(False)
        self.current_rate = None
        self._fetch_rate()

    def update_rates(self, data=None): pass


class MarketSessionsMapWidget(QWidget):
    def __init__(self):
        super().__init__()
        self.cards = {}
        self.init_ui()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh_clock)
        self.timer.start(1000)
        self.refresh_clock()

    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(10)

        title = QLabel("🌍 Map Monde • Centres Financiers (UTC-4 New York)")
        title.setStyleSheet("color:#f0b90b; font-size:16px; font-weight:bold;")
        layout.addWidget(title)

        subtitle = QLabel("Sessions affichées: London, New York, Tokyo + horaires d'ouverture/fermeture en UTC-4.")
        subtitle.setStyleSheet("color:#9aa4ad; font-size:11px;")
        layout.addWidget(subtitle)

        map_zone = QLabel(
            "┌──────────────────────────── WORLD MAP (stylisé) ────────────────────────────┐\n"
            "│   [NEW YORK]                [LONDON]                          [TOKYO]       │\n"
            "│        ●                         ●                                ●          │\n"
            "│     Americas                 Europe                             Asia         │\n"
            "└───────────────────────────────────────────────────────────────────────────────┘"
        )
        map_zone.setStyleSheet(
            "background:#050505; color:#d6d6d6; border:1px solid #222; padding:12px; font-family:Consolas; font-size:12px;"
        )
        map_zone.setAlignment(Qt.AlignLeft | Qt.AlignTop)
        layout.addWidget(map_zone)

        cards_row = QHBoxLayout()
        cards_row.setSpacing(10)
        for city, open_t, close_t in [
            ("New York", "08:00", "17:00"),
            ("London", "03:00", "12:00"),
            ("Tokyo", "20:00", "05:00"),
        ]:
            card = QLabel()
            card.setStyleSheet("background:#090909; border:1px solid #1f1f1f; padding:10px; color:#FFFFFF;")
            card.setAlignment(Qt.AlignLeft | Qt.AlignTop)
            self.cards[city] = {"label": card, "open": open_t, "close": close_t}
            cards_row.addWidget(card, 1)
        layout.addLayout(cards_row)

    def is_open(self, now_hhmm, open_t, close_t):
        cur = int(now_hhmm.replace(":", ""))
        opn = int(open_t.replace(":", ""))
        cls = int(close_t.replace(":", ""))
        if opn <= cls:
            return opn <= cur < cls
        return cur >= opn or cur < cls

    def refresh_clock(self):
        now_utc = datetime.now(timezone.utc)
        ny_time = now_utc - timedelta(hours=4)
        hhmm = ny_time.strftime("%H:%M")
        for city, cfg in self.cards.items():
            status_open = self.is_open(hhmm, cfg["open"], cfg["close"])
            status = "🟢 OPEN" if status_open else "🔴 CLOSED"
            color = "#0ecb81" if status_open else "#f6465d"
            cfg["label"].setText(
                f"<b style='font-size:14px'>{city}</b><br>"
                f"Local Ref (UTC-4): <b>{hhmm}</b><br>"
                f"Open: {cfg['open']} UTC-4<br>"
                f"Close: {cfg['close']} UTC-4<br>"
                f"<b style='color:{color}'>{status}</b>"
            )

class FinanceDeskApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("FinanceDesk Pro")
        self.resize(1200, 900)
        self.setStyleSheet(f"background-color: {COLOR_BG}; color: {COLOR_TEXT};")
        
        self.pairs = [
            ("EUR", "USD"),
            ("USD", "JPY"),
            ("GBP", "USD"),
            ("AUD", "USD"),
            ("XAU", "USD"),
            ("NAS100", "USD"),
        ]
        self.init_ui()
        
        self.data_worker = DataWorker(self.pairs)
        self.data_worker.data_received.connect(self.on_data_received)
        self.data_worker.start()
        
        self.news_worker = NewsWorker()
        self.news_worker.news_received.connect(self.on_news)
        self.news_worker.start()

        self.calendar_worker = EconomicCalendarWorker()
        self.calendar_worker.calendar_received.connect(self.on_calendar)
        self.calendar_worker.start()

    def init_ui(self):
        central = QWidget(); self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self.tabs = QTabWidget()
        self.tabs.setContentsMargins(0, 0, 0, 0)
        self.tabs.setStyleSheet("""
            QTabWidget::pane { margin: 0; padding: 0; border: 1px solid #222; background: #000000; }
            QTabBar::tab { background: #000000; color: #848e9c; padding: 10px 24px; border: 1px solid #222; border-bottom: none; margin:0; }
            QTabBar::tab:selected { background: #000000; color: #FFFFFF; border-bottom: 2px solid #f0b90b; }
        """)
        self.tabs.setDocumentMode(True)
        
        self.ob_widgets = {}
        for p in self.pairs:
            sym = f"{p[0]}/{p[1]}"
            w = OrderBookWidget(sym)
            self.tabs.addTab(w, sym)
            self.ob_widgets[sym] = w

        self.global_map_widget = MarketSessionsMapWidget()
        self.tabs.addTab(self.global_map_widget, "Global Map")
            
        # News Feed Tab
        news_tab_widget = QWidget()
        news_tab_layout = QVBoxLayout(news_tab_widget)
        news_tab_layout.setContentsMargins(0, 0, 0, 0)
        news_tab_layout.setSpacing(0)
        
        self.news_header = QLabel("🔴 LIVE NEWS FEED (0)")
        self.news_header.setStyleSheet(f"color: {COLOR_TEXT}; background: #090909; padding: 8px 10px; font-weight: bold; border-bottom: 1px solid #222;")
        self.news_header.setContentsMargins(0, 0, 0, 0)
        self.news_header.setFixedHeight(36)
        news_tab_layout.addWidget(self.news_header)

        self.news_area = QTextEdit()
        self.news_area.setReadOnly(True)
        self.news_area.setContentsMargins(0, 0, 0, 0)
        self.news_area.setStyleSheet(f"background: {COLOR_BG}; color: #FFFFFF; border: none; padding: 0px 6px 6px 6px; margin: 0;")
        self.news_area.setPlaceholderText("Chargement des actualités financières…")
        news_tab_layout.addWidget(self.news_area)

        self.tabs.addTab(news_tab_widget, "News Feed")
        self.conv = ConverterWidget()
        self.tabs.addTab(self.conv, "Universal Converter")

        self.chart = CandlestickChartWidget()
        self.tabs.addTab(self.chart, "Graphique")

        self.calendar_widget = EconomicCalendarWidget()
        self.tabs.addTab(self.calendar_widget, "Economic Calendar")
        
        layout.addWidget(self.tabs)

    def on_data_received(self, data):
        sym = data['symbol']
        if sym in self.ob_widgets: self.ob_widgets[sym].update_data(data)
        self.conv.update_rates(data)

    def on_news(self, news):
        self.news_area.clear()
        
        # Financial keywords for filtering
        keywords = ["FED", "inflation", "interest rate", "gold", "XAU", 
                    "forex", "EUR", "USD", "JPY", "war", "oil", "recession", 
                    "GDP", "CPI", "NFP", "central bank", "ECB", "BOJ", 
                    "tariff", "trade war", "nasdaq", "nas100", "indices"]
        
        # Keywords to exclude
        exclude = ["sport", "people", "disney", "entertainment", "hollywood", "celebrity"]
        
        filtered_news = []
        for n in news:
            title = (n.get("title") or "").strip()
            description = (n.get("description") or "").strip()
            text_to_check = (title + " " + description).upper()
            
            # Check if any keyword matches
            is_financial = any(kw.upper() in text_to_check for kw in keywords)
            # Check if any exclusion keyword matches
            is_excluded = any(ex.upper() in text_to_check for ex in exclude)
            
            if is_financial and not is_excluded:
                filtered_news.append(n)
        
        # Update header with news count
        self.news_header.setText(f"🔴 LIVE NEWS FEED ({len(filtered_news)})")
        
        if not filtered_news:
                self.news_area.append(
                    "<div style='text-align: center; margin-top: 0; padding: 4px;'>"
                    "<b style='color: #848e9c; font-size: 14px;'>Aucune news financière disponible</b>"
                    "</div>"
                )
                return
        for n in filtered_news:
            title = n.get("title") or "Sans titre"
            source = n.get("source") or "Unknown Source"
            description = n.get("description") or ""
            date_raw = n.get("date") or ""
            
            # Format time HH:MM
            time_str = ""
            if date_raw:
                for fmt in [
                    "%Y-%m-%dT%H:%M:%S%z",
                    "%Y-%m-%dT%H:%M:%SZ",
                    "%Y-%m-%d %H:%M:%S",
                    "%a, %d %b %Y %H:%M:%S %Z",
                    "%a, %d %b %Y %H:%M:%S %z",
                    "%a, %d %b %Y %H:%M:%S",
                ]:
                    try:
                        dt = datetime.strptime(date_raw.strip(), fmt)
                        time_str = dt.strftime("%H:%M:%S")
                        break
                    except Exception:
                        continue
                if not time_str:
                    try:
                        if "T" in date_raw:
                            dt = datetime.fromisoformat(date_raw.replace("Z", "+00:00"))
                            time_str = dt.strftime("%H:%M:%S")
                        elif len(date_raw) >= 19 and date_raw[11] == " ":
                            dt = datetime.fromisoformat(date_raw)
                            time_str = dt.strftime("%H:%M:%S")
                    except Exception:
                        time_str = ""

            # Format the news item
            url = n.get("url") or ""
            link_html = (
                f"<a href='{url}' style='color:#4ea1ff;'>Ouvrir la source</a>"
                if url
                else "<span style='color:#666;'>Source indisponible</span>"
            )
            html = f"""
                <div style='margin: 0 0 12px 0; padding: 4px 0;'>
                    <span style='color: #848e9c; font-size: 10px;'>{time_str} • {source}</span><br>
                    <b style='color: #f0b90b; font-size: 13px;'>{title}</b><br>
                    <p style='color: #FFFFFF; font-size: 11px; margin: 4px 0 0 0; line-height: 1.25;'>{description}</p>
                    <p style='margin: 4px 0 0 0; font-size: 11px;'>{link_html}</p>
                    <hr style='border: 1px solid #222; margin: 6px 0 0 0;'>
                </div>
            """
            self.news_area.append(html)

    def on_calendar(self, events):
        print(f"[Calendar] loaded {len(events)} events")
        self.calendar_widget.update_events(events)

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = FinanceDeskApp()
    window.show()
    sys.exit(app.exec_())
