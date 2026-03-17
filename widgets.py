import random
import webbrowser
import yfinance as yf
from datetime import datetime, timezone
from textblob import TextBlob
from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QTableWidget, QTableWidgetItem,
                             QHeaderView, QFrame, QPushButton, QLineEdit, QComboBox, QTextEdit, QSplitter)
from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtGui import QFont, QColor, QBrush, QIcon
from app_config import COLOR_BG, COLOR_TEXT, COLOR_YELLOW, COLOR_GREEN, COLOR_RED, COLOR_GRAY, KEYWORD_FILTER, CURRENCY_ICONS
from app_config import parse_rss_date


class EconomicCalendarWidget(QWidget):
    def __init__(self):
        super().__init__()
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout()
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self.table = QTableWidget(0, 7)
        self.table.setHorizontalHeaderLabels([
            "Heure", "Pays", "Événement", "Actuel", "Prévision", "Précédent", "Impact"
        ])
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
        for ev in events:
            row = self.table.rowCount()
            self.table.insertRow(row)
            time_str = ev.get("time") or ev.get("releaseTime") or ""
            country = ev.get("country", "")
            event = ev.get("event", "")
            actual = ev.get("actual", "")
            forecast = ev.get("forecast", "")
            previous = ev.get("previous", "")
            impact = ev.get("impact", "")
            for col, val in enumerate([time_str, country, event, str(actual), str(forecast), str(previous), impact]):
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
        if "JPY" in symbol:
            self.reference_price = 162.50
        if "XAU" in symbol:
            self.reference_price = 2150.00

        self.config = {
            "EUR/USD": (0.0001, 100, 2000),
            "EUR/JPY": (0.01, 100, 2000),
            "XAU/USD": (0.10, 1, 200),
        }
        self.asset_cfg = self.config.get(symbol, (0.0001, 10, 100))
        self.sentiment = 0  # -1 to 1
        self.price_history = []  # for sparklines
        self.flash_timer = QTimer(self)
        self.flash_timer.timeout.connect(self.end_flash)
        self.init_ui()

        self.ui_timer = QTimer()
        self.ui_timer.timeout.connect(self.refresh_ui)
        self.ui_timer.start(1000)

    def init_ui(self):
        layout = QVBoxLayout()
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self.perc_label = QLabel("50.00% ████████░░░░ 50.00%")
        self.perc_label.setAlignment(Qt.AlignCenter)
        self.perc_label.setStyleSheet(f"color: {COLOR_GRAY}; font-family: 'Consolas'; font-size: 12px; padding: 5px; background: {COLOR_BG};")
        layout.addWidget(self.perc_label)

        self.sentiment_label = QLabel("Sentiment: NEUTRE")
        self.sentiment_label.setAlignment(Qt.AlignCenter)
        self.sentiment_label.setStyleSheet(f"color: {COLOR_YELLOW}; font-family: 'Consolas'; font-size: 11px; padding: 2px; background: {COLOR_BG};")
        layout.addWidget(self.sentiment_label)

        header_layout = QHBoxLayout()
        for txt in ["PRIX", "SPARK", "TAILLE", "TOTAL (ACHAT)", "PRIX", "SPARK", "TAILLE", "TOTAL (VENTE)"]:
            lbl = QLabel(txt)
            lbl.setStyleSheet(f"color: {COLOR_GRAY}; font-size: 11px; padding: 5px; text-transform: uppercase; background: {COLOR_BG};")
            lbl.setAlignment(Qt.AlignCenter)
            header_layout.addWidget(lbl)
        layout.addLayout(header_layout)

        tables_layout = QHBoxLayout()
        self.bids_table = self.create_table(True)
        self.asks_table = self.create_table(False)
        tables_layout.addWidget(self.bids_table)
        tables_layout.addWidget(self.asks_table)
        layout.addLayout(tables_layout)

        mid_info_layout = QVBoxLayout()
        market_lbl = QLabel("PRIX DU MARCHÉ")
        market_lbl.setAlignment(Qt.AlignCenter)
        market_lbl.setStyleSheet(f"color: {COLOR_GRAY}; font-size: 10px; background: {COLOR_BG};")
        mid_info_layout.addWidget(market_lbl)

        self.mid_price_label = QLabel("---.---")
        self.mid_price_label.setFont(QFont("Inter", 24, QFont.Bold))
        self.mid_price_label.setAlignment(Qt.AlignCenter)
        self.mid_price_label.setStyleSheet(f"color: {COLOR_TEXT}; background: {COLOR_BG}; padding: 5px;")
        mid_info_layout.addWidget(self.mid_price_label)

        self.spread_label = QLabel("Écart: 0.0000")
        self.spread_label.setAlignment(Qt.AlignCenter)
        self.spread_label.setStyleSheet(f"color: {COLOR_GRAY}; font-size: 11px; background: {COLOR_BG}; padding-bottom: 10px;")
        mid_info_layout.addWidget(self.spread_label)

        mid_container = QWidget()
        mid_container.setStyleSheet(f"background: {COLOR_BG}; border-top: 1px solid #222; border-bottom: 1px solid #222;")
        mid_container.setLayout(mid_info_layout)
        layout.addWidget(mid_container)
        self.setLayout(layout)

    def create_table(self, is_bid):
        table = QTableWidget(20, 4)
        table.horizontalHeader().setVisible(False)
        table.verticalHeader().setVisible(False)
        table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        table.setEditTriggers(QTableWidget.NoEditTriggers)
        table.setShowGrid(False)
        table.setSelectionMode(QTableWidget.NoSelection)
        table.setStyleSheet(f"background: {COLOR_BG}; border: none;")
        return table

    def update_data(self, data):
        if data.get('symbol') != self.symbol:
            return
        new_price = data.get('last')
        if new_price != self.last_price:
            self.arrow = "↑" if new_price > self.last_price else "↓"
            self.last_price = new_price
            self.reference_price = new_price
            self.mid_price_label.setText(f"{new_price:,.4f} {self.arrow}")
            self.mid_price_label.setStyleSheet(f"color: {COLOR_GREEN if self.arrow == '↑' else COLOR_RED}; background: {COLOR_BG}; padding: 5px;")
            # Flash
            self.mid_price_label.setStyleSheet(f"color: {COLOR_GREEN if self.arrow == '↑' else COLOR_RED}; background: #333; padding: 5px;")
            self.flash_timer.start(200)  # flash for 200ms
            # Update history
            self.price_history.append(new_price)
            if len(self.price_history) > 10:
                self.price_history.pop(0)

    def end_flash(self):
        self.mid_price_label.setStyleSheet(f"color: {COLOR_GREEN if self.arrow == '↑' else COLOR_RED}; background: {COLOR_BG}; padding: 5px;")
        self.flash_timer.stop()

    def update_sentiment(self, sentiment):
        self.sentiment = sentiment
        if sentiment > 0.1:
            self.sentiment_label.setText("Sentiment: HAUSSIER")
            self.sentiment_label.setStyleSheet(f"color: {COLOR_GREEN}; font-family: 'Consolas'; font-size: 11px; padding: 2px; background: {COLOR_BG};")
        elif sentiment < -0.1:
            self.sentiment_label.setText("Sentiment: BAISSIER")
            self.sentiment_label.setStyleSheet(f"color: {COLOR_RED}; font-family: 'Consolas'; font-size: 11px; padding: 2px; background: {COLOR_BG};")
        else:
            self.sentiment_label.setText("Sentiment: NEUTRE")
            self.sentiment_label.setStyleSheet(f"color: {COLOR_YELLOW}; font-family: 'Consolas'; font-size: 11px; padding: 2px; background: {COLOR_BG};")

    def refresh_ui(self):
        tick, vol_min, vol_max = self.asset_cfg
        bids, asks = [], []
        total_bid_vol, total_ask_vol = 0, 0
        for i in range(20):
            price_b = self.reference_price - (i * tick) - random.uniform(0, tick * 0.5)
            vol_b = random.uniform(vol_min, vol_max)
            total_bid_vol += vol_b
            bids.append((price_b, vol_b, total_bid_vol))
            price_a = self.reference_price + (i * tick) + random.uniform(0, tick * 0.5)
            vol_a = random.uniform(vol_min, vol_max)
            total_ask_vol += vol_a
            asks.append((price_a, vol_a, total_ask_vol))
        self.fill_table(self.bids_table, bids, COLOR_GREEN)
        self.fill_table(self.asks_table, asks, COLOR_RED)
        bp = (total_bid_vol / (total_bid_vol + total_ask_vol)) * 100 if (total_bid_vol + total_ask_vol) else 50
        bar = "█" * int(bp / 10) + "░" * int((100 - bp) / 10)
        self.perc_label.setText(f"{bp:.2f}% {bar} {100 - bp:.2f}%")
        current_spread = (tick * 1.5) + random.uniform(0, tick)
        self.spread_label.setText(f"Écart: {current_spread:.4f}")

    def fill_table(self, table, data, color):
        if not data:
            return
        max_total = data[-1][2]
        # Generate sparkline text
        spark_chars = "▁▂▃▄▅▆▇█"
        if self.price_history:
            min_p, max_p = min(self.price_history), max(self.price_history)
            if min_p != max_p:
                sparkline = "".join(spark_chars[int((p - min_p) / (max_p - min_p) * 7)] for p in self.price_history[-8:])
            else:
                sparkline = "▅" * 8
        else:
            sparkline = "▅" * 8
        for i, (p, v, t) in enumerate(data):
            item_p = QTableWidgetItem(f"{p:,.4f}")
            item_p.setForeground(QColor(color))
            item_spark = QTableWidgetItem(sparkline)
            item_spark.setForeground(QColor(COLOR_YELLOW))
            item_spark.setFont(QFont("Consolas", 8))
            item_v = QTableWidgetItem(f"{v:,.2f}")
            item_v.setForeground(QColor(COLOR_TEXT))
            item_t = QTableWidgetItem(f"{t:,.2f}")
            item_t.setForeground(QColor(COLOR_TEXT))
            table.setItem(i, 0, item_p)
            table.setItem(i, 1, item_spark)
            table.setItem(i, 2, item_v)
            table.setItem(i, 3, item_t)
            alpha = int((t / max_total) * 180) if max_total else 30
            bg = QColor(color)
            bg.setAlpha(alpha)
            for c in range(4):
                table.item(i, c).setBackground(QBrush(bg))


