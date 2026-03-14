import os
import sys
import time
from datetime import datetime

import numpy as np
import pandas as pd

os.environ.setdefault("PYQTGRAPH_QT_LIB", "PyQt5")
import pyqtgraph as pg
import yfinance
from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtGui import QColor, QPainter, QPicture
from PyQt5.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from config import Config
from glb import CFG_FOLDER

INTRADAY_7D = {"1m"}
INTRADAY_60D = {"2m", "5m", "15m", "30m", "60m", "90m", "1h"}
DEFAULT_UNIVERSE = ["AAPL", "MSFT", "NVDA", "AMZN", "META", "GOOGL", "TSLA", "AMD", "JPM", "BAC", "V", "MA"]


class CandlestickItem(pg.GraphicsObject):
    def __init__(self):
        super().__init__()
        self._data = []
        self._picture = None

    def set_data(self, data):
        self._data = data
        self._generate_picture()
        self.update()

    def _generate_picture(self):
        self._picture = QPicture()
        painter = QPainter(self._picture)
        width = 0.36
        for x, o, h, l, c in self._data:
            color = QColor("#00d1b2") if c >= o else QColor("#ff4d5a")
            painter.setPen(pg.mkPen(color, width=1.0))
            painter.drawLine(pg.QtCore.QPointF(x, l), pg.QtCore.QPointF(x, h))
            top = c if c >= o else o
            bottom = o if c >= o else c
            painter.setBrush(pg.mkBrush(color))
            painter.drawRect(pg.QtCore.QRectF(x - width, bottom, width * 2, max(top - bottom, 0.0001)))
        painter.end()

    def paint(self, painter, *args):
        if self._picture:
            painter.drawPicture(0, 0, self._picture)

    def boundingRect(self):
        if not self._data:
            return pg.QtCore.QRectF()
        xs = [d[0] for d in self._data]
        lows = [d[3] for d in self._data]
        highs = [d[2] for d in self._data]
        return pg.QtCore.QRectF(min(xs) - 1, min(lows), max(xs) - min(xs) + 2, max(highs) - min(lows))


class MarketDataMixin:
    def normalize_request(self, period: str, interval: str):
        days = self.period_to_days(period)
        if interval in INTRADAY_7D and days > 7:
            return "7d", interval
        if interval in INTRADAY_60D and days > 60:
            return "60d", interval
        return period, interval

    @staticmethod
    def period_to_days(period: str) -> int:
        n = int("".join(ch for ch in period if ch.isdigit()) or "0")
        unit = "".join(ch for ch in period if ch.isalpha()).lower()
        if unit == "d":
            return n
        if unit == "wk":
            return n * 7
        if unit == "mo":
            return n * 30
        if unit == "y":
            return n * 365
        return n

    def fetch_market_data(self, ticker: str, period: str, interval: str, force_refresh=False):
        period, interval = self.normalize_request(period, interval)
        cache_key = (ticker, period, interval)
        now = time.time()
        ttl = 0 if force_refresh else 180
        if cache_key in self.cache and now - self.cache[cache_key][0] <= ttl:
            return self.cache[cache_key][1].copy()

        try:
            df = yfinance.download(
                ticker,
                period=period,
                interval=interval,
                progress=False,
                auto_adjust=False,
                group_by="column",
                threads=False,
            )
        except Exception:
            df = pd.DataFrame()

        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)
        for col in ["Open", "High", "Low", "Close", "Volume"]:
            if col not in df.columns:
                df[col] = np.nan
        self.cache[cache_key] = (now, df.copy())
        return df

    @staticmethod
    def compute_macd(df):
        macd = df["Close"].ewm(span=12).mean() - df["Close"].ewm(span=26).mean()
        signal = macd.ewm(span=9).mean()
        return macd, signal, macd - signal

    @staticmethod
    def compute_rsi(df, period=14):
        delta = df["Close"].diff()
        gain = delta.where(delta > 0, 0.0)
        loss = -delta.where(delta < 0, 0.0)
        avg_gain = gain.rolling(period).mean()
        avg_loss = loss.rolling(period).mean().replace(0, np.nan)
        rs = avg_gain / avg_loss
        return 100 - (100 / (1 + rs))

    def compute_signal(self, df):
        if df.empty:
            return "NEUTRAL"
        close = df["Close"].iloc[-1]
        score = 0

        ema20 = df["Close"].ewm(span=20).mean().iloc[-1]
        ema50 = df["Close"].ewm(span=50).mean().iloc[-1]
        score += 1 if close > ema20 else -1
        score += 1 if close > ema50 else -1

        rsi = self.compute_rsi(df).iloc[-1] if len(df) > 20 else 50
        if rsi < 30:
            score += 1
        elif rsi > 70:
            score -= 1

        macd, sig, _ = self.compute_macd(df)
        score += 1 if macd.iloc[-1] > sig.iloc[-1] else -1

        if score >= 2:
            return "BUY"
        if score <= -2:
            return "SELL"
        return "NEUTRAL"


