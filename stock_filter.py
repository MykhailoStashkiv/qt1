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
DEFAULT_UNIVERSE = [
    "AAPL", "MSFT", "NVDA", "AMZN", "META", "GOOGL", "TSLA", "AMD", "JPM", "BAC", "V", "MA",
]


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
        p = QPainter(self._picture)
        width = 0.35
        for x, o, h, l, c in self._data:
            rising = c >= o
            color = QColor("#00d1b2") if rising else QColor("#ff4d5a")
            p.setPen(pg.mkPen(color, width=1.0))
            p.drawLine(pg.QtCore.QPointF(x, l), pg.QtCore.QPointF(x, h))
            top = c if rising else o
            bottom = o if rising else c
            p.setBrush(pg.mkBrush(color))
            p.drawRect(pg.QtCore.QRectF(x - width, bottom, width * 2, max(top - bottom, 0.001)))
        p.end()

    def paint(self, painter, *args):
        if self._picture is not None:
            painter.drawPicture(0, 0, self._picture)

    def boundingRect(self):
        if not self._data:
            return pg.QtCore.QRectF()
        xs = [i[0] for i in self._data]
        lows = [i[3] for i in self._data]
        highs = [i[2] for i in self._data]
        return pg.QtCore.QRectF(min(xs) - 1, min(lows), max(xs) - min(xs) + 2, max(highs) - min(lows))