class ConverterWidget(QWidget):
    def __init__(self):
        super().__init__()
        self.current_rate = None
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

        swap_btn = QPushButton("⇅")
        swap_btn.setFixedSize(44, 44)
        swap_btn.setStyleSheet("QPushButton { background: #1a1a1a; color: #f0b90b; border: 1px solid #333; border-radius: 22px; font-size: 18px; } QPushButton:hover { background: #f0b90b; color: black; }")
        swap_btn.clicked.connect(self._swap)
        card_layout.addWidget(swap_btn, 0, Qt.AlignCenter)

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
            ("USD", "Dollar Américain"), ("EUR", "Euro"), ("GBP", "Livre Sterling"),
            ("CAD", "Dollar Canadien"), ("CHF", "Franc Suisse"), ("JPY", "Yen Japonais"),
            ("AUD", "Dollar Australien"), ("XAU", "Or"), ("BTC", "Bitcoin"), ("ETH", "Ethereum"),
        ]
        combo = QComboBox()
        combo.setStyleSheet("QComboBox { background: #1a1a1a; color: white; border: 1px solid #333; border-radius: 10px; padding: 8px 12px; font-size: 14px; min-height: 44px; } QComboBox:hover { border: 1px solid #f0b90b; } QComboBox QAbstractItemView { background: #1a1a1a; color: white; border: 1px solid #333; selection-background-color: #f0b90b; selection-color: black; }")
        for code, nom in CURRENCIES:
            icon = QIcon(CURRENCY_ICONS.get(code, "")) if code in CURRENCY_ICONS else QIcon()
            combo.addItem(icon, f"{code}  {nom}", code)
        return combo

    def _get_from_code(self):
        return self.from_combo.currentData()

    def _get_to_code(self):
        return self.to_combo.currentData()

    def _on_amount_changed(self):
        self._calculate()

    def _on_currency_changed(self):
        self.current_rate = None
        self.status_label.setText("Mise à jour...")
        self._fetch_rate()

    def _fetch_rate(self):
        def fetch():
            try:
                from_cur, to_cur = self._get_from_code(), self._get_to_code()
                if from_cur == to_cur:
                    self.current_rate = 1.0
                    self.rate_display.setText(f"1 {from_cur} = 1.0000 {to_cur}")
                    self.status_label.setText("● EN DIRECT")
                    self._calculate()
                    return
                def get_p(sym):
                    t = yf.Ticker(sym)
                    return t.fast_info.get("last_price") or t.fast_info.get("lastPrice")
                r1 = get_p(f"{from_cur}USD=X") if from_cur not in ("USD", "XAU", "BTC", "ETH") else (
                    get_p("GC=F") if from_cur == "XAU" else (get_p("BTC-USD") if from_cur == "BTC" else get_p("ETH-USD"))
                )
                r2 = get_p(f"USD{to_cur}=X") if to_cur not in ("USD", "XAU", "BTC", "ETH") else (
                    1.0 / get_p("GC=F") if to_cur == "XAU" else (1.0 / get_p("BTC-USD") if to_cur == "BTC" else 1.0 / get_p("ETH-USD"))
                )
                if r1 and r2:
                    self.current_rate = r1 * r2
                    rs = f"{self.current_rate:,.4f}" if self.current_rate >= 1 else f"{self.current_rate:.6f}"
                    self.rate_display.setText(f"1 {from_cur} = {rs} {to_cur}")
                    self.status_label.setText("● EN DIRECT")
                    self.status_label.setStyleSheet("color: #00c896; font-size: 11px; border: none;")
                    self._calculate()
                else:
                    self.status_label.setText("⚠ Erreur taux")
            except Exception:
                self.status_label.setText("⚠ Erreur réseau")
        import threading
        threading.Thread(target=fetch, daemon=True).start()

    def _calculate(self):
        if self.current_rate is None:
            return
        try:
            txt = self.amount_input.text().replace(",", ".").strip()
            amount = float(txt) if txt else 0.0
            result = amount * self.current_rate
            to_cur = self._get_to_code()
            rs = f"{result:.6f}" if to_cur in ("BTC", "ETH") else (f"{result:,.0f}" if to_cur == "JPY" else f"{result:,.2f}")
            self.result_label.setText(rs)
        except Exception:
            self.result_label.setText("---")

    def _swap(self):
        fi, ti = self.from_combo.currentIndex(), self.to_combo.currentIndex()
        self.from_combo.blockSignals(True)
        self.to_combo.blockSignals(True)
        self.from_combo.setCurrentIndex(ti)
        self.to_combo.setCurrentIndex(fi)
        self.from_combo.blockSignals(False)
        self.to_combo.blockSignals(False)
        self.current_rate = None
        self._fetch_rate()