class StockDetailsWindow(QMainWindow, MarketDataMixin):
    def __init__(self, parent, ticker, period="1y", interval="1d"):
        super().__init__(parent)
        self.cache = parent.cache
        self.ticker = ticker
        self.period = period
        self.interval = interval
        self.setWindowTitle(f"{ticker} | Company profile")
        self.resize(1400, 900)

        root = QWidget()
        self.setCentralWidget(root)
        layout = QHBoxLayout(root)
        split = QSplitter(Qt.Horizontal)
        layout.addWidget(split)

        left = QWidget()
        ll = QVBoxLayout(left)
        self.chart = pg.GraphicsLayoutWidget()
        self.chart.setBackground("#0b111c")
        ll.addWidget(self.chart)

        right = QWidget()
        rl = QVBoxLayout(right)
        self.profile = QTextBrowser()
        self.news = QTextBrowser()
        self.export_btn = QPushButton("Export Income/Balance/CashFlow")
        self.export_btn.clicked.connect(self.export_financials)
        rl.addWidget(QLabel("Company profile"))
        rl.addWidget(self.profile, 2)
        rl.addWidget(QLabel("News"))
        rl.addWidget(self.news, 2)
        rl.addWidget(self.export_btn)

        split.addWidget(left)
        split.addWidget(right)
        split.setSizes([980, 420])

        self._apply_theme()
        self.load_all()

    def _apply_theme(self):
        self.setStyleSheet(
            """
            QMainWindow, QWidget { background: #0b0f14; color: #d7deea; font-size: 11pt; }
            QLabel { color: #f6a500; font-weight: 600; }
            QTextBrowser { background: #111823; border: 1px solid #263445; border-radius: 4px; padding: 6px; }
            QPushButton { background: #1b2635; border: 1px solid #2f4057; border-radius: 4px; padding: 7px; color: #f0f4fb; }
            QPushButton:hover { background: #233247; }
            """
        )

    def load_all(self):
        df = self.fetch_market_data(self.ticker, self.period, self.interval, force_refresh=True)
        if not df.empty:
            self.render_chart(df)
        self.render_profile()
        self.render_news()

    def render_chart(self, df):
        self.chart.clear()
        df = df.tail(300).copy().reset_index(drop=True)
        x = np.arange(len(df))

        ax_price = self.chart.addPlot(row=0, col=0)
        ax_price.showGrid(x=True, y=True, alpha=0.2)
        ohlc = [(i, float(r.Open), float(r.High), float(r.Low), float(r.Close)) for i, r in df.iterrows()]
        candles = CandlestickItem()
        candles.set_data(ohlc)
        ax_price.addItem(candles)

        close = df["Close"]
        high = df["High"]
        low = df["Low"]
        vol = df["Volume"].fillna(0)

        ax_price.plot(x, close.ewm(span=20).mean(), pen=pg.mkPen("#f6a500", width=1.2), name="EMA20")
        ax_price.plot(x, close.ewm(span=50).mean(), pen=pg.mkPen("#4ac6ff", width=1.2), name="EMA50")

        # Trend lines / price corridors / ranges
        top = high.tail(80).max()
        bottom = low.tail(80).min()
        mid = (top + bottom) / 2
        ax_price.addLine(y=top, pen=pg.mkPen("#ff4d5a", width=1.1, style=Qt.DashLine))
        ax_price.addLine(y=bottom, pen=pg.mkPen("#00d1b2", width=1.1, style=Qt.DashLine))
        ax_price.addLine(y=mid, pen=pg.mkPen("#9ea9b7", width=1.0, style=Qt.DotLine))

        # Linear trend (simple regression)
        slope, intercept = np.polyfit(x[-80:], close.tail(80), 1)
        trend_y = slope * x + intercept
        ax_price.plot(x, trend_y, pen=pg.mkPen("#c48bff", width=1.0), name="Trend")

        ax_vol = self.chart.addPlot(row=1, col=0)
        ax_vol.showGrid(x=True, y=True, alpha=0.15)
        vol_colors = ["#00d1b2" if c >= o else "#ff4d5a" for c, o in zip(df["Close"], df["Open"])]
        for i, v in enumerate(vol):
            ax_vol.addItem(pg.BarGraphItem(x=[i], height=[float(v)], width=0.7, brush=vol_colors[i]))

        macd, macd_sig, hist = self.compute_macd(df)
        ax_macd = self.chart.addPlot(row=2, col=0)
        ax_macd.showGrid(x=True, y=True, alpha=0.15)
        ax_macd.plot(x, macd, pen=pg.mkPen("#00b8ff", width=1.1))
        ax_macd.plot(x, macd_sig, pen=pg.mkPen("#ff8a00", width=1.1))
        for i, h in enumerate(hist):
            ax_macd.addItem(pg.BarGraphItem(x=[i], height=[float(h)], width=0.6, brush="#00d1b2" if h >= 0 else "#ff4d5a"))

        rsi = self.compute_rsi(df)
        ax_rsi = self.chart.addPlot(row=3, col=0)
        ax_rsi.showGrid(x=True, y=True, alpha=0.15)
        ax_rsi.plot(x, rsi, pen=pg.mkPen("#9f7fff", width=1.1))
        ax_rsi.addLine(y=70, pen=pg.mkPen("#ff4d5a", style=Qt.DashLine))
        ax_rsi.addLine(y=30, pen=pg.mkPen("#00d1b2", style=Qt.DashLine))

        self.chart.ci.layout.setRowStretchFactor(0, 4)

    def render_profile(self):
        try:
            info = yfinance.Ticker(self.ticker).info
        except Exception:
            info = {}

        lines = [
            f"Name: {info.get('longName', self.ticker)}",
            f"Sector: {info.get('sector', 'n/a')}",
            f"Industry: {info.get('industry', 'n/a')}",
            f"Country: {info.get('country', 'n/a')}",
            f"Website: {info.get('website', 'n/a')}",
            f"Market Cap: {info.get('marketCap', 'n/a')}",
            f"PE: {info.get('trailingPE', 'n/a')}",
            f"Forward PE: {info.get('forwardPE', 'n/a')}",
            f"Dividend Yield: {info.get('dividendYield', 'n/a')}",
            f"Institutional Ownership: {info.get('heldPercentInstitutions', 'n/a')}",
            "",
            "Business Summary:",
            info.get('longBusinessSummary', 'No profile data'),
        ]
        self.profile.setText("\n".join(map(str, lines)))

    def render_news(self):
        try:
            news = yfinance.Ticker(self.ticker).news or []
        except Exception:
            news = []

        if not news:
            self.news.setText("No free news data available right now.")
            return

        chunks = []
        for item in news[:12]:
            title = item.get("title", "Untitled")
            pub = item.get("publisher", "Unknown")
            link = item.get("link", "")
            chunks.append(f"• {title}\n  {pub}\n  {link}\n")
        self.news.setText("\n".join(chunks))

    def export_financials(self):
        out_dir = os.path.join(CFG_FOLDER, "financials")
        os.makedirs(out_dir, exist_ok=True)

        try:
            tk = yfinance.Ticker(self.ticker)
            files = {
                "income_statement": tk.financials,
                "balance_sheet": tk.balance_sheet,
                "cash_flow": tk.cashflow,
            }
        except Exception as exc:
            QMessageBox.warning(self, "Error", f"Could not load statements: {exc}")
            return

        for name, frame in files.items():
            path = os.path.join(out_dir, f"{self.ticker}_{name}.csv")
            if frame is None or frame.empty:
                pd.DataFrame({"info": ["No data"]}).to_csv(path, index=False)
            else:
                frame.to_csv(path)

        QMessageBox.information(self, "Done", f"Files saved to:\n{out_dir}")