class ScreenerWindow(QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        self.parent_window = parent
        self.setWindowTitle("Screener")
        self.resize(900, 520)

        layout = QVBoxLayout(self)
        controls = QHBoxLayout()

        self.db_combo = QComboBox()
        self.db_combo.addItems(["My list", "Nasdaq", "NYSE", "S&P 500", "Crypto", "Forex", "Top 12"])
        self.scan_btn = QPushButton("Run scan")
        self.scan_btn.clicked.connect(self.run_scan)

        controls.addWidget(QLabel("Universe"))
        controls.addWidget(self.db_combo)
        controls.addWidget(self.scan_btn)
        controls.addStretch(1)
        layout.addLayout(controls)

        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(["Ticker", "Price", "Signal", "RSI", "MACD", "Trend"])
        self.table.horizontalHeader().setStretchLastSection(True)
        layout.addWidget(self.table)

    def run_scan(self):
        universe = self.parent_window.load_universe(self.db_combo.currentText())
        self.table.setRowCount(0)
        for ticker in universe:
            df = self.parent_window.fetch_market_data(ticker, force_refresh=True)
            if df.empty:
                continue
            signal = self.parent_window.compute_signal(df)
            rsi_val = self.parent_window.compute_rsi(df).iloc[-1] if len(df) > 20 else np.nan
            macd, macd_sig, _ = self.parent_window.compute_macd(df)
            trend = "Up" if df["Close"].iloc[-1] > df["Close"].ewm(span=50).mean().iloc[-1] else "Down"

            row = self.table.rowCount()
            self.table.insertRow(row)
            self.table.setItem(row, 0, QTableWidgetItem(ticker))
            self.table.setItem(row, 1, QTableWidgetItem(f"{df['Close'].iloc[-1]:.2f}"))
            self.table.setItem(row, 2, QTableWidgetItem(signal))
            self.table.setItem(row, 3, QTableWidgetItem(f"{rsi_val:.2f}" if not np.isnan(rsi_val) else "n/a"))
            self.table.setItem(row, 4, QTableWidgetItem(f"{macd.iloc[-1]-macd_sig.iloc[-1]:.3f}"))
            self.table.setItem(row, 5, QTableWidgetItem(trend))


class BloombergTerminalWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Market Terminal")
        self.resize(1600, 920)
        self.config = Config()

        self.cache = {}
        self.current_df = pd.DataFrame()
        self.current_ticker = "SPY"
        self.current_period = "1y"
        self.current_interval = "1d"

        self.realtime_timer = QTimer(self)
        self.realtime_timer.timeout.connect(self.refresh_data)

        self.indicator_state = {
            "EMA20": True,
            "EMA50": True,
            "SMA20": False,
            "SMA50": False,
            "BOLL": True,
            "VWAP": False,
            "MACD": True,
            "RSI": True,
        }

        self._build_ui()
        self._apply_bloomberg_theme()
        QTimer.singleShot(0, self.initial_load)

    def _build_ui(self):
        root = QWidget()
        self.setCentralWidget(root)
        layout = QHBoxLayout(root)

        splitter = QSplitter(Qt.Horizontal)
        layout.addWidget(splitter)

        left = QWidget()
        left_layout = QVBoxLayout(left)

        self.header = QLabel("Bloomberg-style Trading Terminal")
        left_layout.addWidget(self.header)

        self.chart_widget = pg.GraphicsLayoutWidget()
        self.chart_widget.setBackground("#0b111c")
        left_layout.addWidget(self.chart_widget, stretch=8)

        self.log = QTextBrowser()
        self.log.setMaximumHeight(170)
        left_layout.addWidget(self.log, stretch=2)

        right = QWidget()
        right_layout = QVBoxLayout(right)

        form = QFormLayout()
        self.ticker_edit = QLineEdit(self.current_ticker)
        self.period_combo = QComboBox()
        self.period_combo.addItems(["7d", "1mo", "3mo", "6mo", "1y", "2y", "5y"])
        self.period_combo.setCurrentText(self.current_period)

        self.interval_combo = QComboBox()
        self.interval_combo.addItems(["1m", "5m", "15m", "30m", "1h", "1d", "1wk", "1mo"])
        self.interval_combo.setCurrentText(self.current_interval)

        form.addRow("Ticker", self.ticker_edit)
        form.addRow("Period", self.period_combo)
        form.addRow("Interval", self.interval_combo)
        right_layout.addLayout(form)

        right_layout.addWidget(QLabel("Indicators"))
        self.indicator_boxes = {}
        for key in self.indicator_state:
            cb = QCheckBox(key)
            cb.setChecked(self.indicator_state[key])
            cb.stateChanged.connect(self.on_indicator_change)
            self.indicator_boxes[key] = cb
            right_layout.addWidget(cb)

        self.refresh_btn = QPushButton("Refresh")
        self.refresh_btn.clicked.connect(lambda: self.refresh_data(force_refresh=True))
        self.realtime_start_btn = QPushButton("Start Realtime")
        self.realtime_start_btn.clicked.connect(lambda: self.realtime_timer.start(30000))
        self.realtime_stop_btn = QPushButton("Stop Realtime")
        self.realtime_stop_btn.clicked.connect(self.realtime_timer.stop)
        self.screener_btn = QPushButton("Open Screener")
        self.screener_btn.clicked.connect(self.open_screener)
        self.export_btn = QPushButton("Export Financial Statements")
        self.export_btn.clicked.connect(self.export_financials)

        for btn in [
            self.refresh_btn,
            self.realtime_start_btn,
            self.realtime_stop_btn,
            self.screener_btn,
            self.export_btn,
        ]:
            right_layout.addWidget(btn)

        right_layout.addStretch(1)

        splitter.addWidget(left)
        splitter.addWidget(right)
        splitter.setSizes([1200, 360])

    def _apply_bloomberg_theme(self):
        self.setStyleSheet(
            """
            QMainWindow, QWidget { background: #0b0f14; color: #d7deea; font-size: 11pt; }
            QLabel { color: #f6a500; font-weight: 600; }
            QLineEdit, QComboBox, QTextBrowser {
                background: #111823;
                border: 1px solid #263445;
                border-radius: 4px;
                padding: 6px;
                color: #e5edf7;
            }
            QPushButton {
                background: #1b2635;
                border: 1px solid #2f4057;
                border-radius: 4px;
                padding: 7px;
                color: #f0f4fb;
            }
            QPushButton:hover { background: #233247; }
            QCheckBox { color: #d7deea; }
            QSplitter::handle { background: #1a2433; }
            """
        )

    def initial_load(self):
        self.refresh_data(force_refresh=True)

    def normalize_request(self, period: str, interval: str):
        days = self.period_to_days(period)
        if interval in INTRADAY_7D and days > 7:
            return "7d", interval
        if interval in INTRADAY_60D and days > 60:
            return "60d", interval
        return period, interval

    @staticmethod
    def period_to_days(period: str) -> int:
        num = int("".join(ch for ch in period if ch.isdigit()) or "0")
        unit = "".join(ch for ch in period if ch.isalpha()).lower()
        if unit == "d":
            return num
        if unit == "mo":
            return num * 30
        if unit == "y":
            return num * 365
        if unit == "wk":
            return num * 7
        return num

    def fetch_market_data(self, ticker=None, force_refresh=False):
        ticker = ticker or self.current_ticker
        period = self.period_combo.currentText() if ticker == self.current_ticker else self.current_period
        interval = self.interval_combo.currentText() if ticker == self.current_ticker else self.current_interval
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

    def compute_macd(self, df):
        macd = df["Close"].ewm(span=12).mean() - df["Close"].ewm(span=26).mean()
        signal = macd.ewm(span=9).mean()
        hist = macd - signal
        return macd, signal, hist

    def compute_rsi(self, df, period=14):
        delta = df["Close"].diff()
        gain = delta.where(delta > 0, 0.0)
        loss = -delta.where(delta < 0, 0.0)
        avg_gain = gain.rolling(period).mean()
        avg_loss = loss.rolling(period).mean().replace(0, np.nan)
        rs = avg_gain / avg_loss
        return 100 - (100 / (1 + rs))

    def compute_signal(self, df):
        if df.empty:
            return "Neutral"
        score = 0
        close = df["Close"].iloc[-1]

        ema20 = df["Close"].ewm(span=20).mean().iloc[-1]
        ema50 = df["Close"].ewm(span=50).mean().iloc[-1]
        score += 1 if close > ema20 else -1
        score += 1 if close > ema50 else -1

        rsi = self.compute_rsi(df).iloc[-1] if len(df) > 20 else 50
        if rsi < 30:
            score += 1
        elif rsi > 70:
            score -= 1

        macd, signal, _ = self.compute_macd(df)
        score += 1 if macd.iloc[-1] > signal.iloc[-1] else -1

        if score >= 2:
            return "BUY"
        if score <= -2:
            return "SELL"
        return "NEUTRAL"

    def on_indicator_change(self):
        for key, cb in self.indicator_boxes.items():
            self.indicator_state[key] = cb.isChecked()
        if not self.current_df.empty:
            self.render_chart(self.current_df)

    def refresh_data(self, force_refresh=False):
        self.current_ticker = self.ticker_edit.text().strip().upper() or "SPY"
        self.current_period = self.period_combo.currentText()
        self.current_interval = self.interval_combo.currentText()

        df = self.fetch_market_data(self.current_ticker, force_refresh=force_refresh)
        if df.empty:
            self.log.append(f"No data for {self.current_ticker} {self.current_period}/{self.current_interval}")
            return

        self.current_df = df
        self.render_chart(df)

        signal = self.compute_signal(df)
        price = df["Close"].iloc[-1]
        now = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S UTC")
        self.header.setText(f"{self.current_ticker}  |  {price:.2f}  |  Signal: {signal}  |  {now}")
        self.log.append(f"[{now}] {self.current_ticker}: {signal}, close={price:.2f}")
        self.persist_market_snapshot(signal, price)

    def render_chart(self, df):
        self.chart_widget.clear()
        rows = 1 + int(self.indicator_state["MACD"]) + int(self.indicator_state["RSI"])

        ax_price = self.chart_widget.addPlot(row=0, col=0)
        ax_price.showGrid(x=True, y=True, alpha=0.18)

        ohlc = []
        for i, (_, row) in enumerate(df.tail(300).iterrows()):
            ohlc.append((i, float(row["Open"]), float(row["High"]), float(row["Low"]), float(row["Close"])))

        candle_item = CandlestickItem()
        candle_item.set_data(ohlc)
        ax_price.addItem(candle_item)

        close = df["Close"].tail(300).reset_index(drop=True)
        x = np.arange(len(close))

        if self.indicator_state["EMA20"]:
            ax_price.plot(x, close.ewm(span=20).mean(), pen=pg.mkPen("#f6a500", width=1.2), name="EMA20")
        if self.indicator_state["EMA50"]:
            ax_price.plot(x, close.ewm(span=50).mean(), pen=pg.mkPen("#4ac6ff", width=1.2), name="EMA50")
        if self.indicator_state["SMA20"]:
            ax_price.plot(x, close.rolling(20).mean(), pen=pg.mkPen("#b4ff39", width=1.2), name="SMA20")
        if self.indicator_state["SMA50"]:
            ax_price.plot(x, close.rolling(50).mean(), pen=pg.mkPen("#f28bd3", width=1.2), name="SMA50")
        if self.indicator_state["BOLL"]:
            mid = close.rolling(20).mean()
            std = close.rolling(20).std()
            ax_price.plot(x, mid + 2 * std, pen=pg.mkPen("#9ea9b7", width=1.0))
            ax_price.plot(x, mid - 2 * std, pen=pg.mkPen("#9ea9b7", width=1.0))
        if self.indicator_state["VWAP"] and "Volume" in df.columns:
            vol = df["Volume"].tail(300).reset_index(drop=True).replace(0, np.nan)
            typical = (df["High"].tail(300).reset_index(drop=True) + df["Low"].tail(300).reset_index(drop=True) + close) / 3
            vwap = (typical * vol).cumsum() / vol.cumsum()
            ax_price.plot(x, vwap, pen=pg.mkPen("#ff8855", width=1.3), name="VWAP")

        row_idx = 1
        if self.indicator_state["MACD"]:
            ax_macd = self.chart_widget.addPlot(row=row_idx, col=0)
            ax_macd.showGrid(x=True, y=True, alpha=0.18)
            macd, macd_sig, hist = self.compute_macd(df.tail(300).reset_index(drop=True))
            ax_macd.plot(x, macd, pen=pg.mkPen("#00b8ff", width=1.1))
            ax_macd.plot(x, macd_sig, pen=pg.mkPen("#ff8a00", width=1.1))
            colors = ["#00d1b2" if h >= 0 else "#ff4d5a" for h in hist]
            for idx, h in enumerate(hist):
                ax_macd.addItem(pg.BarGraphItem(x=[idx], height=[h], width=0.6, brush=colors[idx]))
            row_idx += 1

        if self.indicator_state["RSI"]:
            ax_rsi = self.chart_widget.addPlot(row=row_idx, col=0)
            ax_rsi.showGrid(x=True, y=True, alpha=0.18)
            rsi = self.compute_rsi(df.tail(300).reset_index(drop=True))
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

    def export_financials(self):
        ticker = self.ticker_edit.text().strip().upper() or self.current_ticker
        try:
            tk = yfinance.Ticker(ticker)
            income = tk.financials
            balance = tk.balance_sheet
            cashflow = tk.cashflow
        except Exception as exc:
            QMessageBox.warning(self, "Error", f"Could not load financial statements: {exc}")
            return

        out_dir = os.path.join(CFG_FOLDER, "financials")
        os.makedirs(out_dir, exist_ok=True)

        files = {
            "income_statement": income,
            "balance_sheet": balance,
            "cash_flow": cashflow,
        }

        for name, df in files.items():
            file_path = os.path.join(out_dir, f"{ticker}_{name}.csv")
            if df is None or df.empty:
                pd.DataFrame({"info": ["No data from provider"]}).to_csv(file_path, index=False)
            else:
                df.to_csv(file_path)

        QMessageBox.information(self, "Done", f"Financial files saved to:\n{out_dir}")

    def load_universe(self, source_name):
        source_files = {
            "Nasdaq": "nasdaq.csv",
            "NYSE": "nyse.csv",
            "S&P 500": "sp500.csv",
            "Crypto": "Crypto (OPT Sharp Ratio).csv",
            "Forex": "forex.csv",
            "My list": "company_list.csv",
        }

        if source_name == "Top 12":
            return DEFAULT_UNIVERSE

        filename = source_files.get(source_name)
        if not filename:
            return DEFAULT_UNIVERSE

        path = os.path.join(CFG_FOLDER, filename)
        if not os.path.exists(path):
            return DEFAULT_UNIVERSE

        df = pd.read_csv(path)
        if "Symbol" in df.columns:
            return [str(x).strip().upper() for x in df["Symbol"].dropna().head(250)]
        return DEFAULT_UNIVERSE

    def open_screener(self):
        dialog = ScreenerWindow(self)
        dialog.exec_()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    pg.setConfigOptions(antialias=True, foreground="#d7deea", background="#0b111c")
    window = BloombergTerminalWindow()
    window.show()
    sys.exit(app.exec_())