def detect_asset(title):
    title_lower = title.lower()
    if 'eur/usd' in title_lower or 'eur usd' in title_lower:
        return 'EUR/USD'
    if 'eur/jpy' in title_lower:
        return 'EUR/JPY'
    if 'xau' in title_lower or 'gold' in title_lower:
        return 'XAU'
    if 'oil' in title_lower:
        return 'OIL'
    if 'fed' in title_lower:
        return 'FED'
    return ''


class NewsWidget(QWidget):
    def __init__(self):
        super().__init__()
        self.articles = []
        self.filtered_articles = []
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        header_frame = QFrame()
        header_frame.setStyleSheet("background: #111; border-bottom: 1px solid #333;")
        header_layout = QHBoxLayout(header_frame)
        header_layout.setContentsMargins(10, 0, 10, 2)

        self.status_lbl = QLabel("🔴 EN DIRECT • 0 articles • MAJ --:--")
        self.status_lbl.setStyleSheet("color: #0ecb81; font-weight: bold; font-size: 11px;")
        header_layout.addWidget(self.status_lbl)
        header_layout.addSpacing(20)

        filters = ["TOUT", "FED", "DEVISES", "OR", "GUERRE", "MACRO"]
        self.btn_group = []
        for f in filters:
            btn = QPushButton(f"[{f}]")
            btn.setCheckable(True)
            if f == "TOUT":
                btn.setChecked(True)
            btn.setStyleSheet("QPushButton { background: transparent; color: #888; border: none; font-weight: bold; font-family: Consolas; } QPushButton:checked { color: #f0b90b; } QPushButton:hover { color: white; }")
            btn.clicked.connect(lambda checked, text=f: self.filter_news(text))
            header_layout.addWidget(btn)
            self.btn_group.append(btn)
        header_layout.addStretch()
        layout.addWidget(header_frame)

        sentiment_frame = QFrame()
        sentiment_frame.setStyleSheet("background: #000; border-bottom: 1px solid #333;")
        sentiment_layout = QHBoxLayout(sentiment_frame)
        sentiment_layout.setContentsMargins(10, 5, 10, 5)
        self.sentiment_label = QLabel("Sentiment du marché : Analyse en cours...")
        self.sentiment_label.setStyleSheet("color: #f0b90b; font-weight: bold; font-size: 12px;")
        sentiment_layout.addWidget(self.sentiment_label)
        layout.addWidget(sentiment_frame)

        splitter = QSplitter(Qt.Horizontal)
        splitter.setStyleSheet("QSplitter::handle { background: #333; }")

        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(["#", "HEURE", "SOURCE", "ACTIF", "SENTIMENT", "TITRE"])
        h = self.table.horizontalHeader()
        h.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        h.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        h.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        h.setSectionResizeMode(3, QHeaderView.ResizeToContents)
        h.setSectionResizeMode(4, QHeaderView.ResizeToContents)
        h.setSectionResizeMode(5, QHeaderView.Stretch)
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setShowGrid(False)
        self.table.cellClicked.connect(self.on_cell_clicked)
        self.table.setStyleSheet("QTableWidget { background: #000; color: #ddd; border: none; font-family: Consolas; font-size: 12px; } QHeaderView::section { background: #111; color: #f0b90b; border: none; padding: 4px; font-weight: bold; } QTableWidget::item:selected { background: #222; color: #f0b90b; }")
        splitter.addWidget(self.table)

        preview_frame = QFrame()
        p_layout = QVBoxLayout(preview_frame)
        p_layout.setContentsMargins(15, 10, 15, 10)
        self.p_title = QLabel("")
        self.p_title.setWordWrap(True)
        self.p_title.setFont(QFont("Inter", 14, QFont.Bold))
        self.p_title.setStyleSheet("color: #f0b90b; border: none;")
        p_layout.addWidget(self.p_title)
        self.p_meta = QLabel("")
        self.p_meta.setStyleSheet("color: #666; font-size: 11px; border: none;")
        p_layout.addWidget(self.p_meta)
        self.p_desc = QTextEdit()
        self.p_desc.setReadOnly(True)
        self.p_desc.setFrameStyle(QFrame.NoFrame)
        self.p_desc.setStyleSheet("background: transparent; color: #ddd; font-size: 13px; border: none;")
        p_layout.addWidget(self.p_desc)
        splitter.addWidget(preview_frame)
        splitter.setSizes([700, 400])
        layout.addWidget(splitter)

        self.ticker = QLabel(" INITIALISATION DU FLUX D'ACTUALITÉS... ")
        self.ticker.setFixedHeight(22)
        self.ticker.setStyleSheet("background: #f0b90b; color: #000; font-weight: bold; font-family: Consolas;")
        layout.addWidget(self.ticker)

        self.ticker_headlines = []
        self.ticker_index = 0
        self.ticker_timer = QTimer(self)
        self.ticker_timer.timeout.connect(self._rotate_ticker)
        self.ticker_timer.start(2000)

    def update_news(self, news_list):
        self.articles = self._keyword_filter(news_list)
        self.filter_news("TOUT")
        self.ticker_headlines = [a.get("title", "") for a in self.articles[:10]]
        self.ticker_index = 0
        self._rotate_ticker()

    def _keyword_filter(self, articles):
        def matches(article):
            hay = f"{article.get('title','')} {article.get('description','')}".lower()
            return any(k in hay for k in KEYWORD_FILTER)
        return [a for a in articles if matches(a)]

    def _rotate_ticker(self):
        if not self.ticker_headlines:
            self.ticker.setText(" Aucune actualité disponible ")
            return
        display = "  ///  ".join(self.ticker_headlines[self.ticker_index:] + self.ticker_headlines[:self.ticker_index])
        self.ticker.setText(display)
        self.ticker_index = (self.ticker_index + 1) % len(self.ticker_headlines)

    def filter_news(self, category):
        for btn in self.btn_group:
            btn.setChecked(btn.text() == f"[{category}]")
        kw = {"FED":"fed", "DEVISES":"forex", "OR":"gold", "GUERRE":"war", "MACRO":"economy"}.get(category, "")
        self.filtered_articles = [n for n in self.articles if kw in (n.get('title', '') + n.get('description', '')).lower()] if kw else self.articles
        self.table.setRowCount(0)
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        sentiments = []

        for i, n in enumerate(self.filtered_articles):
            self.table.insertRow(i)
            published_dt = n.get('published_dt')
            if isinstance(published_dt, str):
                published_dt = parse_rss_date(published_dt)
            time_str = '--:--:--'
            age = None
            if isinstance(published_dt, datetime):
                time_str = published_dt.strftime('%H:%M:%S')
                age = (now - published_dt).total_seconds()
            source = str(n.get('source', 'Inconnue'))
            title = n.get('title', 'Sans titre')
            asset = self.detect_asset(title + ' ' + n.get('description', ''))
            text = title + ' ' + n.get('description', '')
            blob = TextBlob(text)
            polarity = blob.sentiment.polarity
            sentiments.append(polarity)
            sentiment_str = "NEUTRE"
            if polarity > 0.1:
                sentiment_str = "POSITIF"
            elif polarity < -0.1:
                sentiment_str = "NEGATIF"
            text_col = QColor('white')
            if age is not None:
                if age < 5*60:
                    text_col = QColor('#ff4444')
                elif age < 30*60:
                    text_col = QColor('#f0b90b')
            self.table.setItem(i, 0, QTableWidgetItem(str(i+1)))
            self.table.setItem(i, 1, QTableWidgetItem(time_str))
            self.table.setItem(i, 2, QTableWidgetItem(source.upper()[:15]))
            self.table.setItem(i, 3, QTableWidgetItem(asset))
            self.table.setItem(i, 4, QTableWidgetItem(sentiment_str))
            self.table.setItem(i, 5, QTableWidgetItem(title))
            for c in range(6):
                item = self.table.item(i, c)
                if c == 5:  # TITRE
                    item.setForeground(text_col)
                elif c == 4:  # SENTIMENT
                    if sentiment_str == "POSITIF":
                        item.setForeground(QColor('#0ecb81'))
                    elif sentiment_str == "NEGATIF":
                        item.setForeground(QColor('#ff4444'))
                    else:
                        item.setForeground(QColor('#f0b90b'))
                else:
                    item.setForeground(QColor('#666'))
        # Update sentiment summary
        if sentiments:
            avg_sent = sum(sentiments) / len(sentiments)
            if avg_sent > 0.05:
                self.sentiment_label.setText(f"Sentiment du marché : HAUSSIER ({avg_sent:.2f})")
                self.sentiment_label.setStyleSheet("color: #0ecb81; font-weight: bold; font-size: 12px;")
            elif avg_sent < -0.05:
                self.sentiment_label.setText(f"Sentiment du marché : BAISSIER ({avg_sent:.2f})")
                self.sentiment_label.setStyleSheet("color: #ff4444; font-weight: bold; font-size: 12px;")
            else:
                self.sentiment_label.setText(f"Sentiment du marché : NEUTRE ({avg_sent:.2f})")
                self.sentiment_label.setStyleSheet("color: #f0b90b; font-weight: bold; font-size: 12px;")
        else:
            self.sentiment_label.setText("Sentiment du marché : Aucune donnée")
            self.sentiment_label.setStyleSheet("color: #666; font-weight: bold; font-size: 12px;")
        self.status_lbl.setText(f"🔴 EN DIRECT • {len(self.filtered_articles)} articles • MAJ {datetime.now().strftime('%H:%M')}")

    def get_asset_sentiments(self):
        sentiments = {}
        for article in self.articles:
            asset = self.detect_asset(article.get('title', '') + ' ' + article.get('description', ''))
            if asset:
                text = article.get('title', '') + ' ' + article.get('description', '')
                blob = TextBlob(text)
                pol = blob.sentiment.polarity
                if asset not in sentiments:
                    sentiments[asset] = []
                sentiments[asset].append(pol)
        return {k: sum(v)/len(v) if v else 0 for k, v in sentiments.items()}
        if self.filtered_articles:
            self.table.selectRow(0)
            self.show_preview(0, 0)

    def on_cell_clicked(self, row, col):
        if row < len(self.filtered_articles):
            article = self.filtered_articles[row]
            if col == 5:  # TITRE column
                url = article.get('link') or article.get('url')
                if url:
                    webbrowser.open(url)
            else:
                # Show preview
                self.p_title.setText(article.get('title', ''))
                self.p_meta.setText(f"{article.get('source','').upper()} • {article.get('publishedAt','')}")
                desc = article.get('description', '') or 'Aucune description disponible.'
                content = article.get('content', '') if isinstance(article.get('content', ''), str) else ''
                self.p_desc.setText(f"{desc}\n\n{content}")