class ScreenerWindow(QDialog, MarketDataMixin):
    def __init__(self, parent):
        super().__init__(parent)
        self.parent_window = parent
        self.cache = parent.cache
        self.setWindowTitle("Dynamic Screener")
        self.resize(1380, 760)

        self.universe = []
        self.scan_index = 0
        self.scan_active = False
        self.scan_paused = False
        self.rows = []

        self.scan_timer = QTimer(self)
        self.scan_timer.timeout.connect(self.scan_next)

        self._build_ui()
        self._apply_theme()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        ctl = QHBoxLayout()

        self.db_combo = QComboBox()
        self.db_combo.addItems(["Top 12", "My list", "Nasdaq", "NYSE", "S&P 500", "Crypto", "Forex"])
        self.period_combo = QComboBox()
        self.period_combo.addItems(["7d", "1mo", "3mo", "6mo", "1y", "2y"])
        self.period_combo.setCurrentText("1y")
        self.interval_combo = QComboBox()
        self.interval_combo.addItems(["1m", "5m", "15m", "30m", "1h", "1d", "1wk"])
        self.interval_combo.setCurrentText("1d")

        self.start_btn = QPushButton("Start")
        self.pause_btn = QPushButton("Pause")
        self.stop_btn = QPushButton("Stop")
        self.download_btn = QPushButton("Download scan file")

        self.start_btn.clicked.connect(self.start_scan)
        self.pause_btn.clicked.connect(self.pause_scan)
        self.stop_btn.clicked.connect(self.stop_scan)
        self.download_btn.clicked.connect(self.download_scan)

        for w in [QLabel("Universe"), self.db_combo, QLabel("Period"), self.period_combo, QLabel("Interval"), self.interval_combo,
                  self.start_btn, self.pause_btn, self.stop_btn, self.download_btn]:
            ctl.addWidget(w)
        ctl.addStretch(1)
        layout.addLayout(ctl)

        self.table = QTableWidget(0, 15)
        self.table.setHorizontalHeaderLabels([
            "Ticker", "Price", "Signal", "RSI", "MACDΔ", "Trend", "MarketCap", "PE", "ForwardPE", "PB",
            "InstOwn", "TargetMean", "Recommendation", "Analysts", "Open",
        ])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.itemDoubleClicked.connect(self.open_from_item)
        layout.addWidget(self.table)

        self.log = QTextBrowser()
        self.log.setMaximumHeight(140)
        layout.addWidget(self.log)

    def _apply_theme(self):
        self.setStyleSheet(
            """
            QDialog, QWidget { background: #0b0f14; color: #d7deea; font-size: 10.5pt; }
            QLabel { color: #f6a500; font-weight: 600; }
            QPushButton { background: #1b2635; border: 1px solid #2f4057; border-radius: 4px; padding: 6px; color: #f0f4fb; }
            QPushButton:hover { background: #233247; }
            QComboBox, QTextBrowser, QTableWidget { background: #111823; border: 1px solid #263445; border-radius: 4px; }
            """
        )

    def start_scan(self):
        if not self.scan_active:
            self.universe = self.parent_window.load_universe(self.db_combo.currentText())
            self.scan_index = 0
            self.rows = []
            self.table.setRowCount(0)
            self.scan_active = True
            self.scan_paused = False
            self.log.append(f"Scan started: {len(self.universe)} symbols")
        elif self.scan_paused:
            self.scan_paused = False
            self.log.append("Scan resumed")

        self.scan_timer.start(350)

    def pause_scan(self):
        if self.scan_active and not self.scan_paused:
            self.scan_paused = True
            self.scan_timer.stop()
            self.log.append("Scan paused")

    def stop_scan(self):
        self.scan_timer.stop()
        self.scan_active = False
        self.scan_paused = False
        self.scan_index = 0
        self.log.append("Scan stopped")

    def scan_next(self):
        if not self.scan_active or self.scan_paused:
            return
        if self.scan_index >= len(self.universe):
            self.log.append("Scan complete")
            self.stop_scan()
            return

        ticker = self.universe[self.scan_index]
        self.scan_index += 1

        period = self.period_combo.currentText()
        interval = self.interval_combo.currentText()
        df = self.fetch_market_data(ticker, period, interval, force_refresh=True)
        if df.empty:
            self.log.append(f"{ticker}: no data")
            return

        signal = self.compute_signal(df)
        rsi = self.compute_rsi(df).iloc[-1] if len(df) > 20 else np.nan
        macd, macd_sig, _ = self.compute_macd(df)
        trend = "Up" if df["Close"].iloc[-1] > df["Close"].ewm(span=50).mean().iloc[-1] else "Down"

        info = self.parent_window.fetch_ticker_info(ticker)
        rec = info.get("recommendationKey", "n/a")
        analysts = info.get("numberOfAnalystOpinions", "n/a")

        row_data = {
            "Ticker": ticker,
            "Price": float(df["Close"].iloc[-1]),
            "Signal": signal,
            "RSI": float(rsi) if not np.isnan(rsi) else np.nan,
            "MACDΔ": float(macd.iloc[-1] - macd_sig.iloc[-1]),
            "Trend": trend,
            "MarketCap": info.get("marketCap", "n/a"),
            "PE": info.get("trailingPE", "n/a"),
            "ForwardPE": info.get("forwardPE", "n/a"),
            "PB": info.get("priceToBook", "n/a"),
            "InstOwn": info.get("heldPercentInstitutions", "n/a"),
            "TargetMean": info.get("targetMeanPrice", "n/a"),
            "Recommendation": rec,
            "Analysts": analysts,
        }
        self.rows.append(row_data)
        self.add_row(row_data)
        self.log.append(f"{ticker}: {signal}")

    def add_row(self, data):
        row = self.table.rowCount()
        self.table.insertRow(row)

        keys = [
            "Ticker", "Price", "Signal", "RSI", "MACDΔ", "Trend", "MarketCap", "PE", "ForwardPE", "PB",
            "InstOwn", "TargetMean", "Recommendation", "Analysts",
        ]
        for col, key in enumerate(keys):
            value = data.get(key, "n/a")
            if isinstance(value, float):
                text = "n/a" if np.isnan(value) else f"{value:.4f}" if key == "MACDΔ" else f"{value:.2f}"
            else:
                text = str(value)
            self.table.setItem(row, col, QTableWidgetItem(text))

        btn = QPushButton("Open")
        btn.clicked.connect(lambda _, t=data["Ticker"]: self.parent_window.open_stock_window(t))
        self.table.setCellWidget(row, 14, btn)

    def open_from_item(self, item):
        ticker_item = self.table.item(item.row(), 0)
        if ticker_item:
            self.parent_window.open_stock_window(ticker_item.text())

    def download_scan(self):
        if not self.rows:
            QMessageBox.information(self, "No data", "Run scan first.")
            return
        default_path = os.path.join(CFG_FOLDER, f"screener_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.csv")
        path, _ = QFileDialog.getSaveFileName(self, "Save screener", default_path, "CSV (*.csv)")
        if not path:
            return
        pd.DataFrame(self.rows).to_csv(path, index=False)
        QMessageBox.information(self, "Saved", f"Saved to:\n{path}")


class BloombergTerminalWindow(QMainWindow, MarketDataMixin):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Bloomberg-style Market Terminal")
        self.resize(1700, 940)
        self.config = Config()

        self.cache = {}
        self.info_cache = {}
        self.current_df = pd.DataFrame()
        self.current_ticker = "SPY"
        self.current_period = "1y"
        self.current_interval = "1d"
        self.details_windows = []

        self.realtime_timer = QTimer(self)
        self.realtime_timer.timeout.connect(lambda: self.refresh_data(force_refresh=True))

        self.indicator_state = {
            "EMA20": True,
            "EMA50": True,
            "SMA20": False,
            "SMA50": False,
            "BOLL": True,
            "VWAP": True,
            "MACD": True,
            "RSI": True,
        }

        self._build_ui()
        self._apply_theme()
        QTimer.singleShot(0, lambda: self.refresh_data(force_refresh=True))

    def _build_ui(self):
        root = QWidget()
        self.setCentralWidget(root)
        layout = QHBoxLayout(root)

        splitter = QSplitter(Qt.Horizontal)
        layout.addWidget(splitter)

        left = QWidget()
        ll = QVBoxLayout(left)
        self.header = QLabel("Terminal")
        ll.addWidget(self.header)

        self.chart_widget = pg.GraphicsLayoutWidget()
        self.chart_widget.setBackground("#0b111c")
        ll.addWidget(self.chart_widget, 8)

        self.log = QTextBrowser()
        self.log.setMaximumHeight(170)
        ll.addWidget(self.log, 2)

        right = QWidget()
        rl = QVBoxLayout(right)

        form = QFormLayout()
        self.ticker_edit = QLineEdit(self.current_ticker)
        self.period_combo = QComboBox(); self.period_combo.addItems(["7d", "1mo", "3mo", "6mo", "1y", "2y", "5y"])
        self.period_combo.setCurrentText(self.current_period)
        self.interval_combo = QComboBox(); self.interval_combo.addItems(["1m", "5m", "15m", "30m", "1h", "1d", "1wk", "1mo"])
        self.interval_combo.setCurrentText(self.current_interval)
        form.addRow("Ticker", self.ticker_edit)
        form.addRow("Period", self.period_combo)
        form.addRow("Interval", self.interval_combo)
        rl.addLayout(form)

        rl.addWidget(QLabel("Indicators"))
        self.indicator_boxes = {}
        for key in self.indicator_state:
            cb = QCheckBox(key)
            cb.setChecked(self.indicator_state[key])
            cb.stateChanged.connect(self.on_indicator_change)
            self.indicator_boxes[key] = cb
            rl.addWidget(cb)

        self.refresh_btn = QPushButton("Refresh")
        self.refresh_btn.clicked.connect(lambda: self.refresh_data(force_refresh=True))
        self.start_rt_btn = QPushButton("Start realtime")
        self.start_rt_btn.clicked.connect(lambda: self.realtime_timer.start(30000))
        self.stop_rt_btn = QPushButton("Stop realtime")
        self.stop_rt_btn.clicked.connect(self.realtime_timer.stop)
        self.screener_btn = QPushButton("Open dynamic screener")
        self.screener_btn.clicked.connect(self.open_screener)
        self.profile_btn = QPushButton("Open stock details")
        self.profile_btn.clicked.connect(lambda: self.open_stock_window(self.ticker_edit.text().strip().upper() or "SPY"))
        self.export_btn = QPushButton("Export Income/Balance/CashFlow")
        self.export_btn.clicked.connect(self.export_financials)

        for btn in [self.refresh_btn, self.start_rt_btn, self.stop_rt_btn, self.screener_btn, self.profile_btn, self.export_btn]:
            rl.addWidget(btn)
        rl.addStretch(1)

        splitter.addWidget(left)
        splitter.addWidget(right)
        splitter.setSizes([1280, 380])

    def _apply_theme(self):
        self.setStyleSheet(
            """
            QMainWindow, QWidget { background: #0b0f14; color: #d7deea; font-size: 11pt; }
            QLabel { color: #f6a500; font-weight: 600; }
            QLineEdit, QComboBox, QTextBrowser {
                background: #111823; border: 1px solid #263445; border-radius: 4px; padding: 6px; color: #e5edf7;
            }
            QPushButton {
                background: #1b2635; border: 1px solid #2f4057; border-radius: 4px; padding: 7px; color: #f0f4fb;
            }
            QPushButton:hover { background: #233247; }
            QCheckBox { color: #d7deea; }
            QSplitter::handle { background: #1a2433; }
            """
        )

    def fetch_ticker_info(self, ticker):
        now = time.time()
        if ticker in self.info_cache and now - self.info_cache[ticker][0] < 900:
            return self.info_cache[ticker][1]
        try:
            info = yfinance.Ticker(ticker).info
        except Exception:
            info = {}
        self.info_cache[ticker] = (now, info)
        return info

    def refresh_data(self, force_refresh=False):
        self.current_ticker = self.ticker_edit.text().strip().upper() or "SPY"
        self.current_period = self.period_combo.currentText()
        self.current_interval = self.interval_combo.currentText()

        df = self.fetch_market_data(self.current_ticker, self.current_period, self.current_interval, force_refresh=force_refresh)
        if df.empty:
            self.log.append(f"No data for {self.current_ticker}")
            return

        self.current_df = df
        self.render_chart(df)

        signal = self.compute_signal(df)
        price = df["Close"].iloc[-1]
        now_txt = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S UTC")
        self.header.setText(f"{self.current_ticker} | {price:.2f} | Signal: {signal} | {now_txt}")
        self.log.append(f"[{now_txt}] {self.current_ticker} {signal} close={price:.2f}")
        self.persist_market_snapshot(signal, price)

    def on_indicator_change(self):
        for key, cb in self.indicator_boxes.items():
            self.indicator_state[key] = cb.isChecked()
        if not self.current_df.empty:
            self.render_chart(self.current_df)

    def render_chart(self, df):
        self.chart_widget.clear()
        df = df.tail(300).copy().reset_index(drop=True)
        x = np.arange(len(df))

        rows = 2 + int(self.indicator_state["MACD"]) + int(self.indicator_state["RSI"])
        ax_price = self.chart_widget.addPlot(row=0, col=0)
        ax_price.showGrid(x=True, y=True, alpha=0.2)

        candles = CandlestickItem()
        candles.set_data([(i, float(r.Open), float(r.High), float(r.Low), float(r.Close)) for i, r in df.iterrows()])
        ax_price.addItem(candles)

        close = df["Close"]
        high = df["High"]
        low = df["Low"]
        vol = df["Volume"].fillna(0)

        if self.indicator_state["EMA20"]:
            ax_price.plot(x, close.ewm(span=20).mean(), pen=pg.mkPen("#f6a500", width=1.2))
        if self.indicator_state["EMA50"]:
            ax_price.plot(x, close.ewm(span=50).mean(), pen=pg.mkPen("#4ac6ff", width=1.2))
        if self.indicator_state["SMA20"]:
            ax_price.plot(x, close.rolling(20).mean(), pen=pg.mkPen("#b4ff39", width=1.2))
        if self.indicator_state["SMA50"]:
            ax_price.plot(x, close.rolling(50).mean(), pen=pg.mkPen("#f28bd3", width=1.2))
        if self.indicator_state["BOLL"]:
            mid = close.rolling(20).mean()
            std = close.rolling(20).std()
            ax_price.plot(x, mid + 2 * std, pen=pg.mkPen("#9ea9b7", width=1.0))
            ax_price.plot(x, mid - 2 * std, pen=pg.mkPen("#9ea9b7", width=1.0))
        if self.indicator_state["VWAP"]:
            v = vol.replace(0, np.nan)
            typical = (high + low + close) / 3
            vwap = (typical * v).cumsum() / v.cumsum()
            ax_price.plot(x, vwap, pen=pg.mkPen("#ff8855", width=1.2))

        # analysis tools: trendline + range corridor
        top = high.tail(80).max(); bottom = low.tail(80).min(); mid = (top + bottom) / 2
        ax_price.addLine(y=top, pen=pg.mkPen("#ff4d5a", width=1.1, style=Qt.DashLine))
        ax_price.addLine(y=bottom, pen=pg.mkPen("#00d1b2", width=1.1, style=Qt.DashLine))
        ax_price.addLine(y=mid, pen=pg.mkPen("#9ea9b7", width=1.0, style=Qt.DotLine))
        slope, intercept = np.polyfit(x[-80:], close.tail(80), 1)
        ax_price.plot(x, slope * x + intercept, pen=pg.mkPen("#c48bff", width=1.0))

        ax_vol = self.chart_widget.addPlot(row=1, col=0)
        ax_vol.showGrid(x=True, y=True, alpha=0.15)
        vol_colors = ["#00d1b2" if c >= o else "#ff4d5a" for c, o in zip(df["Close"], df["Open"])]
        for i, v in enumerate(vol):
            ax_vol.addItem(pg.BarGraphItem(x=[i], height=[float(v)], width=0.7, brush=vol_colors[i]))

        row = 2
        if self.indicator_state["MACD"]:
            macd, sig, hist = self.compute_macd(df)
            ax_macd = self.chart_widget.addPlot(row=row, col=0)
            ax_macd.showGrid(x=True, y=True, alpha=0.15)
            ax_macd.plot(x, macd, pen=pg.mkPen("#00b8ff", width=1.1))
            ax_macd.plot(x, sig, pen=pg.mkPen("#ff8a00", width=1.1))
            for i, h in enumerate(hist):
                ax_macd.addItem(pg.BarGraphItem(x=[i], height=[float(h)], width=0.6, brush="#00d1b2" if h >= 0 else "#ff4d5a"))
            row += 1

        if self.indicator_state["RSI"]:
            rsi = self.compute_rsi(df)
            ax_rsi = self.chart_widget.addPlot(row=row, col=0)
            ax_rsi.showGrid(x=True, y=True, alpha=0.15)
            ax_rsi.plot(x, rsi, pen=pg.mkPen("#9f7fff", width=1.1))
            ax_rsi.addLine(y=70, pen=pg.mkPen("#ff4d5a", style=Qt.DashLine))
            ax_rsi.addLine(y=30, pen=pg.mkPen("#00d1b2", style=Qt.DashLine))

        if rows > 1:
            self.chart_widget.ci.layout.setRowStretchFactor(0, 4)

    def persist_market_snapshot(self, signal, price):
        os.makedirs(CFG_FOLDER, exist_ok=True)
        path = os.path.join(CFG_FOLDER, "market_snapshot.csv")
        row = {
            "timestamp": datetime.utcnow().isoformat(),
            "ticker": self.current_ticker,
            "period": self.current_period,
            "interval": self.current_interval,
            "close": price,
            "signal": signal,
        }
        if os.path.exists(path):
            df = pd.read_csv(path)
            df = pd.concat([df, pd.DataFrame([row])], ignore_index=True)
        else:
            df = pd.DataFrame([row])
        df.tail(3000).to_csv(path, index=False)

    def load_universe(self, source_name):
        mapping = {
            "Nasdaq": "nasdaq.csv",
            "NYSE": "nyse.csv",
            "S&P 500": "sp500.csv",
            "Crypto": "Crypto (OPT Sharp Ratio).csv",
            "Forex": "forex.csv",
            "My list": "company_list.csv",
        }
        if source_name == "Top 12":
            return DEFAULT_UNIVERSE
        fname = mapping.get(source_name)
        if not fname:
            return DEFAULT_UNIVERSE
        path = os.path.join(CFG_FOLDER, fname)
        if not os.path.exists(path):
            return DEFAULT_UNIVERSE
        df = pd.read_csv(path)
        if "Symbol" not in df.columns:
            return DEFAULT_UNIVERSE
        return [str(x).strip().upper() for x in df["Symbol"].dropna().head(400)]

    def export_financials(self):
        ticker = self.ticker_edit.text().strip().upper() or self.current_ticker
        out_dir = os.path.join(CFG_FOLDER, "financials")
        os.makedirs(out_dir, exist_ok=True)

        try:
            tk = yfinance.Ticker(ticker)
            files = {
                "income_statement": tk.financials,
                "balance_sheet": tk.balance_sheet,
                "cash_flow": tk.cashflow,
            }
        except Exception as exc:
            QMessageBox.warning(self, "Error", f"Could not load statements: {exc}")
            return

        for name, frame in files.items():
            path = os.path.join(out_dir, f"{ticker}_{name}.csv")
            if frame is None or frame.empty:
                pd.DataFrame({"info": ["No data"]}).to_csv(path, index=False)
            else:
                frame.to_csv(path)

        QMessageBox.information(self, "Done", f"Saved:\n{out_dir}")

    def open_stock_window(self, ticker):
        wnd = StockDetailsWindow(self, ticker, self.current_period, self.current_interval)
        wnd.show()
        self.details_windows.append(wnd)

    def open_screener(self):
        wnd = ScreenerWindow(self)
        wnd.show()
        self.details_windows.append(wnd)


if __name__ == "__main__":
    app = QApplication(sys.argv)
    pg.setConfigOptions(antialias=True, foreground="#d7deea", background="#0b111c")
    win = BloombergTerminalWindow()
    win.show()
    sys.exit(app.exec_())
