import os
import sys
import time
import json
import traceback
from datetime import datetime
from urllib import request, error

import numpy as np
import pandas as pd

os.environ.setdefault("PYQTGRAPH_QT_LIB", "PyQt5")
import pyqtgraph as pg
import yfinance
from PyQt5.QtCore import Qt, QTimer, QObject, QThread, pyqtSignal, pyqtSlot
from PyQt5.QtGui import QColor, QPainter, QPicture, QFont
from PyQt5.QtWidgets import (
    QAbstractItemView,
    QAction,
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QDockWidget,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMenu,
    QPlainTextEdit,
    QSpinBox,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSlider,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QTextBrowser,
    QScrollArea,
    QToolTip,
    QVBoxLayout,
    QWidget,
)

from config import Config
from glb import CFG_FOLDER

INTRADAY_7D = {"1m"}
INTRADAY_60D = {"2m", "5m", "15m", "30m", "60m", "90m", "1h"}
DEFAULT_UNIVERSE = [
    "AAPL", "MSFT", "NVDA", "AMZN", "META", "GOOGL", "TSLA", "AMD", "NFLX", "AVGO", "COST", "ADBE", "PEP", "QCOM", "CSCO", "INTC", "CMCSA", "AMGN", "TXN", "INTU", "AMAT", "BKNG", "ISRG", "ADP", "SBUX", "GILD", "MDLZ", "MU", "LRCX", "ADI", "PANW", "SNPS", "KLAC", "CDNS", "MELI", "MRVL", "CRWD", "ABNB", "ASML", "ORLY", "PYPL", "REGN", "VRTX", "MAR", "MNST", "CTAS", "IDXX", "KDP", "CSX", "NXPI", "PCAR", "ROST", "ODFL", "AEP", "EXC", "EA", "XEL", "PAYX", "WBD", "AZN", "BKR", "FTNT", "BIIB", "CPRT", "DLTR", "FANG", "FAST", "GEHC", "HON", "JD", "KHC", "LULU", "MCHP", "MRNA", "ORCL", "PDD", "TEAM", "TTWO", "UAL", "WBA", "ZM", "ZS", "DOCU", "SHOP", "UBER", "LYFT", "SQ", "RBLX", "COIN", "JPM", "BAC", "WFC", "C", "GS", "MS", "V", "MA", "AXP", "BLK", "SCHW", "USB", "PNC", "TFC", "BK", "STT", "AIG", "MET", "PRU", "ALL", "TRV", "CB", "PGR", "UNH", "JNJ", "PFE", "MRK", "ABBV", "LLY", "BMY", "TMO", "DHR", "ABT", "CVS", "CI", "HUM", "ISRG", "SYK", "BSX", "ZTS", "VRTX", "XOM", "CVX", "COP", "EOG", "SLB", "MPC", "PSX", "VLO", "OXY", "KMI", "WMB", "NEE", "DUK", "SO", "D", "AEP", "EXC", "XEL", "SRE", "PCG", "PEG", "ED", "AAL", "DAL", "LUV", "UAL", "RCL", "CCL", "NCLH", "DIS", "CMCSA", "T", "VZ", "TMUS", "KO", "PEP", "MCD", "SBUX", "NKE", "HD", "LOW", "COST", "WMT", "TGT", "AMZN", "EBAY", "ETSY", "MSTR", "RIOT", "MARA", "PLTR", "SNOW", "NET", "DDOG", "MDB", "OKTA", "CRM"
]
OPENAI_KEY_FILE = os.path.join(CFG_FOLDER, "openai_api_key.txt")
BACKTEST_DB_FILE = os.path.join(CFG_FOLDER, "optimized_backtests.json")
BACKTEST_RESULTS_DIR = os.path.join(CFG_FOLDER, "backtests")
STRATEGIES_FILE = os.path.join(CFG_FOLDER, "strategies.json")


def ensure_openai_key_file():
    os.makedirs(CFG_FOLDER, exist_ok=True)
    if not os.path.exists(OPENAI_KEY_FILE):
        with open(OPENAI_KEY_FILE, "w", encoding="utf-8") as fh:
            fh.write("# Put your key after =\n")
            fh.write("OPENAI_API_KEY=\n")


class CandlestickItem(pg.GraphicsObject):
    def __init__(self):
        super().__init__()
        self._data = []
        self._picture = None

    def set_data(self, data):
        self._data = data
        self._build_picture()
        self.update()

    def _build_picture(self):
        self._picture = QPicture()
        painter = QPainter(self._picture)
        width = 0.35
        for x, o, h, l, c in self._data:
            color = QColor("#00d1b2") if c >= o else QColor("#ff4d5a")
            painter.setPen(pg.mkPen(color, width=1))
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
        xs = [row[0] for row in self._data]
        lows = [row[3] for row in self._data]
        highs = [row[2] for row in self._data]
        return pg.QtCore.QRectF(min(xs) - 1, min(lows), max(xs) - min(xs) + 2, max(highs) - min(lows))


class FinancialStatementsWindow(QDialog):
    def __init__(self, parent, ticker):
        super().__init__(parent)
        self.parent_window = parent
        self.ticker = ticker
        self.setWindowTitle(f"{ticker} financial statements")
        self.resize(1200, 700)

        layout = QVBoxLayout(self)
        top = QHBoxLayout()

        self.freq_combo = QComboBox()
        self.freq_combo.addItems(["Annual", "Quarterly"])
        self.statement_combo = QComboBox()
        self.statement_combo.addItems(["Income Statement", "Balance Sheet", "Cash Flow"])
        self.load_btn = QPushButton("Load")
        self.load_btn.clicked.connect(self.load_statement)
        self.export_btn = QPushButton("Export CSV")
        self.export_btn.clicked.connect(self.export_statement)

        for w in [QLabel("Frequency"), self.freq_combo, QLabel("Statement"), self.statement_combo, self.load_btn, self.export_btn]:
            top.addWidget(w)
        top.addStretch(1)
        layout.addLayout(top)

        self.table = QTableWidget(0, 0)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        self.table.verticalHeader().setDefaultSectionSize(24)
        layout.addWidget(self.table)
        self.current_df = pd.DataFrame()

        self.setStyleSheet(
            """
            QDialog, QWidget { background: #0b0f14; color: #d7deea; }
            QLabel { color: #f6a500; font-weight: 700; }
            QComboBox, QPushButton { background: #1b2635; border: 1px solid #2f4057; padding: 4px; color: #f0f4fb; }
            QTableWidget { background: #111823; gridline-color: #2f4057; selection-background-color: #233247; color: #e5edf7; }
            QHeaderView::section { background: #172131; color: #f6a500; border: 1px solid #2f4057; padding: 4px; }
            """
        )
        self.table.setFont(QFont("Courier New", 10))

        self.load_statement()

    def get_statement_df(self):
        tk = yfinance.Ticker(self.ticker)
        freq = self.freq_combo.currentText()
        st = self.statement_combo.currentText()
        q = freq == "Quarterly"

        def safe(fn):
            try:
                return fn()
            except Exception:
                return pd.DataFrame()

        if st == "Income Statement":
            frame = safe(lambda: tk.get_income_stmt(freq="quarterly" if q else "yearly"))
            if frame is None or frame.empty:
                frame = getattr(tk, "quarterly_income_stmt", pd.DataFrame()) if q else getattr(tk, "income_stmt", pd.DataFrame())
            if frame is None or frame.empty:
                frame = tk.quarterly_financials if q else tk.financials
        elif st == "Balance Sheet":
            frame = safe(lambda: tk.get_balance_sheet(freq="quarterly" if q else "yearly"))
            if frame is None or frame.empty:
                frame = tk.quarterly_balance_sheet if q else tk.balance_sheet
        else:
            frame = safe(lambda: tk.get_cashflow(freq="quarterly" if q else "yearly"))
            if frame is None or frame.empty:
                frame = getattr(tk, "quarterly_cash_flow", pd.DataFrame()) if q else getattr(tk, "cash_flow", pd.DataFrame())
            if frame is None or frame.empty:
                frame = tk.quarterly_cashflow if q else tk.cashflow

        if frame is None or frame.empty:
            return pd.DataFrame()
        idx_dt = pd.to_datetime(frame.index, errors='coerce')
        col_dt = pd.to_datetime(frame.columns, errors='coerce')
        return frame.T if idx_dt.notna().sum() > col_dt.notna().sum() else frame

    def load_statement(self):
        try:
            df = self.get_statement_df()
        except Exception:
            df = pd.DataFrame()

        if df is None or df.empty:
            self.current_df = pd.DataFrame({"info": ["No data available"]})
        else:
            self.current_df = df.copy()
        self.render_table(self.current_df)

    def render_table(self, df):
        frame = df.reset_index().rename(columns={"index": "Metric"})
        frame.columns = [str(c) for c in frame.columns]
        self.table.setRowCount(len(frame))
        self.table.setColumnCount(len(frame.columns))
        self.table.setHorizontalHeaderLabels(list(frame.columns))
        for r in range(len(frame)):
            for c in range(len(frame.columns)):
                value = frame.iat[r, c]
                if c == 0:
                    txt = str(value)
                else:
                    num = pd.to_numeric(pd.Series([value]), errors='coerce').iloc[0]
                    txt = f"{num:,.0f}" if pd.notna(num) else str(value)
                item = QTableWidgetItem(txt)
                item.setTextAlignment(Qt.AlignVCenter | (Qt.AlignLeft if c == 0 else Qt.AlignRight))
                self.table.setItem(r, c, item)

    def export_statement(self):
        os.makedirs(CFG_FOLDER, exist_ok=True)
        name = self.statement_combo.currentText().replace(" ", "_").lower()
        freq = self.freq_combo.currentText().lower()
        default_path = os.path.join(CFG_FOLDER, f"{self.ticker}_{name}_{freq}.csv")
        path, _ = QFileDialog.getSaveFileName(self, "Export statement", default_path, "CSV (*.csv)")
        if not path:
            return
        self.current_df.to_csv(path)
        QMessageBox.information(self, "Saved", f"Saved to:\n{path}")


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
        num = int("".join(ch for ch in period if ch.isdigit()) or "0")
        unit = "".join(ch for ch in period if ch.isalpha()).lower()
        if unit == "d":
            return num
        if unit == "wk":
            return num * 7
        if unit == "mo":
            return num * 30
        if unit == "y":
            return num * 365
        return num

    def fetch_market_data(self, ticker, period, interval, force_refresh=False):
        period, interval = self.normalize_request(period, interval)
        key = (ticker, period, interval)
        now = time.time()
        ttl = 0 if force_refresh else 180
        if key in self.cache and now - self.cache[key][0] <= ttl:
            return self.cache[key][1].copy()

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

        self.cache[key] = (now, df.copy())
        return df

    @staticmethod
    def default_indicator_params():
        return {
            "ema_fast": 20,
            "ema_slow": 50,
            "sma_fast": 20,
            "sma_slow": 50,
            "rsi_period": 14,
            "rsi_buy": 35,
            "rsi_sell": 65,
            "macd_fast": 12,
            "macd_slow": 26,
            "macd_signal": 9,
            "stoch_k": 14,
            "stoch_d": 3,
            "atr_period": 14,
            "adx_period": 14,
        }

    def merge_indicator_params(self, custom=None):
        params = self.default_indicator_params()
        if isinstance(custom, dict):
            for key, value in custom.items():
                if key in params:
                    params[key] = value
        return params

    @staticmethod
    def compute_macd(df, fast=12, slow=26, signal=9):
        macd = df["Close"].ewm(span=fast, adjust=False).mean() - df["Close"].ewm(span=slow, adjust=False).mean()
        sig = macd.ewm(span=signal, adjust=False).mean()
        hist = macd - sig
        return macd, sig, hist

    @staticmethod
    def compute_rsi(df, period=14):
        d = df["Close"].diff()
        gain = d.clip(lower=0)
        loss = -d.clip(upper=0)
        avg_gain = gain.ewm(alpha=1 / period, min_periods=period, adjust=False).mean()
        avg_loss = loss.ewm(alpha=1 / period, min_periods=period, adjust=False).mean().replace(0, np.nan)
        rs = avg_gain / avg_loss
        return (100 - (100 / (1 + rs))).fillna(50)

    @staticmethod
    def compute_stochastic(df, k_period=14, d_period=3):
        low_min = df["Low"].rolling(k_period).min()
        high_max = df["High"].rolling(k_period).max()
        k = ((df["Close"] - low_min) / (high_max - low_min).replace(0, np.nan) * 100).fillna(50)
        d = k.rolling(d_period).mean().fillna(50)
        return k, d

    @staticmethod
    def compute_atr(df, period=14):
        prev_close = df["Close"].shift(1)
        tr = pd.concat([
            (df["High"] - df["Low"]).abs(),
            (df["High"] - prev_close).abs(),
            (df["Low"] - prev_close).abs(),
        ], axis=1).max(axis=1)
        return tr.ewm(alpha=1 / period, min_periods=period, adjust=False).mean().bfill()

    def compute_adx(self, df, period=14):
        high = df["High"]
        low = df["Low"]
        up_move = high.diff()
        down_move = -low.diff()
        plus_dm = np.where((up_move > down_move) & (up_move > 0), up_move, 0.0)
        minus_dm = np.where((down_move > up_move) & (down_move > 0), down_move, 0.0)
        atr = self.compute_atr(df, period=period).replace(0, np.nan)
        plus_di = pd.Series(plus_dm, index=df.index).ewm(alpha=1 / period, adjust=False).mean() / atr * 100
        minus_di = pd.Series(minus_dm, index=df.index).ewm(alpha=1 / period, adjust=False).mean() / atr * 100
        dx = ((plus_di - minus_di).abs() / (plus_di + minus_di).replace(0, np.nan) * 100).fillna(0)
        adx = dx.ewm(alpha=1 / period, adjust=False).mean().fillna(20)
        return adx, plus_di.fillna(0), minus_di.fillna(0)

    def line_signal(self, df):
        if len(df) < 90:
            return "NEUTRAL"

        hh = df["High"].tail(80).max()
        ll = df["Low"].tail(80).min()
        near = (hh - ll) * 0.015
        prev_close = df["Close"].iloc[-2]
        close = df["Close"].iloc[-1]
        high = df["High"].iloc[-1]
        low = df["Low"].iloc[-1]

        # bounce support / resistance
        if low <= ll + near and close > prev_close:
            return "BOUNCE_SUPPORT_BUY"
        if high >= hh - near and close < prev_close:
            return "BOUNCE_RESIST_SELL"

        # breakout
        if close > hh + near:
            return "BREAKOUT_BUY"
        if close < ll - near:
            return "BREAKDOWN_SELL"

        # fake breakout
        if high > hh + near and close < hh:
            return "FAKE_BREAKOUT_SELL"
        if low < ll - near and close > ll:
            return "FAKE_BREAKDOWN_BUY"

        return "NEUTRAL"

    def indicator_votes(self, df, params=None):
        if df.empty:
            return {}
        p = self.merge_indicator_params(params)
        close = df["Close"].iloc[-1]
        ema_fast = df["Close"].ewm(span=max(2, int(p["ema_fast"]))).mean().iloc[-1]
        ema_slow = df["Close"].ewm(span=max(3, int(p["ema_slow"]))).mean().iloc[-1]
        sma_fast = df["Close"].rolling(max(2, int(p["sma_fast"]))).mean().iloc[-1] if len(df) >= int(p["sma_fast"]) else np.nan
        sma_slow = df["Close"].rolling(max(3, int(p["sma_slow"]))).mean().iloc[-1] if len(df) >= int(p["sma_slow"]) else np.nan
        rsi = self.compute_rsi(df, period=max(2, int(p["rsi_period"]))).iloc[-1] if len(df) > 20 else np.nan
        macd, sig, _ = self.compute_macd(df, fast=max(2, int(p["macd_fast"])), slow=max(3, int(p["macd_slow"])), signal=max(2, int(p["macd_signal"])))
        stoch_k, stoch_d = self.compute_stochastic(df, k_period=max(3, int(p["stoch_k"])), d_period=max(2, int(p["stoch_d"])))
        atr = self.compute_atr(df, period=max(2, int(p["atr_period"])))
        adx, plus_di, minus_di = self.compute_adx(df, period=max(2, int(p["adx_period"])))
        atr_pct = (atr.iloc[-1] / close * 100) if close and not np.isnan(atr.iloc[-1]) else np.nan

        votes = {
            "EMA20": "BUY" if close > ema_fast else "SELL",
            "EMA50": "BUY" if close > ema_slow else "SELL",
            "SMA20": "BUY" if not np.isnan(sma_fast) and close > sma_fast else "SELL",
            "SMA50": "BUY" if not np.isnan(sma_slow) and close > sma_slow else "SELL",
            "RSI": "BUY" if not np.isnan(rsi) and rsi < float(p["rsi_buy"]) else "SELL" if not np.isnan(rsi) and rsi > float(p["rsi_sell"]) else "NEUTRAL",
            "MACD": "BUY" if macd.iloc[-1] > sig.iloc[-1] else "SELL",
            "STOCH": "BUY" if stoch_k.iloc[-1] < 20 and stoch_k.iloc[-1] > stoch_d.iloc[-1] else "SELL" if stoch_k.iloc[-1] > 80 and stoch_k.iloc[-1] < stoch_d.iloc[-1] else "NEUTRAL",
            "ATR": "BUY" if not np.isnan(atr_pct) and atr_pct > 1.0 and close > df["Close"].iloc[-2] else "SELL" if not np.isnan(atr_pct) and atr_pct > 1.0 and close < df["Close"].iloc[-2] else "NEUTRAL",
            "ADX": "BUY" if adx.iloc[-1] > 20 and plus_di.iloc[-1] > minus_di.iloc[-1] else "SELL" if adx.iloc[-1] > 20 and plus_di.iloc[-1] < minus_di.iloc[-1] else "NEUTRAL",
        }
        votes["LINE"] = self.line_signal(df)
        return votes

    def compute_signal(self, df, params=None):
        votes = self.indicator_votes(df, params=params)
        if not votes:
            return "NEUTRAL", ""

        score = 0
        for value in votes.values():
            if "BUY" in value:
                score += 1
            elif "SELL" in value:
                score -= 1

        main = "BUY" if score >= 2 else "SELL" if score <= -2 else "NEUTRAL"
        details = " | ".join([f"{k}:{v}" for k, v in votes.items()])
        return main, details

    def indicator_numeric_snapshot(self, df):
        if df is None or df.empty:
            return {}
        close = df["Close"]
        high = df["High"]
        low = df["Low"]
        macd, sig, hist = self.compute_macd(df)
        rsi = self.compute_rsi(df)
        st_k, st_d = self.compute_stochastic(df)
        atr = self.compute_atr(df)
        adx, pdi, mdi = self.compute_adx(df)
        top = float(high.tail(80).max()) if len(df) >= 80 else float(high.max())
        bottom = float(low.tail(80).min()) if len(df) >= 80 else float(low.min())
        slope = float(np.polyfit(np.arange(min(80, len(df))), close.tail(min(80, len(df))), 1)[0]) if len(df) >= 5 else 0.0
        return {
            "close": float(close.iloc[-1]),
            "ema20": float(close.ewm(span=20).mean().iloc[-1]),
            "ema50": float(close.ewm(span=50).mean().iloc[-1]),
            "sma20": float(close.rolling(20).mean().iloc[-1]) if len(df) >= 20 else None,
            "sma50": float(close.rolling(50).mean().iloc[-1]) if len(df) >= 50 else None,
            "rsi": float(rsi.iloc[-1]),
            "macd": float(macd.iloc[-1]),
            "macd_signal": float(sig.iloc[-1]),
            "macd_hist": float(hist.iloc[-1]),
            "stoch_k": float(st_k.iloc[-1]),
            "stoch_d": float(st_d.iloc[-1]),
            "atr": float(atr.iloc[-1]) if not np.isnan(atr.iloc[-1]) else None,
            "adx": float(adx.iloc[-1]),
            "plus_di": float(pdi.iloc[-1]),
            "minus_di": float(mdi.iloc[-1]),
            "line_top": top,
            "line_bottom": bottom,
            "trend_slope_80": slope,
        }

    @staticmethod
    def _annualization_factor(interval):
        mapping = {"1m": 252 * 390, "5m": 252 * 78, "15m": 252 * 26, "30m": 252 * 13, "1h": 252 * 6.5, "1d": 252, "1wk": 52, "1mo": 12}
        return mapping.get(interval, 252)

    def evaluate_strategy(self, df, signal_series, interval="1d"):
        if df.empty or len(df) < 30:
            return {"Return%": np.nan, "Sharpe": np.nan, "WinRate%": np.nan, "MaxDD%": np.nan, "Risk%": np.nan, "Trades": 0}
        signal = signal_series.reindex(df.index).fillna(0).astype(float)
        position = signal.replace(0, np.nan).ffill().fillna(0)
        ret = df["Close"].pct_change().fillna(0)
        strategy_ret = ret * position.shift(1).fillna(0)
        equity = (1 + strategy_ret).cumprod()
        ann = self._annualization_factor(interval)
        sharpe = 0.0
        if strategy_ret.std() > 1e-12:
            sharpe = float((strategy_ret.mean() / strategy_ret.std()) * np.sqrt(ann))
        max_dd = float((equity / equity.cummax() - 1).min())
        wins = int((strategy_ret > 0).sum())
        active = int((strategy_ret != 0).sum())
        winrate = (wins / active * 100.0) if active else 0.0
        trades = int((position.diff().abs() > 0).sum())
        total_return = float((equity.iloc[-1] - 1) * 100)
        risk = abs(max_dd) * 100
        return {
            "Return%": total_return,
            "Sharpe": sharpe,
            "WinRate%": winrate,
            "MaxDD%": max_dd * 100,
            "Risk%": risk,
            "Trades": trades,
        }

    def build_indicator_signal_series(self, df, indicator, params):
        c = df["Close"]
        if indicator == "EMA":
            fast = c.ewm(span=int(params["ema_fast"]), adjust=False).mean()
            slow = c.ewm(span=int(params["ema_slow"]), adjust=False).mean()
            return pd.Series(np.where(fast > slow, 1, -1), index=df.index)
        if indicator == "SMA":
            fast = c.rolling(int(params["sma_fast"])).mean()
            slow = c.rolling(int(params["sma_slow"])).mean()
            return pd.Series(np.where(fast > slow, 1, -1), index=df.index).fillna(0)
        if indicator == "RSI":
            rsi = self.compute_rsi(df, int(params["rsi_period"]))
            sig = pd.Series(0, index=df.index, dtype=float)
            sig[rsi < float(params["rsi_buy"])] = 1
            sig[rsi > float(params["rsi_sell"])] = -1
            return sig
        if indicator == "MACD":
            macd, sig, _ = self.compute_macd(df, int(params["macd_fast"]), int(params["macd_slow"]), int(params["macd_signal"]))
            return pd.Series(np.where(macd > sig, 1, -1), index=df.index)
        if indicator == "STOCH":
            k, d = self.compute_stochastic(df, int(params["stoch_k"]), int(params["stoch_d"]))
            sig = pd.Series(0, index=df.index, dtype=float)
            sig[(k < 20) & (k > d)] = 1
            sig[(k > 80) & (k < d)] = -1
            return sig
        if indicator == "ADX":
            adx, pdi, mdi = self.compute_adx(df, int(params["adx_period"]))
            sig = pd.Series(0, index=df.index, dtype=float)
            sig[(adx > 20) & (pdi > mdi)] = 1
            sig[(adx > 20) & (pdi < mdi)] = -1
            return sig
        if indicator == "ATR":
            atr = self.compute_atr(df, int(params["atr_period"]))
            ret = df["Close"].pct_change().fillna(0)
            sig = pd.Series(0, index=df.index, dtype=float)
            sig[(atr > atr.rolling(20).mean()) & (ret > 0)] = 1
            sig[(atr > atr.rolling(20).mean()) & (ret < 0)] = -1
            return sig.fillna(0)
        return pd.Series(0, index=df.index, dtype=float)

    def load_backtest_db(self):
        if not os.path.exists(BACKTEST_DB_FILE):
            return {}
        try:
            with open(BACKTEST_DB_FILE, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            return data if isinstance(data, dict) else {}
        except Exception:
            return {}

    def save_backtest_db(self, db):
        os.makedirs(CFG_FOLDER, exist_ok=True)
        with open(BACKTEST_DB_FILE, "w", encoding="utf-8") as fh:
            json.dump(db, fh, ensure_ascii=False, indent=2)

    def get_optimized_record(self, ticker, period, interval):
        db = self.load_backtest_db()
        return db.get(f"{ticker}|{period}|{interval}")

    def compute_backtest_score(self, metrics, objective):
        score = (
            metrics.get("Return%", 0.0) * float(objective.get("w_return", 1.0))
            + metrics.get("Sharpe", 0.0) * float(objective.get("w_sharpe", 1.0))
            + metrics.get("WinRate%", 0.0) * float(objective.get("w_winrate", 0.5))
            - metrics.get("Risk%", 0.0) * float(objective.get("w_risk", 0.7))
        )
        constraints_ok = (
            metrics.get("Return%", -1e9) >= float(objective.get("min_return", -1e9))
            and metrics.get("Sharpe", -1e9) >= float(objective.get("min_sharpe", -1e9))
            and metrics.get("WinRate%", -1e9) >= float(objective.get("min_winrate", -1e9))
            and metrics.get("Risk%", 1e9) <= float(objective.get("max_risk", 1e9))
        )
        return score if constraints_ok else -1e12

    def run_backtest_optimization(self, ticker, period, interval, objective):
        df = self.fetch_market_data(ticker, period, interval, force_refresh=False)
        if df.empty or len(df) < 120:
            return [], None

        param_sets = []
        for f in (8, 12, 20):
            for s in (21, 34, 50, 80):
                if f < s:
                    param_sets.append(("EMA", {"ema_fast": f, "ema_slow": s}))
        for f in (10, 20, 30):
            for s in (50, 100, 150):
                if f < s:
                    param_sets.append(("SMA", {"sma_fast": f, "sma_slow": s}))
        for rp in (7, 14, 21):
            for rb, rs in ((30, 70), (35, 65), (40, 60)):
                param_sets.append(("RSI", {"rsi_period": rp, "rsi_buy": rb, "rsi_sell": rs}))
        for mf in (8, 12):
            for ms in (21, 26, 35):
                for sg in (7, 9, 12):
                    if mf < ms:
                        param_sets.append(("MACD", {"macd_fast": mf, "macd_slow": ms, "macd_signal": sg}))
        for kp in (9, 14, 21):
            for dp in (3, 5):
                if dp < kp:
                    param_sets.append(("STOCH", {"stoch_k": kp, "stoch_d": dp}))
        for ap in (10, 14, 21):
            param_sets.append(("ADX", {"adx_period": ap}))
            param_sets.append(("ATR", {"atr_period": ap}))

        results = []
        best = None
        best_score = -1e18
        base = self.default_indicator_params()
        for indicator, override in param_sets:
            params = dict(base)
            params.update(override)
            sig_series = self.build_indicator_signal_series(df, indicator, params)
            metrics = self.evaluate_strategy(df, sig_series, interval=interval)
            score = self.compute_backtest_score(metrics, objective)
            row = {
                "Ticker": ticker,
                "Period": period,
                "Interval": interval,
                "Indicator": indicator,
                "Score": score,
                **metrics,
                "Params": json.dumps(override, ensure_ascii=False),
            }
            results.append(row)
            if score > best_score:
                best_score = score
                best = row

        os.makedirs(BACKTEST_RESULTS_DIR, exist_ok=True)
        out_path = os.path.join(BACKTEST_RESULTS_DIR, f"{ticker}_{period}_{interval}_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.csv")
        pd.DataFrame(results).sort_values("Score", ascending=False).to_csv(out_path, index=False)

        db = self.load_backtest_db()
        db[f"{ticker}|{period}|{interval}"] = {
            "best_indicator": best.get("Indicator") if best else None,
            "best_score": best.get("Score") if best else None,
            "metrics": {k: best.get(k) for k in ["Return%", "Sharpe", "WinRate%", "MaxDD%", "Risk%", "Trades"]} if best else {},
            "params": json.loads(best.get("Params")) if best and best.get("Params") else {},
            "updated_at": datetime.utcnow().isoformat(),
            "results_file": out_path,
            "objective": objective,
        }
        self.save_backtest_db(db)
        return results, db[f"{ticker}|{period}|{interval}"]

    def compute_line_entry_points(self, df):
        if len(df) < 100:
            return [], []

        buy_points = []
        sell_points = []
        for i in range(80, len(df)):
            chunk = df.iloc[: i + 1]
            ls = self.line_signal(chunk)
            price = chunk["Close"].iloc[-1]
            if "BUY" in ls:
                buy_points.append((i, price, ls))
            elif "SELL" in ls:
                sell_points.append((i, price, ls))
        return buy_points, sell_points


# ---------------------------------------------------------------------------
# Strategy persistence layer (no SQL — plain JSON file)
# ---------------------------------------------------------------------------

class StrategyManager:
    """Static helpers to create/load/save/delete user-defined strategies."""

    @staticmethod
    def load_all() -> dict:
        try:
            with open(STRATEGIES_FILE, "r", encoding="utf-8") as fh:
                return json.load(fh)
        except Exception:
            return {}

    @staticmethod
    def save_all(strategies: dict) -> None:
        try:
            os.makedirs(CFG_FOLDER, exist_ok=True)
            with open(STRATEGIES_FILE, "w", encoding="utf-8") as fh:
                json.dump(strategies, fh, indent=2)
        except Exception:
            pass

    @staticmethod
    def get(name: str) -> dict:
        return StrategyManager.load_all().get(name)

    @staticmethod
    def create(name: str, description: str, indicator_params: dict,
               entry_conditions: dict, exit_conditions: dict) -> dict:
        strategies = StrategyManager.load_all()
        s = {
            "name": name,
            "description": description,
            "indicator_params": indicator_params,
            "entry_conditions": entry_conditions,
            "exit_conditions": exit_conditions,
            "created_at": datetime.now().isoformat(),
        }
        strategies[name] = s
        StrategyManager.save_all(strategies)
        return s

    @staticmethod
    def delete(name: str) -> bool:
        strategies = StrategyManager.load_all()
        if name in strategies:
            del strategies[name]
            StrategyManager.save_all(strategies)
            return True
        return False

    @staticmethod
    def list_names() -> list:
        return sorted(StrategyManager.load_all().keys())


# ---------------------------------------------------------------------------
# Strategy editor dialog
# ---------------------------------------------------------------------------

_BLOOMBERG_DARK = """
    QWidget { background:#0b0f14; color:#d7deea; font-family:'Segoe UI',sans-serif; font-size:13px; }
    QLineEdit,QSpinBox,QDoubleSpinBox,QComboBox,QPlainTextEdit {
        background:#101822; border:1px solid #1e3050; color:#d7deea; padding:4px; border-radius:3px; }
    QPushButton {
        background:#132135; border:1px solid #1e3050; color:#f6a500; padding:5px 14px;
        border-radius:3px; font-weight:bold; }
    QPushButton:hover { background:#1a2e48; }
    QLabel { color:#8899aa; }
    QTableWidget { background:#101822; gridline-color:#1e3050; color:#d7deea; }
    QHeaderView::section { background:#0b0f14; color:#f6a500; padding:4px; border:1px solid #1e3050; }
    QTextBrowser,QTextEdit { background:#101822; border:1px solid #1e3050; color:#d7deea; }
    QScrollBar:vertical { background:#0b0f14; width:8px; }
    QScrollBar::handle:vertical { background:#1e3050; border-radius:4px; }
    QDockWidget { titlebar-close-icon: none; color:#f6a500; }
    QDockWidget::title { background:#0b1520; padding:4px; color:#f6a500; font-weight:bold; }
    QSlider::groove:horizontal { background:#1e3050; height:4px; border-radius:2px; }
    QSlider::handle:horizontal { background:#f6a500; width:12px; height:12px;
        margin:-4px 0; border-radius:6px; }
"""


class StrategyEditorDialog(QDialog):
    """Create or edit a named trading strategy (saved to strategies.json)."""

    def __init__(self, parent, strategy: dict = None):
        super().__init__(parent)
        self._existing = strategy
        self.setWindowTitle("Strategy Editor")
        self.resize(500, 560)
        self._build_ui()
        self.setStyleSheet(_BLOOMBERG_DARK)
        if strategy:
            self._populate(strategy)

    def _build_ui(self):
        main = QVBoxLayout(self)
        form = QFormLayout()

        self.name_edit = QLineEdit()
        self.desc_edit = QPlainTextEdit(); self.desc_edit.setMaximumHeight(60)
        form.addRow("Name", self.name_edit)
        form.addRow("Description", self.desc_edit)

        # Indicator params
        self.rsi_period = QSpinBox(); self.rsi_period.setRange(2, 50); self.rsi_period.setValue(14)
        self.rsi_ob = QSpinBox(); self.rsi_ob.setRange(50, 95); self.rsi_ob.setValue(70)
        self.rsi_os = QSpinBox(); self.rsi_os.setRange(5, 50); self.rsi_os.setValue(30)
        self.macd_fast = QSpinBox(); self.macd_fast.setRange(2, 30); self.macd_fast.setValue(12)
        self.macd_slow = QSpinBox(); self.macd_slow.setRange(5, 60); self.macd_slow.setValue(26)
        self.macd_sig = QSpinBox(); self.macd_sig.setRange(2, 20); self.macd_sig.setValue(9)
        self.ema_fast = QSpinBox(); self.ema_fast.setRange(2, 50); self.ema_fast.setValue(20)
        self.ema_slow = QSpinBox(); self.ema_slow.setRange(5, 200); self.ema_slow.setValue(50)
        self.stoch_k = QSpinBox(); self.stoch_k.setRange(2, 30); self.stoch_k.setValue(14)
        self.adx_period = QSpinBox(); self.adx_period.setRange(2, 30); self.adx_period.setValue(14)

        for label, widget in [
            ("RSI Period", self.rsi_period), ("RSI Overbought", self.rsi_ob),
            ("RSI Oversold", self.rsi_os), ("MACD Fast", self.macd_fast),
            ("MACD Slow", self.macd_slow), ("MACD Signal", self.macd_sig),
            ("EMA Fast", self.ema_fast), ("EMA Slow", self.ema_slow),
            ("Stochastic K", self.stoch_k), ("ADX Period", self.adx_period),
        ]:
            form.addRow(label, widget)

        # Entry/exit conditions
        self.min_buy_votes = QSpinBox(); self.min_buy_votes.setRange(1, 10); self.min_buy_votes.setValue(3)
        self.min_sell_votes = QSpinBox(); self.min_sell_votes.setRange(1, 10); self.min_sell_votes.setValue(3)
        self.req_signal = QComboBox(); self.req_signal.addItems(["Any", "BUY", "SELL", "NEUTRAL"])
        form.addRow("Min Buy Votes", self.min_buy_votes)
        form.addRow("Min Sell Votes", self.min_sell_votes)
        form.addRow("Required Signal", self.req_signal)

        main.addLayout(form)

        btns = QHBoxLayout()
        save_btn = QPushButton("Save Strategy"); save_btn.clicked.connect(self._save)
        cancel_btn = QPushButton("Cancel"); cancel_btn.clicked.connect(self.reject)
        btns.addWidget(save_btn); btns.addWidget(cancel_btn)
        main.addLayout(btns)

    def _populate(self, s: dict):
        self.name_edit.setText(s.get("name", ""))
        self.desc_edit.setPlainText(s.get("description", ""))
        p = s.get("indicator_params", {})
        self.rsi_period.setValue(p.get("rsi_period", 14))
        self.rsi_ob.setValue(p.get("rsi_overbought", 70))
        self.rsi_os.setValue(p.get("rsi_oversold", 30))
        self.macd_fast.setValue(p.get("macd_fast", 12))
        self.macd_slow.setValue(p.get("macd_slow", 26))
        self.macd_sig.setValue(p.get("macd_signal", 9))
        self.ema_fast.setValue(p.get("ema_fast", 20))
        self.ema_slow.setValue(p.get("ema_slow", 50))
        self.stoch_k.setValue(p.get("stoch_k", 14))
        self.adx_period.setValue(p.get("adx_period", 14))
        ec = s.get("entry_conditions", {})
        xc = s.get("exit_conditions", {})
        self.min_buy_votes.setValue(ec.get("min_buy_votes", 3))
        self.min_sell_votes.setValue(xc.get("min_sell_votes", 3))
        req = ec.get("required_signal", "Any")
        idx = self.req_signal.findText(req)
        if idx >= 0:
            self.req_signal.setCurrentIndex(idx)

    def get_strategy_dict(self) -> dict:
        return {
            "name": self.name_edit.text().strip(),
            "description": self.desc_edit.toPlainText().strip(),
            "indicator_params": {
                "rsi_period": self.rsi_period.value(),
                "rsi_overbought": self.rsi_ob.value(),
                "rsi_oversold": self.rsi_os.value(),
                "macd_fast": self.macd_fast.value(),
                "macd_slow": self.macd_slow.value(),
                "macd_signal": self.macd_sig.value(),
                "ema_fast": self.ema_fast.value(),
                "ema_slow": self.ema_slow.value(),
                "stoch_k": self.stoch_k.value(),
                "adx_period": self.adx_period.value(),
            },
            "entry_conditions": {
                "min_buy_votes": self.min_buy_votes.value(),
                "required_signal": self.req_signal.currentText(),
            },
            "exit_conditions": {
                "min_sell_votes": self.min_sell_votes.value(),
            },
        }

    def _save(self):
        s = self.get_strategy_dict()
        if not s["name"]:
            QMessageBox.warning(self, "Validation", "Strategy name cannot be empty.")
            return
        StrategyManager.create(
            s["name"], s["description"], s["indicator_params"],
            s["entry_conditions"], s["exit_conditions"],
        )
        self.accept()


# ---------------------------------------------------------------------------
# Watchlist widget (used as a QDockWidget inside BloombergTerminalWindow)
# ---------------------------------------------------------------------------

class WatchlistWidget(QWidget):
    ticker_selected = pyqtSignal(str)

    def __init__(self, parent_window):
        super().__init__()
        self._parent = parent_window
        self._tickers: list = list(parent_window.config.watchlist_tickers)
        self._price_data: dict = {}
        self._build_ui()
        self.setStyleSheet(_BLOOMBERG_DARK)

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._update_prices)
        self._timer.start(30000)
        QTimer.singleShot(0, self._update_prices)

    # ------------------------------------------------------------------
    def _build_ui(self):
        vl = QVBoxLayout(self)
        vl.setContentsMargins(4, 4, 4, 4)

        # Add ticker bar
        top = QHBoxLayout()
        self._add_edit = QLineEdit(); self._add_edit.setPlaceholderText("Add ticker…")
        self._add_edit.returnPressed.connect(self._add_ticker)
        add_btn = QPushButton("Add"); add_btn.clicked.connect(self._add_ticker)
        top.addWidget(self._add_edit, 1); top.addWidget(add_btn)
        vl.addLayout(top)

        # Table
        self._table = QTableWidget(0, 5)
        self._table.setHorizontalHeaderLabels(["Symbol", "Price", "Chg%", "Volume", "Market Cap"])
        self._table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self._table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self._table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self._table.setAlternatingRowColors(True)
        self._table.setContextMenuPolicy(Qt.CustomContextMenu)
        self._table.customContextMenuRequested.connect(self._context_menu)
        self._table.cellClicked.connect(self._on_click)
        vl.addWidget(self._table)

    # ------------------------------------------------------------------
    def _save(self):
        self._parent.config.watchlist_tickers = list(self._tickers)
        self._parent.config.update()

    def _add_ticker(self):
        sym = self._add_edit.text().strip().upper()
        if not sym or sym in self._tickers:
            return
        self._tickers.append(sym)
        self._save()
        self._add_edit.clear()
        QTimer.singleShot(0, self._update_prices)

    def _remove_ticker(self, sym: str):
        if sym in self._tickers:
            self._tickers.remove(sym)
            self._save()
            self._refresh_table()

    # ------------------------------------------------------------------
    def _update_prices(self):
        for sym in list(self._tickers):
            try:
                info = self._parent.fetch_ticker_info(sym)
                price = info.get("regularMarketPrice") or info.get("currentPrice") or 0.0
                prev = info.get("regularMarketPreviousClose") or info.get("previousClose") or price
                vol = info.get("regularMarketVolume") or info.get("volume") or 0
                mcap = info.get("marketCap") or 0
                chg_pct = ((price - prev) / prev * 100) if prev else 0.0
                self._price_data[sym] = {"price": price, "chg_pct": chg_pct,
                                         "volume": vol, "mcap": mcap}
            except Exception:
                pass
        self._refresh_table()

    def _refresh_table(self):
        self._table.setRowCount(len(self._tickers))
        for row, sym in enumerate(self._tickers):
            d = self._price_data.get(sym, {})
            price = d.get("price", 0.0)
            chg = d.get("chg_pct", 0.0)
            vol = d.get("volume", 0)
            mcap = d.get("mcap", 0)

            def _item(txt, color=None):
                it = QTableWidgetItem(str(txt))
                it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                if color:
                    it.setForeground(QColor(color))
                return it

            self._table.setItem(row, 0, QTableWidgetItem(sym))
            self._table.setItem(row, 1, _item(f"{price:.2f}" if price else "—"))
            chg_color = "#00d1b2" if chg >= 0 else "#ff4d5a"
            self._table.setItem(row, 2, _item(f"{chg:+.2f}%" if price else "—", chg_color))
            self._table.setItem(row, 3, _item(f"{vol:,}" if vol else "—"))
            self._table.setItem(row, 4, _item(
                f"{mcap/1e9:.1f}B" if mcap >= 1e9 else (f"{mcap/1e6:.0f}M" if mcap else "—")
            ))

    # ------------------------------------------------------------------
    def _on_click(self, row: int, _col: int):
        sym_item = self._table.item(row, 0)
        if sym_item:
            self.ticker_selected.emit(sym_item.text())

    def _context_menu(self, pos):
        row = self._table.rowAt(pos.y())
        if row < 0:
            return
        sym = self._table.item(row, 0).text() if self._table.item(row, 0) else None
        if not sym:
            return
        menu = QMenu(self)
        menu.addAction(f"Remove {sym}", lambda: self._remove_ticker(sym))
        menu.addAction(f"Open Chart for {sym}", lambda: self.ticker_selected.emit(sym))
        menu.exec_(self._table.viewport().mapToGlobal(pos))


class StockDetailsWindow(QMainWindow, MarketDataMixin):
    def __init__(self, parent, ticker, period="1y", interval="1d"):
        super().__init__(parent)
        self.cache = parent.cache
        self.ticker = ticker
        self.period = period
        self.interval = interval
        self.setWindowTitle(f"{ticker} | Chart + Company profile")
        self.resize(1500, 920)

        root = QWidget(); self.setCentralWidget(root)
        layout = QHBoxLayout(root)
        split = QSplitter(Qt.Horizontal)
        layout.addWidget(split)

        left = QWidget(); ll = QVBoxLayout(left)
        self.chart_widget = pg.GraphicsLayoutWidget(); self.chart_widget.setBackground("#0b111c")
        ll.addWidget(self.chart_widget)

        right = QWidget(); rl = QVBoxLayout(right)
        self.profile = QTextBrowser()
        self.chat_history = QTextBrowser()
        self.chat_input = QLineEdit()
        self.chat_send = QPushButton("Ask AI")
        self.chat_send.clicked.connect(self.ask_ai)
        self.fs_btn = QPushButton("Open Financial Statements (Annual/Quarterly)")
        self.fs_btn.clicked.connect(self.open_financial_statements)
        rl.addWidget(QLabel("Profile")); rl.addWidget(self.profile, 2)
        rl.addWidget(QLabel("AI chat (company + reports + indicators)")); rl.addWidget(self.chat_history, 2)
        rl.addWidget(self.chat_input)
        rl.addWidget(self.chat_send)
        rl.addWidget(self.fs_btn)

        split.addWidget(left); split.addWidget(right); split.setSizes([1050, 430])

        self._theme()
        self.load_data()

    def _theme(self):
        self.setStyleSheet(
            """
            QMainWindow, QWidget { background: #0b0f14; color: #d7deea; font-size: 11pt; }
            QLabel { color: #f6a500; font-weight: 600; }
            QTextBrowser { background: #111823; border: 1px solid #263445; border-radius: 4px; padding: 6px; }
            QPushButton { background: #1b2635; border: 1px solid #2f4057; border-radius: 4px; padding: 7px; color: #f0f4fb; }
            QPushButton:hover { background: #233247; }
            """
        )

    def load_data(self):
        df = self.fetch_market_data(self.ticker, self.period, self.interval, force_refresh=True)
        if not df.empty:
            self.render_chart(df)
        self.render_profile()

    def render_chart(self, df):
        self.chart_widget.clear()
        df = df.tail(300).copy().reset_index(drop=True)
        x = np.arange(len(df))

        ax_price = self.chart_widget.addPlot(row=0, col=0); ax_price.showGrid(x=True, y=True, alpha=0.2)
        candles = CandlestickItem()
        candles.set_data([(i, float(r.Open), float(r.High), float(r.Low), float(r.Close)) for i, r in df.iterrows()])
        ax_price.addItem(candles)

        close, high, low, vol = df["Close"], df["High"], df["Low"], df["Volume"].fillna(0)
        ax_price.plot(x, close.ewm(span=20).mean(), pen=pg.mkPen("#f6a500", width=1.2))
        ax_price.plot(x, close.ewm(span=50).mean(), pen=pg.mkPen("#4ac6ff", width=1.2))

        # trendline/corridor/range
        top = high.tail(80).max(); bottom = low.tail(80).min(); mid = (top + bottom) / 2
        ax_price.addLine(y=top, pen=pg.mkPen("#ff4d5a", width=1.1, style=Qt.DashLine))
        ax_price.addLine(y=bottom, pen=pg.mkPen("#00d1b2", width=1.1, style=Qt.DashLine))
        ax_price.addLine(y=mid, pen=pg.mkPen("#9ea9b7", width=1.0, style=Qt.DotLine))
        slope, intercept = np.polyfit(x[-80:], close.tail(80), 1)
        ax_price.plot(x, slope * x + intercept, pen=pg.mkPen("#c48bff", width=1.0))

        # entry points from selected indicators/signals
        buy_pts, sell_pts = self.compute_line_entry_points(df)
        for x_pos, y_pos, _ in buy_pts:
            arrow = pg.ArrowItem(pos=(x_pos, y_pos), angle=-90, headLen=12, tailLen=10, brush="#00d1b2", pen=pg.mkPen("#00d1b2"))
            ax_price.addItem(arrow)
        for x_pos, y_pos, _ in sell_pts:
            arrow = pg.ArrowItem(pos=(x_pos, y_pos), angle=90, headLen=12, tailLen=10, brush="#ff4d5a", pen=pg.mkPen("#ff4d5a"))
            ax_price.addItem(arrow)

        ax_vol = self.chart_widget.addPlot(row=1, col=0); ax_vol.showGrid(x=True, y=True, alpha=0.15)
        vol_colors = ["#00d1b2" if c >= o else "#ff4d5a" for c, o in zip(df["Close"], df["Open"])]
        for i, v in enumerate(vol):
            ax_vol.addItem(pg.BarGraphItem(x=[i], height=[float(v)], width=0.7, brush=vol_colors[i]))

        macd, sig, hist = self.compute_macd(df)
        ax_macd = self.chart_widget.addPlot(row=2, col=0); ax_macd.showGrid(x=True, y=True, alpha=0.15)
        ax_macd.plot(x, macd, pen=pg.mkPen("#00b8ff", width=1.1))
        ax_macd.plot(x, sig, pen=pg.mkPen("#ff8a00", width=1.1))
        for i, h in enumerate(hist):
            ax_macd.addItem(pg.BarGraphItem(x=[i], height=[float(h)], width=0.6, brush="#00d1b2" if h >= 0 else "#ff4d5a"))

        rsi = self.compute_rsi(df)
        ax_rsi = self.chart_widget.addPlot(row=3, col=0); ax_rsi.showGrid(x=True, y=True, alpha=0.15)
        ax_rsi.plot(x, rsi, pen=pg.mkPen("#9f7fff", width=1.1))
        ax_rsi.addLine(y=70, pen=pg.mkPen("#ff4d5a", style=Qt.DashLine))
        ax_rsi.addLine(y=30, pen=pg.mkPen("#00d1b2", style=Qt.DashLine))

        self.chart_widget.ci.layout.setRowStretchFactor(0, 4)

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
            f"MarketCap: {info.get('marketCap', 'n/a')}",
            f"EnterpriseValue: {info.get('enterpriseValue', 'n/a')}",
            f"PE / FwdPE: {info.get('trailingPE', 'n/a')} / {info.get('forwardPE', 'n/a')}",
            f"PB / PS: {info.get('priceToBook', 'n/a')} / {info.get('priceToSalesTrailing12Months', 'n/a')}",
            f"ROE / ROA: {info.get('returnOnEquity', 'n/a')} / {info.get('returnOnAssets', 'n/a')}",
            f"Debt/Equity: {info.get('debtToEquity', 'n/a')}",
            f"Current ratio: {info.get('currentRatio', 'n/a')}",
            f"Quick ratio: {info.get('quickRatio', 'n/a')}",
            f"Institutional ownership: {info.get('heldPercentInstitutions', 'n/a')}",
            f"Recommendation: {info.get('recommendationKey', 'n/a')} ({info.get('numberOfAnalystOpinions', 'n/a')} analysts)",
            "",
            "Business summary:",
            info.get('longBusinessSummary', 'No profile data'),
        ]
        self.profile.setText("\n".join(map(str, lines)))

    def _read_openai_key(self):
        env_key = os.environ.get("OPENAI_API_KEY", "").strip()
        if env_key:
            return env_key

        ensure_openai_key_file()
        with open(OPENAI_KEY_FILE, "r", encoding="utf-8") as fh:
            for raw in fh:
                line = raw.strip()
                if not line or line.startswith("#"):
                    continue
                if line.upper().startswith("OPENAI_API_KEY") and "=" in line:
                    value = line.split("=", 1)[1].strip().strip('"').strip("'")
                    return value
                if line.startswith("sk-"):
                    return line
        return ""

    def _json_safe(self, obj):
        if isinstance(obj, dict):
            safe = {}
            for k, v in obj.items():
                safe[str(k)] = self._json_safe(v)
            return safe
        if isinstance(obj, (list, tuple, set)):
            return [self._json_safe(x) for x in obj]
        if isinstance(obj, (np.generic,)):
            return obj.item()
        return obj

    def _build_ai_context(self):
        df = self.fetch_market_data(self.ticker, self.period, self.interval, force_refresh=False)
        info = {}
        try:
            info = yfinance.Ticker(self.ticker).info
        except Exception:
            pass

        votes = self.indicator_votes(df) if not df.empty else {}
        indicator_values = self.indicator_numeric_snapshot(df) if not df.empty else {}
        line_sig = self.line_signal(df) if not df.empty else "NEUTRAL"
        line_top = float(df["High"].tail(80).max()) if not df.empty and len(df) >= 80 else None
        line_bot = float(df["Low"].tail(80).min()) if not df.empty and len(df) >= 80 else None

        # compact statements context + derived report metrics
        try:
            tk = yfinance.Ticker(self.ticker)
            fin_fr = getattr(tk, "income_stmt", pd.DataFrame())
            bal_fr = getattr(tk, "balance_sheet", pd.DataFrame())
            cf_fr = getattr(tk, "cash_flow", pd.DataFrame())
            if fin_fr is None or fin_fr.empty:
                fin_fr = tk.financials
            if bal_fr is None or bal_fr.empty:
                bal_fr = tk.balance_sheet
            if cf_fr is None or cf_fr.empty:
                cf_fr = tk.cashflow

            def normalize(fr):
                if fr is None or fr.empty:
                    return pd.DataFrame()
                idx_dt = pd.to_datetime(fr.index, errors='coerce')
                col_dt = pd.to_datetime(fr.columns, errors='coerce')
                return fr.T if idx_dt.notna().sum() > col_dt.notna().sum() else fr

            fin_fr = normalize(fin_fr)
            bal_fr = normalize(bal_fr)
            cf_fr = normalize(cf_fr)

            fin_raw = fin_fr.head(15).to_dict() if not fin_fr.empty else {}
            bal_raw = bal_fr.head(15).to_dict() if not bal_fr.empty else {}
            cf_raw = cf_fr.head(15).to_dict() if not cf_fr.empty else {}
            fin = self._json_safe(fin_raw)
            bal = self._json_safe(bal_raw)
            cf = self._json_safe(cf_raw)

            def row(fr, names):
                if fr is None or fr.empty:
                    return pd.Series(dtype=float)
                norm = {"".join(ch for ch in str(i).lower() if ch.isalnum()): i for i in fr.index}
                for nm in names:
                    key = nm if nm in fr.index else norm.get("".join(ch for ch in nm.lower() if ch.isalnum()))
                    if key in fr.index:
                        s = pd.to_numeric(fr.loc[key], errors='coerce')
                        s.index = pd.to_datetime(s.index, errors='coerce')
                        return s.dropna().sort_index()
                return pd.Series(dtype=float)

            rev = row(fin_fr, ["Total Revenue", "Revenue", "Operating Revenue"])
            ni = row(fin_fr, ["Net Income", "Net Income Common Stockholders"])
            ocf = row(cf_fr, ["Operating Cash Flow", "Cash Flow From Continuing Operating Activities"])
            capex = row(cf_fr, ["Capital Expenditure", "Capital Expenditures", "Purchase Of Property Plant And Equipment"])
            fcf = ocf + capex if not ocf.empty and not capex.empty else pd.Series(dtype=float)
            derived = {
                "revenue_last": float(rev.iloc[-1]) if len(rev) else None,
                "revenue_yoy_pct": float(rev.pct_change().iloc[-1] * 100) if len(rev) > 1 else None,
                "net_income_last": float(ni.iloc[-1]) if len(ni) else None,
                "net_income_yoy_pct": float(ni.pct_change().iloc[-1] * 100) if len(ni) > 1 else None,
                "free_cash_flow_last": float(fcf.iloc[-1]) if len(fcf) else None,
            }
        except Exception:
            fin, bal, cf, derived = {}, {}, {}, {}

        context = {
            "ticker": self.ticker,
            "price_last": float(df["Close"].iloc[-1]) if not df.empty else None,
            "info": {
                "sector": info.get("sector"),
                "industry": info.get("industry"),
                "marketCap": info.get("marketCap"),
                "trailingPE": info.get("trailingPE"),
                "forwardPE": info.get("forwardPE"),
                "recommendationKey": info.get("recommendationKey"),
            },
            "indicator_votes": votes,
            "indicator_values": indicator_values,
            "line_signal": line_sig,
            "line_coords": {"top": line_top, "bottom": line_bot},
            "trend_behavior": "uptrend" if indicator_values.get("trend_slope_80", 0) > 0 else "downtrend",
            "financials": fin,
            "balance_sheet": bal,
            "cash_flow": cf,
            "derived_financials": self._json_safe(derived),
        }
        return self._json_safe(context)

    def ask_ai(self):
        user_prompt = self.chat_input.text().strip()
        if not user_prompt:
            return

        api_key = self._read_openai_key()
        if not api_key or api_key in {"sk-", "sk-..."}:
            self.chat_history.append(
                f"[System] Invalid API key. Put OPENAI_API_KEY=sk-... in {OPENAI_KEY_FILE} or set env OPENAI_API_KEY"
            )
            return

        context = self._build_ai_context()
        payload = {
            "model": "gpt-4o-mini",
            "messages": [
                {"role": "system", "content": "You are a trading assistant. Use ONLY app-provided data: technical values and financial reports from the app context. Focus on dry numeric values: line coordinates, active indicators, trend slope, statements and derived metrics. Do not use external market data."},
                {"role": "user", "content": f"Company context JSON:\n{json.dumps(context, ensure_ascii=False)[:12000]}\n\nQuestion:\n{user_prompt}"},
            ],
            "temperature": 0.2,
        }

        req = request.Request(
            "https://api.openai.com/v1/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {api_key}",
            },
            method="POST",
        )

        self.chat_history.append(f"[You] {user_prompt}")
        try:
            with request.urlopen(req, timeout=45) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            answer = data.get("choices", [{}])[0].get("message", {}).get("content", "No answer")
        except error.HTTPError as exc:
            details = ""
            try:
                body = exc.read().decode("utf-8")
                parsed = json.loads(body)
                details = parsed.get("error", {}).get("message", body)
            except Exception:
                details = str(exc)

            if exc.code == 401:
                answer = (
                    "HTTP 401 Unauthorized. Перевір ключ OpenAI (OPENAI_API_KEY=...), "
                    "перезапусти програму після зміни ключа. "
                    f"Details: {details}"
                )
            else:
                answer = f"HTTP error: {exc.code}. Details: {details}"
        except Exception as exc:
            answer = f"Request failed: {exc}"

        self.chat_history.append(f"[AI] {answer}")
        self.chat_input.clear()

    def open_financial_statements(self):
        wnd = FinancialStatementsWindow(self, self.ticker)
        wnd.exec_()


class BacktestWindow(QDialog, MarketDataMixin):
    def __init__(self, parent):
        super().__init__(parent)
        self.parent_window = parent
        self.cache = parent.cache
        self.setWindowTitle("Backtest Lab")
        self.resize(1450, 860)
        self.setSizeGripEnabled(True)
        self.setMinimumSize(1100, 640)
        self._build_ui()
        self._theme()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        top = QHBoxLayout()

        self.ticker_edit = QLineEdit(self.parent_window.current_ticker)
        self.period_combo = QComboBox(); self.period_combo.addItems(["1mo", "3mo", "6mo", "1y", "2y", "5y"]); self.period_combo.setCurrentText("1y")
        self.interval_combo = QComboBox(); self.interval_combo.addItems(["5m", "15m", "1h", "1d", "1wk"]); self.interval_combo.setCurrentText("1d")
        self.universe_combo = QComboBox(); self.universe_combo.addItems(["Top 200", "My list", "Nasdaq", "NYSE", "S&P 500", "Crypto", "Forex"])
        self.limit_spin = QSpinBox(); self.limit_spin.setRange(10, 3000); self.limit_spin.setValue(200)

        self.w_return = QDoubleSpinBox(); self.w_return.setRange(0.0, 5.0); self.w_return.setValue(1.0); self.w_return.setSingleStep(0.1)
        self.w_sharpe = QDoubleSpinBox(); self.w_sharpe.setRange(0.0, 5.0); self.w_sharpe.setValue(1.2); self.w_sharpe.setSingleStep(0.1)
        self.w_win = QDoubleSpinBox(); self.w_win.setRange(0.0, 5.0); self.w_win.setValue(0.6); self.w_win.setSingleStep(0.1)
        self.w_risk = QDoubleSpinBox(); self.w_risk.setRange(0.0, 5.0); self.w_risk.setValue(0.8); self.w_risk.setSingleStep(0.1)

        self.min_return = QDoubleSpinBox(); self.min_return.setRange(-100.0, 500.0); self.min_return.setValue(5.0)
        self.min_sharpe = QDoubleSpinBox(); self.min_sharpe.setRange(-5.0, 10.0); self.min_sharpe.setValue(0.3)
        self.min_win = QDoubleSpinBox(); self.min_win.setRange(0.0, 100.0); self.min_win.setValue(45.0)
        self.max_risk = QDoubleSpinBox(); self.max_risk.setRange(0.0, 100.0); self.max_risk.setValue(35.0)

        self.run_btn = QPushButton("Run backtest optimization")
        self.run_btn.clicked.connect(self.run_backtest)
        self.run_universe_btn = QPushButton("Run backtest for universe")
        self.run_universe_btn.clicked.connect(self.run_backtest_universe)
        self.load_strategy_btn = QPushButton("Load Strategy")
        self.load_strategy_btn.clicked.connect(self._load_strategy_for_backtest)

        widgets = [
            ("Ticker", self.ticker_edit), ("Universe", self.universe_combo), ("Limit", self.limit_spin), ("Period", self.period_combo), ("Interval", self.interval_combo),
            ("W Return", self.w_return), ("W Sharpe", self.w_sharpe), ("W WinRate", self.w_win), ("W Risk", self.w_risk),
            ("Min Return%", self.min_return), ("Min Sharpe", self.min_sharpe), ("Min WinRate%", self.min_win), ("Max Risk%", self.max_risk),
        ]
        for label, widget in widgets:
            top.addWidget(QLabel(label))
            top.addWidget(widget)
        top.addWidget(self.run_btn)
        top.addWidget(self.run_universe_btn)
        top.addWidget(self.load_strategy_btn)
        top.addStretch(1)
        layout.addLayout(top)

        self.table = QTableWidget(0, 11)
        self.table.setHorizontalHeaderLabels(["Indicator", "Score", "Return%", "Sharpe", "WinRate%", "MaxDD%", "Risk%", "Trades", "Params", "Period", "Interval"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setStretchLastSection(True)
        layout.addWidget(self.table)

        self.best_label = QLabel("Best: -")
        self.log = QTextBrowser(); self.log.setMaximumHeight(160)
        layout.addWidget(self.best_label)
        layout.addWidget(self.log)

    def _theme(self):
        self.setStyleSheet(
            """
            QDialog, QWidget { background: #0b0f14; color: #d7deea; font-size: 10.5pt; }
            QLabel { color: #f6a500; font-weight: 600; }
            QPushButton { background: #1b2635; border: 1px solid #2f4057; border-radius: 4px; padding: 6px; color: #f0f4fb; }
            QPushButton:hover { background: #233247; }
            QComboBox, QTextBrowser, QTableWidget, QLineEdit, QDoubleSpinBox { background: #111823; border: 1px solid #263445; border-radius: 4px; color: #d7deea; }
            QTableWidget::item { color: #d7deea; background: #081321; }
            QHeaderView::section { background: #f3f4f6; color: #000000; border: 1px solid #a0aec0; padding: 4px; font-weight: 700; }
            """
        )

    def _objective(self):
        return {
            "w_return": self.w_return.value(),
            "w_sharpe": self.w_sharpe.value(),
            "w_winrate": self.w_win.value(),
            "w_risk": self.w_risk.value(),
            "min_return": self.min_return.value(),
            "min_sharpe": self.min_sharpe.value(),
            "min_winrate": self.min_win.value(),
            "max_risk": self.max_risk.value(),
        }

    def run_backtest(self):
        ticker = self.ticker_edit.text().strip().upper()
        if not ticker:
            QMessageBox.warning(self, "Ticker required", "Input ticker.")
            return
        period = self.period_combo.currentText()
        interval = self.interval_combo.currentText()
        objective = self._objective()
        self.log.append(f"Run backtest for {ticker} {period}/{interval}...")
        results, best = self.run_backtest_optimization(ticker, period, interval, objective)
        if not results:
            self.log.append("No data enough for backtest.")
            return

        results = sorted(results, key=lambda x: x.get("Score", -1e12), reverse=True)
        self.table.setRowCount(0)
        for row_data in results:
            row = self.table.rowCount()
            self.table.insertRow(row)
            vals = [
                row_data.get("Indicator"), row_data.get("Score"), row_data.get("Return%"), row_data.get("Sharpe"),
                row_data.get("WinRate%"), row_data.get("MaxDD%"), row_data.get("Risk%"), row_data.get("Trades"),
                row_data.get("Params"), row_data.get("Period"), row_data.get("Interval"),
            ]
            for c, val in enumerate(vals):
                txt = f"{val:.4f}" if isinstance(val, float) else str(val)
                self.table.setItem(row, c, QTableWidgetItem(txt))

        m = best.get("metrics", {}) if best else {}
        self.best_label.setText(
            f"Best: {best.get('best_indicator', 'n/a')} | Return {m.get('Return%', 0):.2f}% | Sharpe {m.get('Sharpe', 0):.2f} | WinRate {m.get('WinRate%', 0):.2f}% | Risk {m.get('Risk%', 0):.2f}%"
        )
        self.log.append(f"Saved optimized params into: {BACKTEST_DB_FILE}")
        self.log.append(f"Detailed CSV: {best.get('results_file', 'n/a')}")

    def run_backtest_universe(self):
        period = self.period_combo.currentText()
        interval = self.interval_combo.currentText()
        objective = self._objective()
        source = self.universe_combo.currentText()
        tickers = self.parent_window.load_universe(source)[: self.limit_spin.value()]
        self.log.append(f"Universe backtest started: {source}, tickers={len(tickers)}, tf={period}/{interval}")

        success = 0
        failed = 0
        best_rows = []
        for idx, ticker in enumerate(tickers, start=1):
            results, best = self.run_backtest_optimization(ticker, period, interval, objective)
            if best and results:
                success += 1
                metrics = best.get("metrics", {})
                best_rows.append({
                    "Ticker": ticker,
                    "BestIndicator": best.get("best_indicator", "n/a"),
                    "Score": best.get("best_score", np.nan),
                    "Return%": metrics.get("Return%", np.nan),
                    "Sharpe": metrics.get("Sharpe", np.nan),
                    "WinRate%": metrics.get("WinRate%", np.nan),
                    "Risk%": metrics.get("Risk%", np.nan),
                })
                self.log.append(f"[{idx}/{len(tickers)}] {ticker}: OK ({best.get('best_indicator', 'n/a')})")
            else:
                failed += 1
                self.log.append(f"[{idx}/{len(tickers)}] {ticker}: no data/failed")
            QApplication.processEvents()

        if best_rows:
            self.table.setRowCount(0)
            sorted_rows = sorted(best_rows, key=lambda x: x.get("Score", -1e12), reverse=True)
            for row_data in sorted_rows:
                row = self.table.rowCount()
                self.table.insertRow(row)
                vals = [
                    row_data.get("BestIndicator"), row_data.get("Score"), row_data.get("Return%"), row_data.get("Sharpe"),
                    row_data.get("WinRate%"), np.nan, row_data.get("Risk%"), "-",
                    "optimized_saved", period, interval,
                ]
                for c, val in enumerate(vals):
                    txt = f"{val:.4f}" if isinstance(val, float) and not np.isnan(val) else str(val)
                    self.table.setItem(row, c, QTableWidgetItem(txt))

            top = sorted_rows[0]
            self.best_label.setText(
                f"Universe best: {top['Ticker']} | {top['BestIndicator']} | Return {top['Return%']:.2f}% | Sharpe {top['Sharpe']:.2f} | WinRate {top['WinRate%']:.2f}%"
            )

        self.log.append(f"Universe backtest complete. success={success}, failed={failed}. Optimized params saved to {BACKTEST_DB_FILE}")



class ScreenerScanWorker(QObject, MarketDataMixin):
    finished = pyqtSignal(dict, str)
    failed = pyqtSignal(str)

    def __init__(self, parent_window, cache, ticker, period, interval, use_optimized):
        super().__init__()
        self.parent_window = parent_window
        self.cache = cache
        self.ticker = ticker
        self.period = period
        self.interval = interval
        self.use_optimized = use_optimized

    @pyqtSlot()
    def run(self):
        try:
            print(f"[ScreenerWorker] start ticker={self.ticker} period={self.period} interval={self.interval} optimized={self.use_optimized}")
            df = self.fetch_market_data(self.ticker, self.period, self.interval, force_refresh=False)
            if df.empty:
                print(f"[ScreenerWorker] no data ticker={self.ticker}")
                self.failed.emit(f"{self.ticker}: no data")
                return

            optimized = None
            opt_params = None
            if self.use_optimized:
                optimized = self.parent_window.get_optimized_record(self.ticker, self.period, self.interval)
                opt_params = optimized.get("params") if optimized else None

            main_signal, _ = self.compute_signal(df, params=opt_params)
            votes = self.indicator_votes(df, params=opt_params)
            line_sig = votes.get("LINE", "NEUTRAL")
            merged_params = self.merge_indicator_params(opt_params)
            rsi_period = int(merged_params.get("rsi_period", 14))
            rsi = self.compute_rsi(df, period=rsi_period).iloc[-1] if len(df) > 20 else np.nan
            macd, macd_sig, _ = self.compute_macd(
                df,
                int(merged_params["macd_fast"]),
                int(merged_params["macd_slow"]),
                int(merged_params["macd_signal"]),
            )
            trend_span = int(merged_params.get("ema_slow", 50))
            trend = "Up" if df["Close"].iloc[-1] > df["Close"].ewm(span=trend_span).mean().iloc[-1] else "Down"

            bt_metrics = (optimized or {}).get("metrics", {})
            try:
                info = yfinance.Ticker(self.ticker).info
            except Exception:
                info = {}

            row = {
                "Ticker": self.ticker,
                "Price": float(df["Close"].iloc[-1]),
                "Signal": main_signal,
                "EMA20": votes.get("EMA20", "n/a"),
                "EMA50": votes.get("EMA50", "n/a"),
                "SMA20": votes.get("SMA20", "n/a"),
                "SMA50": votes.get("SMA50", "n/a"),
                "RSI_SIG": votes.get("RSI", "n/a"),
                "MACD_SIG": votes.get("MACD", "n/a"),
                "STOCH_SIG": votes.get("STOCH", "n/a"),
                "ATR_SIG": votes.get("ATR", "n/a"),
                "ADX_SIG": votes.get("ADX", "n/a"),
                "LINE_SIG": votes.get("LINE", "n/a"),
                "RSI": float(rsi) if not np.isnan(rsi) else np.nan,
                "MACDΔ": float(macd.iloc[-1] - macd_sig.iloc[-1]),
                "Trend": trend,
                "BT_Return%": bt_metrics.get("Return%", np.nan),
                "BT_Sharpe": bt_metrics.get("Sharpe", np.nan),
                "BT_WinRate%": bt_metrics.get("WinRate%", np.nan),
                "BT_Risk%": bt_metrics.get("Risk%", np.nan),
                "BT_Trades": bt_metrics.get("Trades", 0),
                "LineSignal": line_sig,
                "MarketCap": info.get("marketCap", "n/a"),
                "EnterpriseValue": info.get("enterpriseValue", "n/a"),
                "PE": info.get("trailingPE", "n/a"),
                "ForwardPE": info.get("forwardPE", "n/a"),
                "PB": info.get("priceToBook", "n/a"),
                "PS": info.get("priceToSalesTrailing12Months", "n/a"),
                "ROE": info.get("returnOnEquity", "n/a"),
                "ROA": info.get("returnOnAssets", "n/a"),
                "Debt/Equity": info.get("debtToEquity", "n/a"),
                "CurrentRatio": info.get("currentRatio", "n/a"),
                "QuickRatio": info.get("quickRatio", "n/a"),
                "TargetMean": info.get("targetMeanPrice", "n/a"),
                "Recommendation": f"{info.get('recommendationKey', 'n/a')} ({info.get('numberOfAnalystOpinions', 'n/a')})",
            }
            self.finished.emit(row, f"{self.ticker}: {main_signal}")
        except Exception as exc:
            tb = traceback.format_exc(limit=20)
            print(f"[ScreenerWorker] exception ticker={self.ticker}: {exc}\n{tb}")
            self.failed.emit(f"{self.ticker}: worker error: {exc}\n{tb}")


class MetricsTrendsWindow(QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        self.parent_window = parent
        self.setWindowTitle("Company Metrics & Competitors")
        self.resize(1380, 860)
        self._build_ui()
        self._theme()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        top = QHBoxLayout()
        self.ticker_edit = QLineEdit(self.parent_window.current_ticker)
        self.metric_combo = QComboBox(); self.metric_combo.addItems(["Revenue", "Net Income", "EBITDA", "Free Cash Flow", "Total Assets"])
        self.load_company_btn = QPushButton("Load company metric trends")
        self.load_company_btn.clicked.connect(self.load_company_trends)
        self.load_comp_btn = QPushButton("Load competitor trends")
        self.load_comp_btn.clicked.connect(self.load_competitor_trends)
        for w in [QLabel("Ticker"), self.ticker_edit, QLabel("Metric"), self.metric_combo, self.load_company_btn, self.load_comp_btn]:
            top.addWidget(w)
        top.addStretch(1)
        layout.addLayout(top)

        self.company_plot = pg.GraphicsLayoutWidget(); self.company_plot.setBackground("#0b111c")
        self.comp_plot = pg.GraphicsLayoutWidget(); self.comp_plot.setBackground("#0b111c")
        layout.addWidget(QLabel("Company metric trend"))
        layout.addWidget(self.company_plot, 5)
        layout.addWidget(QLabel("Competitor comparison trend"))
        layout.addWidget(self.comp_plot, 5)

    def _theme(self):
        self.setStyleSheet(
            """
            QDialog, QWidget { background: #0b0f14; color: #d7deea; font-size: 10.5pt; }
            QLabel { color: #f6a500; font-weight: 600; }
            QPushButton { background: #1b2635; border: 1px solid #2f4057; border-radius: 4px; padding: 6px; color: #f0f4fb; }
            QPushButton:hover { background: #233247; }
            QComboBox, QLineEdit { background: #111823; border: 1px solid #263445; border-radius: 4px; color: #d7deea; }
            """
        )

    @staticmethod
    def _metric_candidates(metric_name):
        mapping = {
            "Revenue": ["Total Revenue"],
            "Net Income": ["Net Income", "Net Income Common Stockholders"],
            "EBITDA": ["EBITDA"],
            "Free Cash Flow": ["Free Cash Flow"],
            "Total Assets": ["Total Assets"],
        }
        return mapping.get(metric_name, [metric_name])

    def _extract_series(self, ticker, metric_name):
        try:
            tk = yfinance.Ticker(ticker)
            frames = [tk.financials, tk.cashflow, tk.balance_sheet]
        except Exception:
            return pd.Series(dtype=float)
        wanted = self._metric_candidates(metric_name)
        for fr in frames:
            if fr is None or fr.empty:
                continue
            for key in wanted:
                if key in fr.index:
                    s = fr.loc[key]
                    s.index = [str(x)[:10] for x in s.index]
                    return pd.to_numeric(s, errors="coerce").dropna().sort_index()
        return pd.Series(dtype=float)

    def load_company_trends(self):
        ticker = self.ticker_edit.text().strip().upper()
        metric = self.metric_combo.currentText()
        s = self._extract_series(ticker, metric)
        self.company_plot.clear()
        ax = self.company_plot.addPlot(row=0, col=0); ax.showGrid(x=True, y=True, alpha=0.2)
        if s.empty:
            ax.setTitle(f"No data: {ticker} {metric}")
            return
        x = np.arange(len(s))
        ax.plot(x, s.values.astype(float), pen=pg.mkPen("#4ac6ff", width=2))
        ax.setTitle(f"{ticker} | {metric}")

    def load_competitor_trends(self):
        ticker = self.ticker_edit.text().strip().upper()
        metric = self.metric_combo.currentText()
        self.comp_plot.clear()
        ax = self.comp_plot.addPlot(row=0, col=0); ax.showGrid(x=True, y=True, alpha=0.2)

        base_info = self.parent_window.fetch_ticker_info(ticker)
        sector = base_info.get("sector")
        peer_pool = [x for x in DEFAULT_UNIVERSE if x != ticker][:80]
        peers = []
        for sym in peer_pool:
            info = self.parent_window.fetch_ticker_info(sym)
            if sector and info.get("sector") == sector:
                peers.append(sym)
            if len(peers) >= 5:
                break
        if not peers:
            peers = peer_pool[:5]

        colors = ["#4ac6ff", "#f6a500", "#00d1b2", "#ff4d5a", "#c48bff", "#9f7fff"]
        plotted = 0
        for i, sym in enumerate([ticker] + peers):
            s = self._extract_series(sym, metric)
            if s.empty:
                continue
            x = np.arange(len(s))
            ax.plot(x, s.values.astype(float), pen=pg.mkPen(colors[i % len(colors)], width=1.6), name=sym)
            plotted += 1
        ax.setTitle(f"Competitor trends | {metric} | sector={sector or 'n/a'}")
        if plotted == 0:
            ax.setTitle("No competitor metric data")

    def _load_strategy_for_backtest(self):
        names = StrategyManager.list_names()
        if not names:
            QMessageBox.information(self, "Strategies", "No saved strategies found.")
            return
        dlg = QDialog(self); dlg.setWindowTitle("Load Strategy"); dlg.setStyleSheet(_BLOOMBERG_DARK)
        vl = QVBoxLayout(dlg)
        combo = QComboBox(); combo.addItems(names)
        btn_ok = QPushButton("Load"); btn_ok.clicked.connect(dlg.accept)
        btn_cancel = QPushButton("Cancel"); btn_cancel.clicked.connect(dlg.reject)
        brow = QHBoxLayout(); brow.addWidget(btn_ok); brow.addWidget(btn_cancel)
        vl.addWidget(QLabel("Select strategy:")); vl.addWidget(combo); vl.addLayout(brow)
        if dlg.exec_() != QDialog.Accepted:
            return
        s = StrategyManager.get(combo.currentText())
        if not s:
            return
        p = s.get("indicator_params", {})
        ec = s.get("entry_conditions", {})
        # Apply weight params from strategy to objective spinboxes
        # Use entry_conditions min_buy_votes to scale weights
        votes = ec.get("min_buy_votes", 3)
        self.w_return.setValue(max(0.5, votes * 0.3))
        self.w_sharpe.setValue(max(0.5, votes * 0.4))
        self.log.append(f"Strategy loaded: {s['name']} | indicator_params: {p}")


class ScreenerWindow(QDialog, MarketDataMixin):
    def __init__(self, parent):
        super().__init__(parent)
        self.parent_window = parent
        self.cache = parent.cache
        self.setWindowTitle("Dynamic Screener")
        self.resize(1500, 780)
        self.setSizeGripEnabled(True)
        self.setMinimumSize(1100, 620)

        self.universe = []
        self.scan_index = 0
        self.scan_active = False
        self.scan_paused = False
        self.rows = []
        self.scan_timer = QTimer(self)
        self.scan_timer.timeout.connect(self.scan_next)
        self.scan_busy = False
        self.worker_thread = None
        self.worker = None

        ensure_openai_key_file()
        self._build_ui()
        self._theme()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        ctl = QHBoxLayout()

        self.db_combo = QComboBox(); self.db_combo.addItems(["Top 200", "My list", "Nasdaq", "NYSE", "S&P 500", "Crypto", "Forex"])
        self.period_combo = QComboBox(); self.period_combo.addItems(["7d", "1mo", "3mo", "6mo", "1y", "2y"]); self.period_combo.setCurrentText("1y")
        self.interval_combo = QComboBox(); self.interval_combo.addItems(["1m", "5m", "15m", "30m", "1h", "1d", "1wk"]); self.interval_combo.setCurrentText("1d")
        self.param_mode_combo = QComboBox(); self.param_mode_combo.addItems(["Standard params", "Optimized params"])

        self.start_btn = QPushButton("Start"); self.start_btn.clicked.connect(self.start_scan)
        self.pause_btn = QPushButton("Pause"); self.pause_btn.clicked.connect(self.pause_scan)
        self.stop_btn = QPushButton("Stop"); self.stop_btn.clicked.connect(self.stop_scan)
        self.download_btn = QPushButton("Download scan file"); self.download_btn.clicked.connect(self.download_scan)
        self.load_strategy_btn = QPushButton("Load Strategy"); self.load_strategy_btn.clicked.connect(self._load_strategy_dialog)
        self.save_strategy_btn = QPushButton("Save Strategy"); self.save_strategy_btn.clicked.connect(self._save_strategy_dialog)

        for w in [QLabel("Universe"), self.db_combo, QLabel("Period"), self.period_combo, QLabel("Interval"), self.interval_combo,
                  QLabel("Params"), self.param_mode_combo, self.start_btn, self.pause_btn, self.stop_btn, self.download_btn,
                  self.load_strategy_btn, self.save_strategy_btn]:
            ctl.addWidget(w)
        ctl.addStretch(1)
        layout.addLayout(ctl)

        self.display_columns = [
            "Ticker", "Price", "Signal", "EMA20", "EMA50", "SMA20", "SMA50", "RSI_SIG", "MACD_SIG", "STOCH_SIG", "ATR_SIG", "ADX_SIG", "LINE_SIG",
            "RSI", "MACDΔ", "Trend", "BT_Return%", "BT_Sharpe", "BT_WinRate%", "BT_Risk%", "BT_Trades",
            "MarketCap", "EnterpriseValue", "PE", "ForwardPE", "PB", "PS",
            "ROE", "ROA", "Debt/Equity", "CurrentRatio", "QuickRatio", "TargetMean", "Recommendation", "Open"
        ]

        filter_row = QHBoxLayout()
        self.filter_ticker = QLineEdit(); self.filter_ticker.setPlaceholderText("Ticker...")
        self.filter_signal = QComboBox(); self.filter_signal.addItems(["All", "BUY", "SELL", "NEUTRAL"])
        self.filter_ema20 = QComboBox(); self.filter_ema20.addItems(["All", "BUY", "SELL"])
        self.filter_ema50 = QComboBox(); self.filter_ema50.addItems(["All", "BUY", "SELL"])
        self.filter_sma20 = QComboBox(); self.filter_sma20.addItems(["All", "BUY", "SELL"])
        self.filter_sma50 = QComboBox(); self.filter_sma50.addItems(["All", "BUY", "SELL"])
        self.filter_rsi_sig = QComboBox(); self.filter_rsi_sig.addItems(["All", "BUY", "SELL", "NEUTRAL"])
        self.filter_macd_sig = QComboBox(); self.filter_macd_sig.addItems(["All", "BUY", "SELL"])
        self.filter_stoch_sig = QComboBox(); self.filter_stoch_sig.addItems(["All", "BUY", "SELL", "NEUTRAL"])
        self.filter_atr_sig = QComboBox(); self.filter_atr_sig.addItems(["All", "BUY", "SELL", "NEUTRAL"])
        self.filter_adx_sig = QComboBox(); self.filter_adx_sig.addItems(["All", "BUY", "SELL", "NEUTRAL"])
        self.filter_line = QComboBox(); self.filter_line.addItems(["All", "BUY", "SELL", "NEUTRAL"])
        self.filter_trend = QComboBox(); self.filter_trend.addItems(["All", "Up", "Down"])
        self.filter_rec = QComboBox(); self.filter_rec.addItems(["All", "strong_buy", "buy", "hold", "sell", "strong_sell", "n/a"])
        self.clear_filter_btn = QPushButton("Clear filters")

        for w in [self.filter_ticker, self.filter_signal, self.filter_ema20, self.filter_ema50, self.filter_sma20,
                  self.filter_sma50, self.filter_rsi_sig, self.filter_macd_sig, self.filter_stoch_sig, self.filter_atr_sig, self.filter_adx_sig,
                  self.filter_line, self.filter_trend, self.filter_rec]:
            if isinstance(w, QLineEdit):
                w.textChanged.connect(self.apply_filters)
            else:
                w.currentTextChanged.connect(self.apply_filters)
        self.clear_filter_btn.clicked.connect(self.clear_filters)

        for w in [QLabel("Filters"), QLabel("Ticker"), self.filter_ticker, QLabel("Signal"), self.filter_signal,
                  QLabel("EMA20"), self.filter_ema20, QLabel("EMA50"), self.filter_ema50,
                  QLabel("SMA20"), self.filter_sma20, QLabel("SMA50"), self.filter_sma50,
                  QLabel("RSI"), self.filter_rsi_sig, QLabel("MACD"), self.filter_macd_sig,
                  QLabel("Stoch"), self.filter_stoch_sig, QLabel("ATR"), self.filter_atr_sig, QLabel("ADX"), self.filter_adx_sig,
                  QLabel("Line"), self.filter_line, QLabel("Trend"), self.filter_trend,
                  QLabel("Rec"), self.filter_rec, self.clear_filter_btn]:
            filter_row.addWidget(w)
        filter_row.addStretch(1)
        layout.addLayout(filter_row)

        self.table = QTableWidget(0, len(self.display_columns))
        self.table.setHorizontalHeaderLabels([f"{c} ⏷" for c in self.display_columns])
        for i in range(self.table.columnCount()):
            item = self.table.horizontalHeaderItem(i)
            if item is not None:
                item.setForeground(QColor("#000000"))
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.itemDoubleClicked.connect(self.open_from_item)
        layout.addWidget(self.table)

        self.log = QTextBrowser(); self.log.setMaximumHeight(140)
        layout.addWidget(self.log)

    def _theme(self):
        self.setStyleSheet(
            """
            QDialog, QWidget { background: #0b0f14; color: #d7deea; font-size: 10.5pt; }
            QLabel { color: #f6a500; font-weight: 600; }
            QPushButton { background: #1b2635; border: 1px solid #2f4057; border-radius: 4px; padding: 6px; color: #f0f4fb; }
            QPushButton:hover { background: #233247; }
            QComboBox, QTextBrowser, QTableWidget, QLineEdit { background: #111823; border: 1px solid #263445; border-radius: 4px; color: #d7deea; }
            QTableWidget::item { color: #d7deea; background: #081321; }
            QTableWidget::item:selected { color: #ffffff; background: #0f4f8a; }
            QHeaderView::section { background: #f3f4f6; color: #000000; border: 1px solid #a0aec0; padding: 4px; font-weight: 700; }
            """
        )

    def start_scan(self):
        if not self.scan_active:
            self.universe = self.parent_window.load_universe(self.db_combo.currentText())
            self.scan_index = 0
            self.rows = []
            self.apply_filters()
            self.scan_active = True
            self.scan_paused = False
            print(f"[Screener] start universe={self.db_combo.currentText()} size={len(self.universe)}")
            self.log.append(f"Scan started for {len(self.universe)} symbols")
        elif self.scan_paused:
            self.scan_paused = False
            print("[Screener] resumed")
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
        self.scan_busy = False
        self.scan_index = 0
        if self.worker_thread is not None:
            self.worker_thread.quit()
            self.worker_thread.wait(100)
            self.worker_thread = None
            self.worker = None
        print("[Screener] stopped")
        self.log.append("Scan stopped")

    def scan_next(self):
        if not self.scan_active or self.scan_paused or self.scan_busy:
            return
        if self.scan_index >= len(self.universe):
            self.log.append("Scan complete")
            print("[Screener] complete")
            self.stop_scan()
            return

        ticker = self.universe[self.scan_index]
        self.scan_index += 1
        print(f"[Screener] scan_next ticker={ticker} idx={self.scan_index}/{len(self.universe)}")
        period = self.period_combo.currentText()
        interval = self.interval_combo.currentText()
        use_optimized = self.param_mode_combo.currentText() == "Optimized params"

        self.scan_busy = True
        # NOTE:
        # A crash was reported on Windows (0xC0000005) while cycling workers per ticker.
        # To keep scanning stable across large universes, run one ticker synchronously per timer tick.
        self.scan_next_sync(ticker, period, interval, use_optimized)

    def scan_next_sync(self, ticker, period, interval, use_optimized):
        worker = ScreenerScanWorker(self.parent_window, self.cache, ticker, period, interval, use_optimized)
        try:
            df = worker.fetch_market_data(worker.ticker, worker.period, worker.interval, force_refresh=False)
            if df.empty:
                self.on_worker_failed(f"{worker.ticker}: no data")
                return

            optimized = None
            opt_params = None
            if worker.use_optimized:
                optimized = worker.parent_window.get_optimized_record(worker.ticker, worker.period, worker.interval)
                opt_params = optimized.get("params") if optimized else None

            main_signal, _ = worker.compute_signal(df, params=opt_params)
            votes = worker.indicator_votes(df, params=opt_params)
            line_sig = votes.get("LINE", "NEUTRAL")
            merged_params = worker.merge_indicator_params(opt_params)
            rsi_period = int(merged_params.get("rsi_period", 14))
            rsi = worker.compute_rsi(df, period=rsi_period).iloc[-1] if len(df) > 20 else np.nan
            macd, macd_sig, _ = worker.compute_macd(
                df,
                int(merged_params["macd_fast"]),
                int(merged_params["macd_slow"]),
                int(merged_params["macd_signal"]),
            )
            trend_span = int(merged_params.get("ema_slow", 50))
            trend = "Up" if df["Close"].iloc[-1] > df["Close"].ewm(span=trend_span).mean().iloc[-1] else "Down"

            bt_metrics = (optimized or {}).get("metrics", {})
            try:
                info = yfinance.Ticker(worker.ticker).info
            except Exception:
                info = {}

            row = {
                "Ticker": worker.ticker,
                "Price": float(df["Close"].iloc[-1]),
                "Signal": main_signal,
                "EMA20": votes.get("EMA20", "n/a"),
                "EMA50": votes.get("EMA50", "n/a"),
                "SMA20": votes.get("SMA20", "n/a"),
                "SMA50": votes.get("SMA50", "n/a"),
                "RSI_SIG": votes.get("RSI", "n/a"),
                "MACD_SIG": votes.get("MACD", "n/a"),
                "STOCH_SIG": votes.get("STOCH", "n/a"),
                "ATR_SIG": votes.get("ATR", "n/a"),
                "ADX_SIG": votes.get("ADX", "n/a"),
                "LINE_SIG": votes.get("LINE", "n/a"),
                "RSI": float(rsi) if not np.isnan(rsi) else np.nan,
                "MACDΔ": float(macd.iloc[-1] - macd_sig.iloc[-1]),
                "Trend": trend,
                "BT_Return%": bt_metrics.get("Return%", np.nan),
                "BT_Sharpe": bt_metrics.get("Sharpe", np.nan),
                "BT_WinRate%": bt_metrics.get("WinRate%", np.nan),
                "BT_Risk%": bt_metrics.get("Risk%", np.nan),
                "BT_Trades": bt_metrics.get("Trades", 0),
                "LineSignal": line_sig,
                "MarketCap": info.get("marketCap", "n/a"),
                "EnterpriseValue": info.get("enterpriseValue", "n/a"),
                "PE": info.get("trailingPE", "n/a"),
                "ForwardPE": info.get("forwardPE", "n/a"),
                "PB": info.get("priceToBook", "n/a"),
                "PS": info.get("priceToSalesTrailing12Months", "n/a"),
                "ROE": info.get("returnOnEquity", "n/a"),
                "ROA": info.get("returnOnAssets", "n/a"),
                "Debt/Equity": info.get("debtToEquity", "n/a"),
                "CurrentRatio": info.get("currentRatio", "n/a"),
                "QuickRatio": info.get("quickRatio", "n/a"),
                "TargetMean": info.get("targetMeanPrice", "n/a"),
                "Recommendation": f"{info.get('recommendationKey', 'n/a')} ({info.get('numberOfAnalystOpinions', 'n/a')})",
            }
            self.on_worker_finished(row, f"{worker.ticker}: {main_signal}")
        except Exception as exc:
            tb = traceback.format_exc(limit=20)
            self.on_worker_failed(f"{ticker}: sync worker error: {exc}\n{tb}")
        finally:
            self.scan_busy = False

    def on_worker_finished(self, row, message):
        self.rows.append(row)
        self.apply_filters()
        self.log.append(message)
        print(f"[Screener] worker finished: {message}")
        self.scan_busy = False

    def on_worker_failed(self, message):
        self.log.append(message)
        print(f"[Screener] worker failed: {message}")
        self.scan_busy = False

    def on_worker_thread_finished(self, thread, worker):
        print("[Screener] worker thread finished")
        if worker is not None:
            worker.deleteLater()
        if thread is not None:
            thread.deleteLater()
        if self.worker is worker:
            self.worker = None
        if self.worker_thread is thread:
            self.worker_thread = None

    def _passes_filter(self, data):
        ticker_q = self.filter_ticker.text().strip().upper()
        if ticker_q and ticker_q not in str(data.get("Ticker", "")).upper():
            return False

        checks = [
            ("Signal", self.filter_signal.currentText()),
            ("EMA20", self.filter_ema20.currentText()),
            ("EMA50", self.filter_ema50.currentText()),
            ("SMA20", self.filter_sma20.currentText()),
            ("SMA50", self.filter_sma50.currentText()),
            ("RSI_SIG", self.filter_rsi_sig.currentText()),
            ("MACD_SIG", self.filter_macd_sig.currentText()),
            ("STOCH_SIG", self.filter_stoch_sig.currentText()),
            ("ATR_SIG", self.filter_atr_sig.currentText()),
            ("ADX_SIG", self.filter_adx_sig.currentText()),
        ]
        for key, q in checks:
            if q != "All" and str(data.get(key, "")) != q:
                return False

        trend_q = self.filter_trend.currentText()
        if trend_q != "All" and data.get("Trend") != trend_q:
            return False

        line_q = self.filter_line.currentText()
        if line_q != "All" and line_q not in str(data.get("LINE_SIG", "")):
            return False

        rec_q = self.filter_rec.currentText()
        if rec_q != "All" and rec_q.lower() not in str(data.get("Recommendation", "")).lower():
            return False

        return True

    def _set_table_cell(self, row, col, key, data):
        value = data.get(key, "n/a")
        if isinstance(value, float):
            text = "n/a" if np.isnan(value) else f"{value:.4f}" if key == "MACDΔ" else f"{value:.2f}"
        else:
            text = str(value)
        self.table.setItem(row, col, QTableWidgetItem(text))

    def apply_filters(self):
        filtered = [row for row in self.rows if self._passes_filter(row)]
        self.table.setRowCount(0)
        for data in filtered:
            row = self.table.rowCount()
            self.table.insertRow(row)
            for col, key in enumerate(self.display_columns[:-1]):
                self._set_table_cell(row, col, key, data)
            btn = QPushButton("Open")
            btn.clicked.connect(lambda _, t=data["Ticker"]: self.parent_window.open_stock_window(t))
            self.table.setCellWidget(row, len(self.display_columns) - 1, btn)

    def clear_filters(self):
        self.filter_ticker.clear()
        self.filter_signal.setCurrentText("All")
        self.filter_ema20.setCurrentText("All")
        self.filter_ema50.setCurrentText("All")
        self.filter_sma20.setCurrentText("All")
        self.filter_sma50.setCurrentText("All")
        self.filter_rsi_sig.setCurrentText("All")
        self.filter_macd_sig.setCurrentText("All")
        self.filter_stoch_sig.setCurrentText("All")
        self.filter_atr_sig.setCurrentText("All")
        self.filter_adx_sig.setCurrentText("All")
        self.filter_trend.setCurrentText("All")
        self.filter_line.setCurrentText("All")
        self.filter_rec.setCurrentText("All")
        self.apply_filters()

    def open_from_item(self, item):
        ticker_item = self.table.item(item.row(), 0)
        if ticker_item:
            self.parent_window.open_stock_window(ticker_item.text())

    def download_scan(self):
        if not self.rows:
            QMessageBox.information(self, "No data", "Run scan first.")
            return
        default_path = os.path.join(CFG_FOLDER, f"screener_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.csv")
        path, _ = QFileDialog.getSaveFileName(self, "Save scan", default_path, "CSV (*.csv)")
        if not path:
            return
        pd.DataFrame(self.rows).to_csv(path, index=False)
        QMessageBox.information(self, "Saved", f"Saved to:\n{path}")

    # ------------------------------------------------------------------
    # Strategy helpers
    # ------------------------------------------------------------------
    def _load_strategy_dialog(self):
        names = StrategyManager.list_names()
        if not names:
            QMessageBox.information(self, "Strategies", "No saved strategies found.\nUse 'Save Strategy' to create one.")
            return
        dlg = QDialog(self); dlg.setWindowTitle("Load Strategy"); dlg.setStyleSheet(_BLOOMBERG_DARK)
        vl = QVBoxLayout(dlg)
        combo = QComboBox(); combo.addItems(names)
        btn_ok = QPushButton("Load"); btn_ok.clicked.connect(dlg.accept)
        btn_cancel = QPushButton("Cancel"); btn_cancel.clicked.connect(dlg.reject)
        brow = QHBoxLayout(); brow.addWidget(btn_ok); brow.addWidget(btn_cancel)
        vl.addWidget(QLabel("Select strategy:")); vl.addWidget(combo); vl.addLayout(brow)
        if dlg.exec_() != QDialog.Accepted:
            return
        s = StrategyManager.get(combo.currentText())
        if not s:
            return
        p = s.get("indicator_params", {})
        # Apply to param_mode_combo (switch to standard so our params are used)
        self.param_mode_combo.setCurrentText("Standard params")
        self._active_strategy_params = p
        self.log.append(f"Strategy loaded: {s['name']} | params: {p}")

    def _save_strategy_dialog(self):
        dlg = StrategyEditorDialog(self)
        dlg.exec_()


# ---------------------------------------------------------------------------
# Mix Analysis Scanner — combined technical + fundamental + analyst scoring
# ---------------------------------------------------------------------------

class MixScannerWindow(QDialog, MarketDataMixin):
    """Scans stocks and ranks them by a combined tech/fundamental/analyst score."""

    def __init__(self, parent):
        super().__init__(parent)
        self.parent_window = parent
        self.cache = parent.cache
        self.setWindowTitle("Mix Analysis Scanner")
        self.resize(1400, 760)
        self.setSizeGripEnabled(True)
        self.setMinimumSize(1000, 580)

        self.universe: list = []
        self.scan_index = 0
        self.scan_active = False
        self.scan_busy = False
        self.rows: list = []
        self.scan_timer = QTimer(self)
        self.scan_timer.timeout.connect(self._scan_next)

        self._build_ui()
        self.setStyleSheet(_BLOOMBERG_DARK)

    # ------------------------------------------------------------------
    def _build_ui(self):
        vl = QVBoxLayout(self)

        # ---- top control bar ----
        top = QHBoxLayout()
        self.universe_combo = QComboBox()
        self.universe_combo.addItems(["Top 200", "My list", "Nasdaq", "NYSE", "S&P 500", "Crypto", "Forex"])
        self.period_combo = QComboBox()
        self.period_combo.addItems(["1mo", "3mo", "6mo", "1y", "2y"])
        self.period_combo.setCurrentText("1y")
        self.interval_combo = QComboBox()
        self.interval_combo.addItems(["1d", "1wk"])
        self.interval_combo.setCurrentText("1d")
        self.start_btn = QPushButton("Start"); self.start_btn.clicked.connect(self._start_scan)
        self.stop_btn = QPushButton("Stop"); self.stop_btn.clicked.connect(self._stop_scan)
        self.export_btn = QPushButton("Export CSV"); self.export_btn.clicked.connect(self._export)
        for w in [QLabel("Universe"), self.universe_combo,
                  QLabel("Period"), self.period_combo,
                  QLabel("Interval"), self.interval_combo,
                  self.start_btn, self.stop_btn, self.export_btn]:
            top.addWidget(w)
        top.addStretch(1)
        vl.addLayout(top)

        # ---- weight sliders ----
        wrow = QHBoxLayout()
        wrow.addWidget(QLabel("Tech weight:"))
        self.slider_tech = QSlider(Qt.Horizontal); self.slider_tech.setRange(0, 100); self.slider_tech.setValue(40)
        self.lbl_tech = QLabel("40"); self.slider_tech.valueChanged.connect(lambda v: self.lbl_tech.setText(str(v)))
        wrow.addWidget(self.slider_tech); wrow.addWidget(self.lbl_tech)

        wrow.addWidget(QLabel("  Fund weight:"))
        self.slider_fund = QSlider(Qt.Horizontal); self.slider_fund.setRange(0, 100); self.slider_fund.setValue(30)
        self.lbl_fund = QLabel("30"); self.slider_fund.valueChanged.connect(lambda v: self.lbl_fund.setText(str(v)))
        wrow.addWidget(self.slider_fund); wrow.addWidget(self.lbl_fund)

        wrow.addWidget(QLabel("  Analyst weight:"))
        self.slider_analyst = QSlider(Qt.Horizontal); self.slider_analyst.setRange(0, 100); self.slider_analyst.setValue(30)
        self.lbl_analyst = QLabel("30"); self.slider_analyst.valueChanged.connect(lambda v: self.lbl_analyst.setText(str(v)))
        wrow.addWidget(self.slider_analyst); wrow.addWidget(self.lbl_analyst)

        wrow.addWidget(QLabel("  Min Mix Score:"))
        self.min_score_spin = QSpinBox(); self.min_score_spin.setRange(0, 100); self.min_score_spin.setValue(0)
        wrow.addWidget(self.min_score_spin)
        wrow.addStretch(1)
        vl.addLayout(wrow)

        # ---- results table ----
        self.table = QTableWidget(0, 8)
        self.table.setHorizontalHeaderLabels(
            ["Symbol", "Price", "Tech Score", "Fund Score", "Analyst Score", "Mix Score", "Recommendation", "Upside%"]
        )
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        vl.addWidget(self.table, 1)

        # ---- log ----
        self.log = QTextBrowser(); self.log.setMaximumHeight(110)
        vl.addWidget(self.log)

    # ------------------------------------------------------------------
    # Score computation
    # ------------------------------------------------------------------
    def _compute_tech_score(self, df: pd.DataFrame) -> float:
        if df is None or df.empty or len(df) < 30:
            return 50.0
        try:
            votes = self.indicator_votes(df)
            buy = sum(1 for v in votes.values() if "BUY" in str(v).upper())
            sell = sum(1 for v in votes.values() if "SELL" in str(v).upper())
            score = 50.0 + (buy - sell) * 10.0
            return float(max(0.0, min(100.0, score)))
        except Exception:
            return 50.0

    def _compute_fund_score(self, info: dict) -> float:
        def _score_metric(val, thresholds, scores):
            if val is None:
                return 50.0
            for t, s in zip(thresholds, scores):
                if val <= t:
                    return float(s)
            return float(scores[-1])

        try:
            pe = info.get("trailingPE") or info.get("forwardPE")
            roe = info.get("returnOnEquity")
            margin = info.get("profitMargins") or info.get("netMargins")
            de = info.get("debtToEquity")
            if de is not None:
                de = de / 100.0  # yfinance returns as %, normalize to ratio

            pe_score = _score_metric(pe, [15, 25, 40], [100, 75, 50, 25])
            roe_score = _score_metric(roe, [-0.01, 0.09, 0.19], [25, 50, 75, 100]) if roe is not None else 50.0
            margin_score = _score_metric(margin, [-0.01, 0.04, 0.14], [25, 50, 75, 100]) if margin is not None else 50.0
            de_score = _score_metric(de, [0.5, 1.5, 3.0], [100, 75, 50, 25]) if de is not None else 50.0

            return pe_score * 0.3 + roe_score * 0.3 + margin_score * 0.2 + de_score * 0.2
        except Exception:
            return 50.0

    def _compute_analyst_score(self, info: dict) -> float:
        rec_map = {"strong_buy": 100, "buy": 75, "hold": 50, "sell": 25, "strong_sell": 0}
        rec_key = str(info.get("recommendationKey", "")).lower().replace(" ", "_")
        rec_score = float(rec_map.get(rec_key, 50))

        target = info.get("targetMeanPrice")
        price = info.get("regularMarketPrice") or info.get("currentPrice")
        upside_score = 0.0
        if target and price and price > 0:
            upside_pct = (target - price) / price
            upside_score = max(-50.0, min(50.0, upside_pct * 100.0))

        return float(max(0.0, min(100.0, rec_score * 0.7 + (50.0 + upside_score) * 0.3)))

    def _compute_mix_score(self, tech: float, fund: float, analyst: float) -> float:
        wt = self.slider_tech.value()
        wf = self.slider_fund.value()
        wa = self.slider_analyst.value()
        total = wt + wf + wa
        if total == 0:
            return 50.0
        return (tech * wt + fund * wf + analyst * wa) / total

    # ------------------------------------------------------------------
    # Scan logic (mirrors ScreenerWindow.scan_next_sync pattern)
    # ------------------------------------------------------------------
    def _resolve_universe(self) -> list:
        sel = self.universe_combo.currentText()
        cfg = self.parent_window.config
        if sel == "My list":
            return list(cfg.favorite_company_list) or DEFAULT_UNIVERSE[:50]
        if sel == "Crypto":
            return ["BTC-USD", "ETH-USD", "BNB-USD", "SOL-USD", "ADA-USD",
                    "XRP-USD", "DOGE-USD", "DOT-USD", "AVAX-USD", "MATIC-USD"]
        if sel == "Forex":
            return ["EURUSD=X", "GBPUSD=X", "USDJPY=X", "AUDUSD=X", "USDCAD=X"]
        return DEFAULT_UNIVERSE

    def _start_scan(self):
        self.universe = self._resolve_universe()
        self.scan_index = 0
        self.rows = []
        self.table.setRowCount(0)
        self.scan_active = True
        self.log.append(f"Mix scan started: {len(self.universe)} symbols")
        self.scan_timer.start(400)

    def _stop_scan(self):
        self.scan_active = False
        self.scan_timer.stop()
        self.log.append(f"Scan stopped. Results: {len(self.rows)}")

    def _scan_next(self):
        if not self.scan_active or self.scan_busy:
            return
        if self.scan_index >= len(self.universe):
            self._stop_scan()
            return
        ticker = self.universe[self.scan_index]
        self.scan_index += 1
        self.scan_busy = True
        try:
            self._scan_ticker(ticker)
        except Exception as exc:
            self.log.append(f"[ERR] {ticker}: {exc}")
        finally:
            self.scan_busy = False

    def _scan_ticker(self, ticker: str):
        period = self.period_combo.currentText()
        interval = self.interval_combo.currentText()
        df = self.fetch_market_data(ticker, period, interval)
        tech_score = self._compute_tech_score(df)

        info = self.parent_window.fetch_ticker_info(ticker)
        fund_score = self._compute_fund_score(info)
        analyst_score = self._compute_analyst_score(info)
        mix_score = self._compute_mix_score(tech_score, fund_score, analyst_score)

        if mix_score < self.min_score_spin.value():
            return

        price = info.get("regularMarketPrice") or info.get("currentPrice") or 0.0
        target = info.get("targetMeanPrice")
        upside = ((target - price) / price * 100) if (target and price and price > 0) else None
        rec = info.get("recommendationKey", "n/a")

        row = {
            "Symbol": ticker,
            "Price": round(price, 2),
            "Tech Score": round(tech_score, 1),
            "Fund Score": round(fund_score, 1),
            "Analyst Score": round(analyst_score, 1),
            "Mix Score": round(mix_score, 1),
            "Recommendation": rec,
            "Upside%": round(upside, 1) if upside is not None else None,
        }
        self.rows.append(row)
        self.log.append(
            f"{ticker:8s}  Tech={tech_score:.0f}  Fund={fund_score:.0f}  Analyst={analyst_score:.0f}  Mix={mix_score:.0f}  {rec}"
        )
        self._refresh_table()

    def _refresh_table(self):
        sorted_rows = sorted(self.rows, key=lambda r: r.get("Mix Score", 0), reverse=True)
        self.table.setRowCount(len(sorted_rows))
        for row_idx, row in enumerate(sorted_rows):
            def _item(val, color=None):
                s = str(val) if val is not None else "—"
                it = QTableWidgetItem(s)
                it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                if color:
                    it.setForeground(QColor(color))
                return it

            mix = row.get("Mix Score", 50)
            mix_color = "#00d1b2" if mix >= 70 else ("#f6a500" if mix >= 40 else "#ff4d5a")
            self.table.setItem(row_idx, 0, QTableWidgetItem(row.get("Symbol", "")))
            self.table.setItem(row_idx, 1, _item(row.get("Price")))
            self.table.setItem(row_idx, 2, _item(row.get("Tech Score")))
            self.table.setItem(row_idx, 3, _item(row.get("Fund Score")))
            self.table.setItem(row_idx, 4, _item(row.get("Analyst Score")))
            self.table.setItem(row_idx, 5, _item(row.get("Mix Score"), mix_color))
            self.table.setItem(row_idx, 6, QTableWidgetItem(str(row.get("Recommendation", "—"))))
            self.table.setItem(row_idx, 7, _item(row.get("Upside%")))

    def _export(self):
        if not self.rows:
            QMessageBox.information(self, "No data", "Run scan first.")
            return
        default_path = os.path.join(CFG_FOLDER, f"mix_scan_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.csv")
        path, _ = QFileDialog.getSaveFileName(self, "Save results", default_path, "CSV (*.csv)")
        if path:
            pd.DataFrame(self.rows).to_csv(path, index=False)
            QMessageBox.information(self, "Saved", f"Saved to:\n{path}")


class AIChatDialog(QDialog):
    def __init__(self, parent, send_callback):
        super().__init__(parent)
        self.send_callback = send_callback
        self.setWindowTitle("AI Chat")
        self.resize(520, 420)
        self.setWindowFlags(self.windowFlags() | Qt.WindowMinMaxButtonsHint)
        layout = QVBoxLayout(self)
        self.history = QTextBrowser()
        self.input = QLineEdit()
        self.input.setPlaceholderText("Ask AI about this company...")
        self.send_btn = QPushButton("Send")
        self.send_btn.clicked.connect(self.send)
        row = QHBoxLayout(); row.addWidget(self.input, 1); row.addWidget(self.send_btn)
        layout.addWidget(self.history, 1)
        layout.addLayout(row)

    def send(self):
        prompt = self.input.text().strip()
        if not prompt:
            return
        self.send_callback(prompt, self.history)
        self.input.clear()


class BloombergTerminalWindow(QMainWindow, MarketDataMixin):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Bloomberg-style Market Terminal")
        self.resize(1700, 960)
        self.config = Config()

        self.cache = {}
        self.info_cache = {}
        self.child_windows = []
        self.current_df = pd.DataFrame()
        self.current_ticker = "SPY"
        self.current_period = "1y"
        self.current_interval = "1d"

        self.realtime_timer = QTimer(self)
        self.realtime_timer.timeout.connect(lambda: self.refresh_data(force_refresh=True))
        self.realtime_timer.start(30000)
        self.ticker_tape_timer = QTimer(self)
        self.ticker_tape_timer.timeout.connect(self.update_ticker_tape)
        self.ticker_tape_timer.start(40000)

        self.indicator_state = {
            "EMA20": True,
            "EMA50": True,
            "SMA20": False,
            "SMA50": False,
            "BOLL": True,
            "VWAP": True,
            "MACD": True,
            "RSI": True,
            "STOCH": True,
            "ATR": False,
            "ADX": False,
            "FIBO": False,
        }

        ensure_openai_key_file()
        self._build_ui()
        self._setup_menu()
        self._theme()
        QTimer.singleShot(0, lambda: self.refresh_data(force_refresh=True))

    def _build_ui(self):
        root = QWidget(); self.setCentralWidget(root)
        layout = QHBoxLayout(root)
        split = QSplitter(Qt.Horizontal)
        layout.addWidget(split)

        left = QWidget(); ll = QVBoxLayout(left)
        self.header = QLabel("Terminal")
        self.ticker_tape = QLabel("Loading ticker tape...")
        ll.addWidget(self.header)
        ll.addWidget(self.ticker_tape)

        self.chart_widget = pg.GraphicsLayoutWidget(); self.chart_widget.setBackground("#0b111c")
        ll.addWidget(self.chart_widget, 8)

        self.log = QTextBrowser(); self.log.setMaximumHeight(150)
        ll.addWidget(self.log, 2)

        right = QWidget(); rl = QVBoxLayout(right)
        form = QFormLayout()
        self.ticker_edit = QLineEdit(self.current_ticker)
        self.period_combo = QComboBox(); self.period_combo.addItems(["7d", "1mo", "3mo", "6mo", "1y", "2y", "5y"]); self.period_combo.setCurrentText(self.current_period)
        self.interval_combo = QComboBox(); self.interval_combo.addItems(["1m", "5m", "15m", "30m", "1h", "1d", "1wk", "1mo"]); self.interval_combo.setCurrentText(self.current_interval)
        form.addRow("Ticker", self.ticker_edit)
        form.addRow("Period", self.period_combo)
        form.addRow("Interval", self.interval_combo)
        rl.addLayout(form)

        rl.addWidget(QLabel("Indicators"))
        self.indicator_combo = QComboBox(); self.indicator_combo.addItems(list(self.indicator_state.keys()))
        self.toggle_indicator_btn = QPushButton("Toggle selected indicator")
        self.toggle_indicator_btn.clicked.connect(self.toggle_selected_indicator)
        self.enable_all_ind_btn = QPushButton("Enable all")
        self.enable_all_ind_btn.clicked.connect(lambda: self.set_all_indicators(True))
        self.disable_all_ind_btn = QPushButton("Disable all")
        self.disable_all_ind_btn.clicked.connect(lambda: self.set_all_indicators(False))
        self.active_indicators_view = QTextBrowser(); self.active_indicators_view.setMaximumHeight(90)
        rl.addWidget(self.indicator_combo)
        rl.addWidget(self.toggle_indicator_btn)
        rl.addWidget(self.enable_all_ind_btn)
        rl.addWidget(self.disable_all_ind_btn)
        rl.addWidget(self.active_indicators_view)
        self.refresh_active_indicators_view()

        self.profile_main = QTextBrowser(); self.profile_main.setMaximumHeight(220)
        self.order_book_main = QTextBrowser(); self.order_book_main.setMaximumHeight(120)
        self.main_ai_window = None

        rl.addWidget(QLabel("Company profile"))
        rl.addWidget(self.profile_main)
        rl.addWidget(QLabel("Order book"))
        rl.addWidget(self.order_book_main)
        rl.addWidget(QLabel("AI chat"))
        self.open_ai_chat_btn = QPushButton("Open AI chat window")
        self.open_ai_chat_btn.clicked.connect(self.open_ai_chat_window)
        rl.addWidget(self.open_ai_chat_btn)

        buttons = [
            ("Refresh", lambda: self.refresh_data(force_refresh=True)),
            ("Open dynamic screener", self.open_screener),
            ("Open backtest lab", self.open_backtest),
            ("Open financial dashboard", self.open_financial_dashboard),
            ("Open financial statements", self.open_financial_statements),
            ("Open Mix Scanner", self.open_mix_scanner),
        ]
        for title, callback in buttons:
            btn = QPushButton(title)
            btn.clicked.connect(callback)
            rl.addWidget(btn)
        rl.addStretch(1)

        for ctrl in [self.ticker_edit, self.period_combo, self.interval_combo, self.indicator_combo]:
            ctrl.setMinimumWidth(190)
            ctrl.setMinimumHeight(34)
        right.setMinimumWidth(360)

        split.addWidget(left); split.addWidget(right); split.setSizes([1280, 390]); split.setStretchFactor(0, 5); split.setStretchFactor(1, 2); split.setChildrenCollapsible(False)
        self._setup_watchlist_dock()

    def _setup_menu(self):
        tools_menu = self.menuBar().addMenu("Tools")
        backtest_action = tools_menu.addAction("Backtest Lab")
        backtest_action.triggered.connect(self.open_backtest)
        screener_action = tools_menu.addAction("Dynamic Screener")
        screener_action.triggered.connect(self.open_screener)
        dashboard_action = tools_menu.addAction("Financial Metrics Dashboard")
        dashboard_action.triggered.connect(self.open_financial_dashboard)
        statements_action = tools_menu.addAction("Financial Statements")
        statements_action.triggered.connect(self.open_financial_statements)
        mix_action = tools_menu.addAction("Mix Scanner")
        mix_action.triggered.connect(self.open_mix_scanner)
        tools_menu.addSeparator()
        watchlist_action = tools_menu.addAction("Toggle Watchlist Panel")
        watchlist_action.triggered.connect(
            lambda: self.watchlist_dock.setVisible(not self.watchlist_dock.isVisible())
        )

    def _theme(self):
        self.setStyleSheet(
            """
            QMainWindow, QWidget { background: #0b0f14; color: #d7deea; font-size: 11pt; }
            QLabel { color: #f6a500; font-weight: 600; }
            QLineEdit, QComboBox, QTextBrowser {
                background: #111823; border: 1px solid #263445; border-radius: 4px; padding: 6px; color: #e5edf7;
            }
            QPushButton { background: #1b2635; border: 1px solid #2f4057; border-radius: 4px; padding: 7px; color: #f0f4fb; }
            QPushButton:hover { background: #233247; }
            QCheckBox { color: #d7deea; }
            QSplitter::handle { background: #1a2433; }
            """
        )

    def open_ai_chat_window(self):
        if self.main_ai_window is None:
            self.main_ai_window = AIChatDialog(self, self.ask_ai_main)
        self.main_ai_window.show()
        self.main_ai_window.raise_()
        self.main_ai_window.activateWindow()

    def update_ticker_tape(self):
        symbols = [self.current_ticker] + DEFAULT_UNIVERSE[:14]
        seen = set(); unique = []
        for s in symbols:
            if s not in seen:
                unique.append(s); seen.add(s)
        parts = []
        for sym in unique[:12]:
            info = self.fetch_ticker_info(sym)
            price = info.get("regularMarketPrice", "n/a")
            prev = info.get("regularMarketPreviousClose")
            if isinstance(price, (int, float)) and isinstance(prev, (int, float)) and prev:
                chg = (price - prev) / prev * 100
                parts.append(f"{sym} {price:.2f} ({chg:+.2f}%)")
            else:
                parts.append(f"{sym} {price}")
        self.ticker_tape.setText("   |   ".join(parts))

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

    def update_main_profile(self):
        info = self.fetch_ticker_info(self.current_ticker)
        txt = [
            f"Name: {info.get('longName', self.current_ticker)}",
            f"Sector: {info.get('sector', 'n/a')} | Industry: {info.get('industry', 'n/a')}",
            f"MarketCap: {info.get('marketCap', 'n/a')} | EV: {info.get('enterpriseValue', 'n/a')}",
            f"PE/FwdPE: {info.get('trailingPE', 'n/a')} / {info.get('forwardPE', 'n/a')}",
            f"PB/PS: {info.get('priceToBook', 'n/a')} / {info.get('priceToSalesTrailing12Months', 'n/a')}",
            f"ROE/ROA: {info.get('returnOnEquity', 'n/a')} / {info.get('returnOnAssets', 'n/a')}",
            f"Debt/Equity: {info.get('debtToEquity', 'n/a')} | Current/Quick: {info.get('currentRatio', 'n/a')} / {info.get('quickRatio', 'n/a')}",
            f"Recommendation: {info.get('recommendationKey', 'n/a')} ({info.get('numberOfAnalystOpinions', 'n/a')} analysts)",
        ]
        self.profile_main.setText("\n".join(map(str, txt)))

    def update_order_book_main(self):
        info = self.fetch_ticker_info(self.current_ticker)
        lines = [
            f"Bid: {info.get('bid', 'n/a')} x {info.get('bidSize', 'n/a')}",
            f"Ask: {info.get('ask', 'n/a')} x {info.get('askSize', 'n/a')}",
            f"Last: {info.get('regularMarketPrice', 'n/a')} | PrevClose: {info.get('regularMarketPreviousClose', 'n/a')}",
            f"Day range: {info.get('dayLow', 'n/a')} - {info.get('dayHigh', 'n/a')}",
            f"Volume: {info.get('regularMarketVolume', 'n/a')}",
        ]
        self.order_book_main.setText("\n".join(map(str, lines)))

    def refresh_data(self, force_refresh=False):
        self.current_ticker = self.ticker_edit.text().strip().upper() or "SPY"
        self.current_period = self.period_combo.currentText()
        self.current_interval = self.interval_combo.currentText()

        df = self.fetch_market_data(self.current_ticker, self.current_period, self.current_interval, force_refresh=force_refresh)
        if df.empty:
            self.log.append(f"No data for {self.current_ticker}")
            return

        self.current_df = df
        self.chart_widget.setUpdatesEnabled(False)
        try:
            self.render_chart(df)
        finally:
            self.chart_widget.setUpdatesEnabled(True)
        self.update_main_profile()
        self.update_order_book_main()
        self.update_ticker_tape()

        signal, details = self.compute_signal(df)
        price = df["Close"].iloc[-1]
        now_txt = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S UTC")
        self.header.setText(f"{self.current_ticker} | {price:.2f} | Signal: {signal} | {now_txt}")
        self.log.append(f"[{now_txt}] {self.current_ticker} {signal} close={price:.2f}")
        self.log.append(details)
        self.persist_market_snapshot(signal, price)

    def refresh_active_indicators_view(self):
        active = [k for k, v in self.indicator_state.items() if v]
        self.active_indicators_view.setText("Active: " + ", ".join(active) if active else "Active: none")

    def set_all_indicators(self, enabled):
        for k in self.indicator_state:
            self.indicator_state[k] = bool(enabled)
        self.refresh_active_indicators_view()
        if not self.current_df.empty:
            self.render_chart(self.current_df)

    def toggle_selected_indicator(self):
        key = self.indicator_combo.currentText()
        if not key:
            return
        self.indicator_state[key] = not self.indicator_state.get(key, False)
        self.refresh_active_indicators_view()
        if not self.current_df.empty:
            self.render_chart(self.current_df)

    def render_chart(self, df):
        self.chart_widget.clear()
        df = df.tail(300).copy().reset_index(drop=True)
        x = np.arange(len(df))

        ax_price = self.chart_widget.addPlot(row=0, col=0); ax_price.showGrid(x=True, y=True, alpha=0.2)
        candles = CandlestickItem()
        candles.set_data([(i, float(r.Open), float(r.High), float(r.Low), float(r.Close)) for i, r in df.iterrows()])
        ax_price.addItem(candles)

        close, high, low, vol = df["Close"], df["High"], df["Low"], df["Volume"].fillna(0)
        if self.indicator_state["EMA20"]:
            ax_price.plot(x, close.ewm(span=20).mean(), pen=pg.mkPen("#f6a500", width=1.2))
        if self.indicator_state["EMA50"]:
            ax_price.plot(x, close.ewm(span=50).mean(), pen=pg.mkPen("#4ac6ff", width=1.2))
        if self.indicator_state["SMA20"]:
            ax_price.plot(x, close.rolling(20).mean(), pen=pg.mkPen("#b4ff39", width=1.2))
        if self.indicator_state["SMA50"]:
            ax_price.plot(x, close.rolling(50).mean(), pen=pg.mkPen("#f28bd3", width=1.2))
        if self.indicator_state["BOLL"]:
            mid = close.rolling(20).mean(); std = close.rolling(20).std()
            ax_price.plot(x, mid + 2 * std, pen=pg.mkPen("#9ea9b7", width=1.0))
            ax_price.plot(x, mid - 2 * std, pen=pg.mkPen("#9ea9b7", width=1.0))
        if self.indicator_state["VWAP"]:
            v = vol.replace(0, np.nan); typical = (high + low + close) / 3
            vwap = (typical * v).cumsum() / v.cumsum()
            ax_price.plot(x, vwap, pen=pg.mkPen("#ff8855", width=1.2))
        if self.indicator_state["ATR"]:
            atr = self.compute_atr(df, period=14)
            ax_price.plot(x, close + atr, pen=pg.mkPen("#6ac4ff", width=0.9, style=Qt.DotLine))
            ax_price.plot(x, close - atr, pen=pg.mkPen("#6ac4ff", width=0.9, style=Qt.DotLine))
        if self.indicator_state.get("FIBO"):
            self._draw_fibonacci(ax_price, df, x)

        # line logic and signals
        top = high.tail(80).max(); bottom = low.tail(80).min(); mid = (top + bottom) / 2
        ax_price.addLine(y=top, pen=pg.mkPen("#ff4d5a", width=1.1, style=Qt.DashLine))
        ax_price.addLine(y=bottom, pen=pg.mkPen("#00d1b2", width=1.1, style=Qt.DashLine))
        ax_price.addLine(y=mid, pen=pg.mkPen("#9ea9b7", width=1.0, style=Qt.DotLine))
        slope, intercept = np.polyfit(x[-80:], close.tail(80), 1)
        ax_price.plot(x, slope * x + intercept, pen=pg.mkPen("#c48bff", width=1.0))

        buy_pts, sell_pts = self.compute_line_entry_points(df)
        for x_pos, y_pos, _ in buy_pts:
            arrow = pg.ArrowItem(pos=(x_pos, y_pos), angle=-90, headLen=12, tailLen=10, brush="#00d1b2", pen=pg.mkPen("#00d1b2"))
            ax_price.addItem(arrow)
        for x_pos, y_pos, _ in sell_pts:
            arrow = pg.ArrowItem(pos=(x_pos, y_pos), angle=90, headLen=12, tailLen=10, brush="#ff4d5a", pen=pg.mkPen("#ff4d5a"))
            ax_price.addItem(arrow)

        ax_vol = self.chart_widget.addPlot(row=1, col=0); ax_vol.showGrid(x=True, y=True, alpha=0.15)
        vol_colors = ["#00d1b2" if c >= o else "#ff4d5a" for c, o in zip(df["Close"], df["Open"])]
        for i, v in enumerate(vol):
            ax_vol.addItem(pg.BarGraphItem(x=[i], height=[float(v)], width=0.7, brush=vol_colors[i]))

        row = 2
        if self.indicator_state["MACD"]:
            macd, sig, hist = self.compute_macd(df)
            ax_macd = self.chart_widget.addPlot(row=row, col=0); ax_macd.showGrid(x=True, y=True, alpha=0.15)
            ax_macd.plot(x, macd, pen=pg.mkPen("#00b8ff", width=1.1))
            ax_macd.plot(x, sig, pen=pg.mkPen("#ff8a00", width=1.1))
            for i, h in enumerate(hist):
                ax_macd.addItem(pg.BarGraphItem(x=[i], height=[float(h)], width=0.6, brush="#00d1b2" if h >= 0 else "#ff4d5a"))
            row += 1

        if self.indicator_state["RSI"]:
            rsi = self.compute_rsi(df)
            ax_rsi = self.chart_widget.addPlot(row=row, col=0); ax_rsi.showGrid(x=True, y=True, alpha=0.15)
            ax_rsi.plot(x, rsi, pen=pg.mkPen("#9f7fff", width=1.1))
            ax_rsi.addLine(y=70, pen=pg.mkPen("#ff4d5a", style=Qt.DashLine))
            ax_rsi.addLine(y=30, pen=pg.mkPen("#00d1b2", style=Qt.DashLine))
            row += 1

        if self.indicator_state["STOCH"]:
            k, d = self.compute_stochastic(df, 14, 3)
            ax_st = self.chart_widget.addPlot(row=row, col=0); ax_st.showGrid(x=True, y=True, alpha=0.15)
            ax_st.plot(x, k, pen=pg.mkPen("#ffd166", width=1.0))
            ax_st.plot(x, d, pen=pg.mkPen("#06d6a0", width=1.0))
            ax_st.addLine(y=80, pen=pg.mkPen("#ff4d5a", style=Qt.DashLine))
            ax_st.addLine(y=20, pen=pg.mkPen("#00d1b2", style=Qt.DashLine))
            row += 1

        if self.indicator_state["ADX"]:
            adx, pdi, mdi = self.compute_adx(df, 14)
            ax_adx = self.chart_widget.addPlot(row=row, col=0); ax_adx.showGrid(x=True, y=True, alpha=0.15)
            ax_adx.plot(x, adx, pen=pg.mkPen("#f6a500", width=1.1))
            ax_adx.plot(x, pdi, pen=pg.mkPen("#00d1b2", width=1.0))
            ax_adx.plot(x, mdi, pen=pg.mkPen("#ff4d5a", width=1.0))
            ax_adx.addLine(y=20, pen=pg.mkPen("#9ea9b7", style=Qt.DashLine))

        self.chart_widget.ci.layout.setRowStretchFactor(0, 4)

    def _build_main_ai_context(self):
        df = self.current_df if self.current_df is not None else pd.DataFrame()
        info = self.fetch_ticker_info(self.current_ticker)
        votes = self.indicator_votes(df) if not df.empty else {}
        indicator_values = self.indicator_numeric_snapshot(df) if not df.empty else {}
        active_indicators = [k for k, v in self.indicator_state.items() if v]
        fin_payload = self._build_main_financial_payload()
        valuation_snapshot = {
            "currentPrice": info.get("currentPrice") or info.get("regularMarketPrice"),
            "marketCap": info.get("marketCap"),
            "trailingPE": info.get("trailingPE"),
            "forwardPE": info.get("forwardPE"),
            "priceToBook": info.get("priceToBook"),
            "enterpriseToEbitda": info.get("enterpriseToEbitda"),
            "dividendYield": info.get("dividendYield"),
        }
        context = {
            "ticker": self.current_ticker,
            "financial_reports": fin_payload,
            "price_last": float(df["Close"].iloc[-1]) if not df.empty else None,
            "indicator_votes": votes,
            "indicator_values": indicator_values,
            "active_indicators": active_indicators,
            "line_signal": self.line_signal(df) if not df.empty else "NEUTRAL",
            "trend_behavior": "uptrend" if indicator_values.get("trend_slope_80", 0) > 0 else "downtrend",
            "line_coords": {
                "top": float(df["High"].tail(80).max()) if not df.empty and len(df) >= 80 else None,
                "bottom": float(df["Low"].tail(80).min()) if not df.empty and len(df) >= 80 else None,
            },
            "profile": {
                "sector": info.get("sector"),
                "industry": info.get("industry"),
                "marketCap": info.get("marketCap"),
                "trailingPE": info.get("trailingPE"),
                "forwardPE": info.get("forwardPE"),
                "recommendationKey": info.get("recommendationKey"),
            },
            "valuation_snapshot": valuation_snapshot,
        }
        return context

    def _build_main_financial_payload(self):
        try:
            tk = yfinance.Ticker(self.current_ticker)
            fin = getattr(tk, "income_stmt", pd.DataFrame())
            bal = getattr(tk, "balance_sheet", pd.DataFrame())
            cf = getattr(tk, "cash_flow", pd.DataFrame())
            if fin is None or fin.empty:
                fin = tk.financials
            if bal is None or bal.empty:
                bal = tk.balance_sheet
            if cf is None or cf.empty:
                cf = tk.cashflow

            def normalize(fr):
                if fr is None or fr.empty:
                    return pd.DataFrame()
                idx_dt = pd.to_datetime(fr.index, errors='coerce')
                col_dt = pd.to_datetime(fr.columns, errors='coerce')
                return fr.T if idx_dt.notna().sum() > col_dt.notna().sum() else fr

            fin = normalize(fin)
            bal = normalize(bal)
            cf = normalize(cf)

            def row(fr, names):
                if fr is None or fr.empty:
                    return pd.Series(dtype=float)
                norm = {"".join(ch for ch in str(i).lower() if ch.isalnum()): i for i in fr.index}
                for nm in names:
                    k = nm if nm in fr.index else norm.get("".join(ch for ch in nm.lower() if ch.isalnum()))
                    if k in fr.index:
                        s = pd.to_numeric(fr.loc[k], errors='coerce')
                        s.index = pd.to_datetime(s.index, errors='coerce')
                        return s.dropna().sort_index()
                return pd.Series(dtype=float)

            rev = row(fin, ["Total Revenue", "Revenue", "Operating Revenue"])
            ni = row(fin, ["Net Income", "Net Income Common Stockholders"])
            ocf = row(cf, ["Operating Cash Flow", "Cash Flow From Continuing Operating Activities"])
            capex = row(cf, ["Capital Expenditure", "Capital Expenditures", "Purchase Of Property Plant And Equipment"])
            fcf = ocf + capex if not ocf.empty and not capex.empty else pd.Series(dtype=float)

            return {
                "income_statement": self._json_safe(fin.head(15).to_dict()) if not fin.empty else {},
                "balance_sheet": self._json_safe(bal.head(15).to_dict()) if not bal.empty else {},
                "cash_flow": self._json_safe(cf.head(15).to_dict()) if not cf.empty else {},
                "derived": self._json_safe({
                    "revenue_yoy_pct": float(rev.pct_change().iloc[-1] * 100) if len(rev) > 1 else None,
                    "net_income_yoy_pct": float(ni.pct_change().iloc[-1] * 100) if len(ni) > 1 else None,
                    "operating_cf_yoy_pct": float(ocf.pct_change().iloc[-1] * 100) if len(ocf) > 1 else None,
                    "free_cash_flow_last": float(fcf.iloc[-1]) if len(fcf) else None,
                }),
            }
        except Exception:
            return {"income_statement": {}, "balance_sheet": {}, "cash_flow": {}, "derived": {}}

    def ask_ai_main(self, prompt, output_widget):
        if not prompt:
            return

        # reuse StockDetails-style key loader semantics
        api_key = os.environ.get("OPENAI_API_KEY", "").strip()
        if not api_key:
            ensure_openai_key_file()
            try:
                with open(OPENAI_KEY_FILE, "r", encoding="utf-8") as fh:
                    for raw in fh:
                        line = raw.strip()
                        if not line or line.startswith("#"):
                            continue
                        if line.upper().startswith("OPENAI_API_KEY") and "=" in line:
                            api_key = line.split("=", 1)[1].strip().strip('"').strip("'")
                            break
                        if line.startswith("sk-"):
                            api_key = line
                            break
            except Exception:
                api_key = ""

        if not api_key or api_key in {"sk-", "sk-..."}:
            output_widget.append(f"[System] Invalid API key. Put OPENAI_API_KEY=sk-... in {OPENAI_KEY_FILE}")
            return

        context = self._build_main_ai_context()
        financial_block = json.dumps(context.get("financial_reports", {}), ensure_ascii=False, default=str)[:22000]
        technical_block = json.dumps({
            "ticker": context.get("ticker"),
            "price_last": context.get("price_last"),
            "indicator_votes": context.get("indicator_votes"),
            "indicator_values": context.get("indicator_values"),
            "active_indicators": context.get("active_indicators"),
            "line_signal": context.get("line_signal"),
            "line_coords": context.get("line_coords"),
            "valuation_snapshot": context.get("valuation_snapshot"),
            "profile": context.get("profile"),
        }, ensure_ascii=False, default=str)[:14000]

        payload = {
            "model": "gpt-4o-mini",
            "messages": [
                {"role": "system", "content": "You are a trading assistant. Use ONLY app context: technical indicators, valuation snapshot, and provided financial reports (income statement, balance sheet, cash flow, derived ratios). Base conclusions strictly on these numbers. No external market data."},
                {"role": "user", "content": f"Financial reports JSON:\n{financial_block}\n\nTechnical/valuation context JSON:\n{technical_block}\n\nQuestion:\n{prompt}"},
            ],
            "temperature": 0.2,
        }
        req = request.Request(
            "https://api.openai.com/v1/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json", "Authorization": f"Bearer {api_key}"},
            method="POST",
        )

        output_widget.append(f"[You] {prompt}")
        try:
            with request.urlopen(req, timeout=45) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            ans = data.get("choices", [{}])[0].get("message", {}).get("content", "No answer")
        except Exception as exc:
            ans = f"Request failed: {exc}"
        output_widget.append(f"[AI] {ans}")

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
            frame = pd.read_csv(path)
            frame = pd.concat([frame, pd.DataFrame([row])], ignore_index=True)
        else:
            frame = pd.DataFrame([row])
        frame.tail(4000).to_csv(path, index=False)

    def load_universe(self, source_name):
        mapping = {
            "Nasdaq": "nasdaq.csv",
            "NYSE": "nyse.csv",
            "S&P 500": "sp500.csv",
            "Crypto": "Crypto (OPT Sharp Ratio).csv",
            "Forex": "forex.csv",
            "My list": "company_list.csv",
        }
        if source_name == "Top 200":
            return DEFAULT_UNIVERSE
        fname = mapping.get(source_name)
        if not fname:
            return DEFAULT_UNIVERSE
        path = os.path.join(CFG_FOLDER, fname)
        if not os.path.exists(path):
            return DEFAULT_UNIVERSE
        try:
            df = pd.read_csv(path)
        except Exception:
            return DEFAULT_UNIVERSE
        if "Symbol" not in df.columns:
            return DEFAULT_UNIVERSE
        return [str(x).strip().upper() for x in df["Symbol"].dropna().head(3000)]

    def open_financial_statements(self):
        ticker = self.ticker_edit.text().strip().upper() or self.current_ticker
        wnd = FinancialStatementsWindow(self, ticker)
        wnd.exec_()

    def open_stock_window(self, ticker):
        wnd = StockDetailsWindow(self, ticker, self.current_period, self.current_interval)
        wnd.show()
        self.child_windows.append(wnd)

    def open_backtest(self):
        wnd = BacktestWindow(self)
        wnd.show()
        self.child_windows.append(wnd)

    def open_metrics_trends(self):
        wnd = MetricsTrendsWindow(self)
        wnd.show()
        self.child_windows.append(wnd)

    def open_financial_dashboard(self):
        wnd = FinancialMetricsDashboardWindow(self)
        wnd.show()
        self.child_windows.append(wnd)

    def open_screener(self):
        wnd = ScreenerWindow(self)
        wnd.show()
        self.child_windows.append(wnd)

    def open_mix_scanner(self):
        wnd = MixScannerWindow(self)
        wnd.show()
        self.child_windows.append(wnd)

    # ------------------------------------------------------------------
    # Watchlist dock
    # ------------------------------------------------------------------
    def _setup_watchlist_dock(self):
        self.watchlist_widget = WatchlistWidget(self)
        self.watchlist_dock = QDockWidget("Watchlist", self)
        self.watchlist_dock.setWidget(self.watchlist_widget)
        self.watchlist_dock.setAllowedAreas(Qt.LeftDockWidgetArea | Qt.RightDockWidgetArea | Qt.BottomDockWidgetArea)
        self.addDockWidget(Qt.BottomDockWidgetArea, self.watchlist_dock)
        self.watchlist_widget.ticker_selected.connect(self.load_ticker_from_watchlist)

    def load_ticker_from_watchlist(self, ticker: str):
        self.ticker_edit.setText(ticker)
        self.refresh_data(force_refresh=True)

    # ------------------------------------------------------------------
    # Fibonacci retracement
    # ------------------------------------------------------------------
    def _draw_fibonacci(self, ax_price, df, x):
        LEVELS = [0.0, 0.236, 0.382, 0.5, 0.618, 0.786, 1.0]
        COLORS = ["#00d1b2", "#4ac6ff", "#b4ff39", "#f6a500", "#f28bd3", "#c48bff", "#ff4d5a"]
        swing_high = float(df["High"].max())
        swing_low = float(df["Low"].min())
        price_range = swing_high - swing_low
        if price_range <= 0:
            return
        for lvl, color in zip(LEVELS, COLORS):
            price = swing_low + price_range * (1.0 - lvl)
            line = pg.InfiniteLine(
                pos=price, angle=0,
                pen=pg.mkPen(color, width=1.0, style=Qt.DashLine)
            )
            ax_price.addItem(line)
            label = pg.TextItem(
                text=f"{lvl * 100:.1f}%  {price:.2f}",
                color=color, anchor=(0, 0.5)
            )
            label.setPos(float(x[-1]) * 0.98, price)
            ax_price.addItem(label)


class MetricChartCard(QWidget):
    def __init__(self, title, value_type, series, description="", formula="", chart_type="line", overlay_series=None):
        super().__init__()
        self.value_type = value_type
        self.series = series
        self.overlay_series = overlay_series
        self.chart_type = chart_type
        self.definition = description
        self.formula = formula

        lay = QVBoxLayout(self)
        self.title = QLabel(title)
        self.subtitle = QLabel(description)
        self.subtitle.setStyleSheet("color:#9ea9b7;font-size:9pt;")
        self.state_label = QLabel("")
        self.state_label.setStyleSheet("color:#f6a500;font-size:9pt;")
        self.plot = pg.PlotWidget()
        self.plot.setBackground("#0b111c")
        self.plot.showGrid(x=True, y=True, alpha=0.15)
        self.plot.setMinimumHeight(240)
        self.setMinimumHeight(300)

        self.title.setToolTip(f"{title}\n\n{description}\n\nFormula: {formula or 'n/a'}")
        lay.addWidget(self.title)
        if description:
            lay.addWidget(self.subtitle)
        lay.addWidget(self.state_label)
        lay.addWidget(self.plot)
        self._render()

    def _fmt(self, val):
        if val is None or (isinstance(val, float) and np.isnan(val)):
            return "n/a"
        if self.value_type == "percent":
            return f"{val:.2f}%"
        if self.value_type == "currency":
            return f"${val:,.2f}"
        if self.value_type == "perShare":
            return f"${val:.4f}"
        if self.value_type == "integer":
            return f"{int(val):,}"
        return f"{val:.4f}"

    def _render(self):
        self.plot.clear()
        self.state_label.setText("")
        if self.series is None or len(self.series.dropna()) == 0:
            self.plot.setTitle("Insufficient data")
            return

        s = self.series.dropna()
        if len(s) < 6:
            self.state_label.setText("Limited historical data")

        xs = np.arange(len(s))
        ys = s.astype(float).values
        labels = [str(i)[:10] for i in s.index]
        step = max(1, len(labels) // 8)
        tick_pairs = [(i, labels[i]) for i in range(0, len(labels), step)]
        if tick_pairs[-1][0] != len(labels) - 1:
            tick_pairs.append((len(labels) - 1, labels[-1]))
        self.plot.getAxis('bottom').setTicks([tick_pairs])
        self.plot.getAxis('bottom').setHeight(55)
        self.plot.getAxis('left').setWidth(75)

        pen = pg.mkPen("#4ac6ff", width=1.8)
        if self.chart_type == "bar":
            bars = pg.BarGraphItem(x=xs, height=ys, width=0.6, brush="#4ac6ff")
            self.plot.addItem(bars)
        else:
            line = self.plot.plot(xs, ys, pen=pen, symbol='o', symbolSize=4, symbolBrush="#f6a500")
            fill = pg.FillBetweenItem(line, self.plot.plot(xs, np.zeros_like(ys), pen=None), brush=(74, 198, 255, 40))
            self.plot.addItem(fill)

        if self.overlay_series is not None and len(self.overlay_series.dropna()) > 1:
            ov = self.overlay_series.dropna()
            ix = ov.index.intersection(s.index)
            if len(ix) > 1:
                base_metric = s.loc[ix].iloc[0]
                base_price = ov.loc[ix].iloc[0]
                if base_metric not in [0, np.nan] and base_price not in [0, np.nan]:
                    m_norm = (s.loc[ix] / base_metric) * 100
                    p_norm = (ov.loc[ix] / base_price) * 100
                    x2 = np.arange(len(ix))
                    self.plot.plot(x2, p_norm.values.astype(float), pen=pg.mkPen("#ff8a00", width=1.4, style=Qt.DashLine), symbol=None)
                    self.plot.plot(x2, m_norm.values.astype(float), pen=pg.mkPen("#4ac6ff", width=1.8))
                    self.state_label.setText((self.state_label.text() + " | " if self.state_label.text() else "") + "Overlay: normalized vs price")

        self._x_vals = xs
        self._y_vals = ys
        self._labels = labels
        if hasattr(self, "_proxy") and self._proxy is not None:
            self._proxy = None
        self._proxy = pg.SignalProxy(self.plot.scene().sigMouseMoved, rateLimit=60, slot=self._on_mouse_moved)

        self.plot.setTitle(f"Latest: {self._fmt(float(ys[-1]))} | {labels[-1]}")

    def _on_mouse_moved(self, evt):
        if self.series is None or len(getattr(self, "_x_vals", [])) == 0:
            return
        pos = evt[0]
        vb = self.plot.getPlotItem().vb
        if not self.plot.sceneBoundingRect().contains(pos):
            return
        mouse_point = vb.mapSceneToView(pos)
        x = int(round(mouse_point.x()))
        if x < 0 or x >= len(self._x_vals):
            return
        y = float(self._y_vals[x])
        label = self._labels[x]
        QToolTip.showText(self.plot.mapToGlobal(self.plot.mapFromScene(pos)), f"{label}\n{self._fmt(y)}")


class FinancialMetricsDashboardWindow(QDialog, MarketDataMixin):
    CATEGORY_ORDER = [
        "Growth", "Margins", "Profitability / Returns", "Cash Flow", "Liquidity",
        "Debt / Solvency", "Valuation", "Efficiency", "Financial Health / Risk",
        "Per-share Metrics", "Optional Sector Metrics",
    ]

    def __init__(self, parent):
        super().__init__(parent)
        self.parent_window = parent
        self.cache = parent.cache
        self.setWindowTitle("Financial Metrics Dashboard")
        self.resize(1860, 1080)
        self.setWindowFlags(self.windowFlags() | Qt.WindowMinMaxButtonsHint)
        self._build_ui()
        self._theme()
        self._grouped_metrics = {}

    @staticmethod
    def _norm_name(text):
        return "".join(ch for ch in str(text).lower() if ch.isalnum())

    @classmethod
    def _normalize_frame(cls, frame):
        if frame is None or not isinstance(frame, pd.DataFrame) or frame.empty:
            return pd.DataFrame()
        df = frame.copy()
        idx_dt = pd.to_datetime(df.index, errors='coerce')
        col_dt = pd.to_datetime(df.columns, errors='coerce')
        if idx_dt.notna().sum() > col_dt.notna().sum():
            df = df.T
        return df

    @staticmethod
    def _first_non_empty(*frames):
        for fr in frames:
            if isinstance(fr, pd.DataFrame) and not fr.empty:
                return fr
        return pd.DataFrame()

    @staticmethod
    def _safe_div(a, b):
        try:
            return a / b.replace(0, np.nan)
        except Exception:
            return pd.Series(dtype=float)

    @classmethod
    def _to_series(cls, frame, names):
        if frame is None or frame.empty:
            return pd.Series(dtype=float)
        index_map = {cls._norm_name(idx): idx for idx in frame.index}
        for nm in names:
            row_key = nm if nm in frame.index else index_map.get(cls._norm_name(nm))
            if row_key in frame.index:
                s = pd.to_numeric(frame.loc[row_key], errors="coerce")
                s.index = pd.to_datetime(s.index, errors='coerce')
                s = s.dropna().sort_index()
                return s
        return pd.Series(dtype=float)

    def _get_frames(self, ticker, freq):
        tk = yfinance.Ticker(ticker)
        q = freq == "Quarterly"
        def safe(fn):
            try:
                return fn() if callable(fn) else pd.DataFrame()
            except Exception:
                return pd.DataFrame()
        if q:
            fin = self._first_non_empty(
                safe(lambda: tk.get_income_stmt(freq="quarterly")),
                getattr(tk, "quarterly_income_stmt", pd.DataFrame()),
                tk.quarterly_financials,
            )
            bal = self._first_non_empty(
                safe(lambda: tk.get_balance_sheet(freq="quarterly")),
                getattr(tk, "quarterly_balance_sheet", pd.DataFrame()),
            )
            cf = self._first_non_empty(
                safe(lambda: tk.get_cashflow(freq="quarterly")),
                getattr(tk, "quarterly_cash_flow", pd.DataFrame()),
                tk.quarterly_cashflow,
            )
        else:
            fin = self._first_non_empty(
                safe(lambda: tk.get_income_stmt(freq="yearly")),
                getattr(tk, "income_stmt", pd.DataFrame()),
                tk.financials,
            )
            bal = self._first_non_empty(
                safe(lambda: tk.get_balance_sheet(freq="yearly")),
                getattr(tk, "balance_sheet", pd.DataFrame()),
            )
            cf = self._first_non_empty(
                safe(lambda: tk.get_cashflow(freq="yearly")),
                getattr(tk, "cash_flow", pd.DataFrame()),
                tk.cashflow,
            )
        return self._normalize_frame(fin), self._normalize_frame(bal), self._normalize_frame(cf), tk.info or {}

    @staticmethod
    def _const_series(value, index):
        if index is None or len(index) == 0 or value is None:
            return pd.Series(dtype=float)
        return pd.Series([value] * len(index), index=index)

    @staticmethod
    def _limit_points(series, freq):
        if series is None or not isinstance(series, pd.Series):
            return pd.Series(dtype=float)
        s = series.dropna().sort_index()
        if s.empty:
            return s
        if freq == "Annual":
            if isinstance(s.index, pd.DatetimeIndex):
                end = s.index.max()
                start = end - pd.DateOffset(years=15)
                s = s[s.index >= start]
            return s.tail(15)
        return s.tail(60)

    @staticmethod
    def metric_registry():
        return {
            # Growth
            "revenue": {"displayName": "Revenue", "category": "Growth", "valueType": "currency", "description": "Top-line sales.", "formula": "Reported"},
            "revenue_yoy": {"displayName": "Revenue Growth YoY", "category": "Growth", "valueType": "percent", "description": "Year-over-year growth.", "formula": "Revenue_t/Revenue_t-1 - 1"},
            "revenue_qoq": {"displayName": "Revenue Growth QoQ", "category": "Growth", "valueType": "percent", "description": "Quarter-over-quarter growth.", "formula": "Revenue_t/Revenue_t-1 - 1"},
            "revenue_cagr": {"displayName": "Revenue CAGR", "category": "Growth", "valueType": "percent", "description": "Compounded growth.", "formula": "(Last/First)^(1/n)-1"},
            "gross_profit": {"displayName": "Gross Profit", "category": "Growth", "valueType": "currency", "description": "Revenue minus COGS.", "formula": "Reported"},
            "gross_profit_growth": {"displayName": "Gross Profit Growth", "category": "Growth", "valueType": "percent", "description": "Growth in gross profit.", "formula": "GP_t/GP_t-1 - 1"},
            "operating_income": {"displayName": "Operating Income", "category": "Growth", "valueType": "currency", "description": "Operating profit.", "formula": "Reported"},
            "operating_income_growth": {"displayName": "Operating Income Growth", "category": "Growth", "valueType": "percent", "description": "Growth in op income.", "formula": "OI_t/OI_t-1 - 1"},
            "ebitda": {"displayName": "EBITDA", "category": "Growth", "valueType": "currency", "description": "Earnings before D&A.", "formula": "Reported"},
            "ebitda_growth": {"displayName": "EBITDA Growth", "category": "Growth", "valueType": "percent", "description": "Growth in EBITDA.", "formula": "EBITDA_t/EBITDA_t-1 - 1"},
            "ebit": {"displayName": "EBIT", "category": "Growth", "valueType": "currency", "description": "Operating earnings.", "formula": "Reported"},
            "net_income": {"displayName": "Net Income", "category": "Growth", "valueType": "currency", "description": "Bottom-line earnings.", "formula": "Reported"},
            "net_income_growth": {"displayName": "Net Income Growth", "category": "Growth", "valueType": "percent", "description": "Growth in net income.", "formula": "NI_t/NI_t-1 - 1"},
            "eps_basic": {"displayName": "EPS Basic", "category": "Growth", "valueType": "perShare", "description": "Earnings per share.", "formula": "Net Income / Shares"},
            "eps_diluted": {"displayName": "EPS Diluted", "category": "Growth", "valueType": "perShare", "description": "Diluted earnings per share.", "formula": "Net Income / Diluted Shares"},
            "eps_growth": {"displayName": "EPS Growth", "category": "Growth", "valueType": "percent", "description": "Growth in EPS.", "formula": "EPS_t/EPS_t-1 - 1"},
            "operating_cash_flow": {"displayName": "Operating Cash Flow", "category": "Cash Flow", "valueType": "currency", "description": "Cash from operations.", "formula": "Reported"},
            "operating_cash_flow_growth": {"displayName": "Operating Cash Flow Growth", "category": "Cash Flow", "valueType": "percent", "description": "Growth in OCF.", "formula": "OCF_t/OCF_t-1 - 1"},
            "free_cash_flow": {"displayName": "Free Cash Flow", "category": "Cash Flow", "valueType": "currency", "description": "Cash after capex.", "formula": "OCF - CapEx"},
            "free_cash_flow_growth": {"displayName": "Free Cash Flow Growth", "category": "Cash Flow", "valueType": "percent", "description": "Growth in FCF.", "formula": "FCF_t/FCF_t-1 - 1"},
            "dividend_per_share": {"displayName": "Dividend per Share", "category": "Per-share Metrics", "valueType": "perShare", "description": "Dividend distributed per share.", "formula": "Dividends / Shares"},
            "dividend_growth": {"displayName": "Dividend Growth", "category": "Per-share Metrics", "valueType": "percent", "description": "Growth in DPS.", "formula": "DPS_t/DPS_t-1 - 1"},
            "share_count": {"displayName": "Share Count Outstanding", "category": "Per-share Metrics", "valueType": "integer", "description": "Outstanding shares.", "formula": "Reported"},
            "share_count_dilution": {"displayName": "Share Count Dilution", "category": "Per-share Metrics", "valueType": "percent", "description": "Growth in shares (dilution).", "formula": "Shares_t/Shares_t-1 - 1"},

            # Margins
            "gross_margin": {"displayName": "Gross Margin", "category": "Margins", "valueType": "percent", "description": "Gross profit margin.", "formula": "Gross Profit / Revenue"},
            "operating_margin": {"displayName": "Operating Margin", "category": "Margins", "valueType": "percent", "description": "Operating margin.", "formula": "Operating Income / Revenue"},
            "ebitda_margin": {"displayName": "EBITDA Margin", "category": "Margins", "valueType": "percent", "description": "EBITDA margin.", "formula": "EBITDA / Revenue"},
            "ebit_margin": {"displayName": "EBIT Margin", "category": "Margins", "valueType": "percent", "description": "EBIT margin.", "formula": "EBIT / Revenue"},
            "net_profit_margin": {"displayName": "Net Profit Margin", "category": "Margins", "valueType": "percent", "description": "Net margin.", "formula": "Net Income / Revenue"},
            "free_cash_flow_margin": {"displayName": "FCF Margin", "category": "Margins", "valueType": "percent", "description": "FCF margin.", "formula": "FCF / Revenue"},
            "operating_cash_flow_margin": {"displayName": "Operating Cash Flow Margin", "category": "Margins", "valueType": "percent", "description": "OCF margin.", "formula": "OCF / Revenue"},
            "pretax_margin": {"displayName": "Pretax Margin", "category": "Margins", "valueType": "percent", "description": "Pretax margin.", "formula": "Pretax Income / Revenue"},

            # Profitability / Returns
            "roe": {"displayName": "ROE", "category": "Profitability / Returns", "valueType": "percent", "description": "Return on equity.", "formula": "Net Income / Avg Equity"},
            "roa": {"displayName": "ROA", "category": "Profitability / Returns", "valueType": "percent", "description": "Return on assets.", "formula": "Net Income / Avg Assets"},
            "roic": {"displayName": "ROIC", "category": "Profitability / Returns", "valueType": "percent", "description": "Return on invested capital.", "formula": "Operating Income / (Debt+Equity)"},
            "roce": {"displayName": "ROCE", "category": "Profitability / Returns", "valueType": "percent", "description": "Return on capital employed.", "formula": "EBIT / (Assets - Current Liabilities)"},
            "rotic": {"displayName": "Return on Invested Capital (After Tax)", "category": "Profitability / Returns", "valueType": "percent", "description": "After-tax return on invested capital.", "formula": "NOPAT / Invested Capital"},

            # Cash Flow quality and extras
            "cash_conversion": {"displayName": "Cash Conversion (FCF / Net Income)", "category": "Cash Flow", "valueType": "ratio", "description": "Earnings converted to free cash.", "formula": "FCF / Net Income"},
            "accrual_ratio": {"displayName": "Accrual Ratio", "category": "Financial Health / Risk", "valueType": "ratio", "description": "Quality of earnings proxy.", "formula": "(NI - OCF) / Avg Assets"},
            "capex": {"displayName": "CapEx", "category": "Cash Flow", "valueType": "currency", "description": "Capital expenditures.", "formula": "Reported"},
            "capex_revenue": {"displayName": "CapEx / Revenue", "category": "Cash Flow", "valueType": "ratio", "description": "CapEx intensity.", "formula": "CapEx / Revenue"},
            "capex_ocf": {"displayName": "CapEx / Operating Cash Flow", "category": "Cash Flow", "valueType": "ratio", "description": "CapEx burden on OCF.", "formula": "CapEx / OCF"},
            "sbc": {"displayName": "SBC", "category": "Cash Flow", "valueType": "currency", "description": "Stock-based compensation.", "formula": "Reported"},
            "sbc_revenue": {"displayName": "SBC / Revenue", "category": "Cash Flow", "valueType": "percent", "description": "SBC load on revenue.", "formula": "SBC / Revenue"},

            # Liquidity
            "current_ratio": {"displayName": "Current Ratio", "category": "Liquidity", "valueType": "ratio", "description": "Short-term liquidity.", "formula": "Current Assets / Current Liabilities"},
            "quick_ratio": {"displayName": "Quick Ratio", "category": "Liquidity", "valueType": "ratio", "description": "Acid-test ratio.", "formula": "(Current Assets - Inventory) / Current Liabilities"},
            "cash_ratio": {"displayName": "Cash Ratio", "category": "Liquidity", "valueType": "ratio", "description": "Most conservative liquidity ratio.", "formula": "Cash / Current Liabilities"},
            "working_capital": {"displayName": "Working Capital", "category": "Liquidity", "valueType": "currency", "description": "Current assets minus current liabilities.", "formula": "CA - CL"},
            "operating_cash_flow_ratio": {"displayName": "Operating Cash Flow Ratio", "category": "Liquidity", "valueType": "ratio", "description": "OCF coverage of current liabilities.", "formula": "OCF / Current Liabilities"},

            # Debt/Solvency
            "total_debt": {"displayName": "Total Debt", "category": "Debt / Solvency", "valueType": "currency", "description": "Total debt load.", "formula": "Reported"},
            "short_term_debt": {"displayName": "Short-term Debt", "category": "Debt / Solvency", "valueType": "currency", "description": "Debt due within one year.", "formula": "Reported"},
            "long_term_debt": {"displayName": "Long-term Debt", "category": "Debt / Solvency", "valueType": "currency", "description": "Debt due after one year.", "formula": "Reported"},
            "net_debt": {"displayName": "Net Debt", "category": "Debt / Solvency", "valueType": "currency", "description": "Debt net of cash.", "formula": "Total Debt - Cash"},
            "debt_to_equity": {"displayName": "Debt to Equity", "category": "Debt / Solvency", "valueType": "ratio", "description": "Leverage ratio.", "formula": "Debt / Equity"},
            "debt_to_assets": {"displayName": "Debt to Assets", "category": "Debt / Solvency", "valueType": "ratio", "description": "Debt burden on assets.", "formula": "Debt / Assets"},
            "net_debt_to_ebitda": {"displayName": "Net Debt to EBITDA", "category": "Debt / Solvency", "valueType": "ratio", "description": "Debt service pressure.", "formula": "Net Debt / EBITDA"},
            "total_debt_to_ebitda": {"displayName": "Total Debt to EBITDA", "category": "Debt / Solvency", "valueType": "ratio", "description": "Debt service pressure.", "formula": "Total Debt / EBITDA"},
            "interest_coverage": {"displayName": "Interest Coverage", "category": "Debt / Solvency", "valueType": "ratio", "description": "Ability to service interest.", "formula": "EBIT / Interest Expense"},
            "fixed_charge_coverage": {"displayName": "Fixed Charge Coverage", "category": "Debt / Solvency", "valueType": "ratio", "description": "Fixed obligations coverage proxy.", "formula": "(EBIT + Lease) / (Interest + Lease)"},
            "equity_ratio": {"displayName": "Equity Ratio", "category": "Debt / Solvency", "valueType": "ratio", "description": "Equity financed assets share.", "formula": "Equity / Assets"},

            # Valuation
            "market_cap": {"displayName": "Market Cap", "category": "Valuation", "valueType": "currency", "description": "Equity market value.", "formula": "Price * Shares"},
            "enterprise_value": {"displayName": "Enterprise Value", "category": "Valuation", "valueType": "currency", "description": "Firm value.", "formula": "Market Cap + Debt - Cash"},
            "pe": {"displayName": "P/E", "category": "Valuation", "valueType": "ratio", "description": "Price to earnings.", "formula": "Price / EPS"},
            "forward_pe": {"displayName": "Forward P/E", "category": "Valuation", "valueType": "ratio", "description": "Forward valuation.", "formula": "Reported"},
            "ps": {"displayName": "P/S", "category": "Valuation", "valueType": "ratio", "description": "Price to sales.", "formula": "Market Cap / Revenue"},
            "pb": {"displayName": "P/B", "category": "Valuation", "valueType": "ratio", "description": "Price to book.", "formula": "Market Cap / Equity"},
            "pfcf": {"displayName": "P/FCF", "category": "Valuation", "valueType": "ratio", "description": "Price to free cash flow.", "formula": "Market Cap / FCF"},
            "ev_revenue": {"displayName": "EV/Revenue", "category": "Valuation", "valueType": "ratio", "description": "Enterprise value to revenue.", "formula": "EV / Revenue"},
            "ev_sales": {"displayName": "EV/Sales", "category": "Valuation", "valueType": "ratio", "description": "Enterprise value to sales.", "formula": "EV / Sales"},
            "ev_ebitda": {"displayName": "EV/EBITDA", "category": "Valuation", "valueType": "ratio", "description": "Enterprise value to EBITDA.", "formula": "EV / EBITDA"},
            "ev_ebit": {"displayName": "EV/EBIT", "category": "Valuation", "valueType": "ratio", "description": "Enterprise value to EBIT.", "formula": "EV / EBIT"},
            "peg": {"displayName": "PEG", "category": "Valuation", "valueType": "ratio", "description": "P/E adjusted by growth.", "formula": "P/E / EPS growth"},
            "dividend_yield": {"displayName": "Dividend Yield", "category": "Valuation", "valueType": "percent", "description": "Dividend income yield.", "formula": "DPS / Price"},
            "earnings_yield": {"displayName": "Earnings Yield", "category": "Valuation", "valueType": "percent", "description": "Inverse of P/E.", "formula": "EPS / Price"},
            "fcf_yield": {"displayName": "Free Cash Flow Yield", "category": "Valuation", "valueType": "percent", "description": "Cash flow yield on market cap.", "formula": "FCF / Market Cap"},
            "buyback_yield": {"displayName": "Buyback Yield", "category": "Valuation", "valueType": "percent", "description": "Share count reduction yield.", "formula": "-ΔShares"},
            "shareholder_yield": {"displayName": "Shareholder Yield", "category": "Valuation", "valueType": "percent", "description": "Dividend + buyback yield.", "formula": "Dividend Yield + Buyback Yield"},

            # Efficiency
            "asset_turnover": {"displayName": "Asset Turnover", "category": "Efficiency", "valueType": "ratio", "description": "Revenue generated per asset.", "formula": "Revenue / Avg Assets"},
            "inventory_turnover": {"displayName": "Inventory Turnover", "category": "Efficiency", "valueType": "ratio", "description": "Inventory usage speed.", "formula": "Revenue / Inventory"},
            "receivables_turnover": {"displayName": "Receivables Turnover", "category": "Efficiency", "valueType": "ratio", "description": "Collection efficiency.", "formula": "Revenue / Receivables"},
            "payables_turnover": {"displayName": "Payables Turnover", "category": "Efficiency", "valueType": "ratio", "description": "Payables payment speed.", "formula": "Revenue / Payables"},
            "working_capital_turnover": {"displayName": "Working Capital Turnover", "category": "Efficiency", "valueType": "ratio", "description": "Revenue vs working capital.", "formula": "Revenue / Working Capital"},
            "cash_conversion_cycle": {"displayName": "Cash Conversion Cycle", "category": "Efficiency", "valueType": "ratio", "description": "Operating cash cycle length.", "formula": "DSO + DIO - DPO"},
            "dso": {"displayName": "Days Sales Outstanding", "category": "Efficiency", "valueType": "ratio", "description": "Average collection days.", "formula": "Receivables*365/Revenue"},
            "dio": {"displayName": "Days Inventory Outstanding", "category": "Efficiency", "valueType": "ratio", "description": "Average inventory days.", "formula": "Inventory*365/Revenue"},
            "dpo": {"displayName": "Days Payable Outstanding", "category": "Efficiency", "valueType": "ratio", "description": "Average payment days.", "formula": "Payables*365/Revenue"},

            # Risk
            "altman_z": {"displayName": "Altman Z-Score", "category": "Financial Health / Risk", "valueType": "ratio", "description": "Distress risk proxy.", "formula": "Classic Altman model"},
            "piotroski_f": {"displayName": "Piotroski F-Score", "category": "Financial Health / Risk", "valueType": "ratio", "description": "Fundamental quality score.", "formula": "9-point accounting score"},
            "beneish_m": {"displayName": "Beneish M-Score", "category": "Financial Health / Risk", "valueType": "ratio", "description": "Earnings manipulation risk proxy.", "formula": "Beneish model (if fields exist)"},
            "interest_burden": {"displayName": "Interest Burden Ratio", "category": "Financial Health / Risk", "valueType": "ratio", "description": "Pretax earnings burden from interest.", "formula": "Pretax Income / EBIT"},
            "tax_burden": {"displayName": "Tax Burden Ratio", "category": "Financial Health / Risk", "valueType": "ratio", "description": "Net income burden from taxes.", "formula": "Net Income / Pretax Income"},
            "financial_leverage": {"displayName": "Financial Leverage Ratio", "category": "Financial Health / Risk", "valueType": "ratio", "description": "Assets financed by equity multiple.", "formula": "Assets / Equity"},

            # Per-share
            "eps": {"displayName": "EPS", "category": "Per-share Metrics", "valueType": "perShare", "description": "Earnings per share.", "formula": "Net Income / Shares"},
            "fcf_per_share": {"displayName": "FCF per Share", "category": "Per-share Metrics", "valueType": "perShare", "description": "Free cash flow per share.", "formula": "FCF / Shares"},
            "book_value_per_share": {"displayName": "Book Value per Share", "category": "Per-share Metrics", "valueType": "perShare", "description": "Equity per share.", "formula": "Equity / Shares"},
            "tangible_book_value_per_share": {"displayName": "Tangible Book Value per Share", "category": "Per-share Metrics", "valueType": "perShare", "description": "Tangible equity per share proxy.", "formula": "(Equity - Intangibles) / Shares"},
            "owner_earnings_per_share": {"displayName": "Owner Earnings per Share", "category": "Per-share Metrics", "valueType": "perShare", "description": "Owner earnings per share proxy.", "formula": "(NI + D&A - CapEx) / Shares"},

            # Optional sector
            "rule40_fcf": {"displayName": "Rule of 40 (Growth + FCF Margin)", "category": "Optional Sector Metrics", "valueType": "percent", "description": "SaaS rule-of-40 variant.", "formula": "Revenue Growth + FCF Margin"},
            "rule40_ebitda": {"displayName": "Rule of 40 (Growth + EBITDA Margin)", "category": "Optional Sector Metrics", "valueType": "percent", "description": "SaaS rule-of-40 variant.", "formula": "Revenue Growth + EBITDA Margin"},
        }

    def _meta(self, metric_id):
        reg = self.metric_registry()
        return reg.get(metric_id, {"displayName": metric_id, "category": "Growth", "valueType": "ratio", "description": "", "formula": ""})

    def _build_metric_entries(self, fin, bal, cf, info, freq):
        rev = self._to_series(fin, ["Total Revenue", "Revenue", "Operating Revenue"])
        gp = self._to_series(fin, ["Gross Profit"])
        op_inc = self._to_series(fin, ["Operating Income"])
        ebitda = self._to_series(fin, ["EBITDA"])
        ebit = self._to_series(fin, ["EBIT"])
        net_inc = self._to_series(fin, ["Net Income", "Net Income Common Stockholders", "Net Income Including Noncontrolling Interests"])
        pretax = self._to_series(fin, ["Pretax Income", "Income Before Tax"])
        tax_exp = self._to_series(fin, ["Tax Provision", "Tax Rate For Calcs"])

        ocf = self._to_series(cf, ["Operating Cash Flow", "Cash Flow From Continuing Operating Activities", "Total Cash From Operating Activities"])
        fcf = self._to_series(cf, ["Free Cash Flow"])
        capex = self._to_series(cf, ["Capital Expenditure", "Capital Expenditures", "Purchase Of Property Plant And Equipment"])
        dividends = self._to_series(cf, ["Cash Dividends Paid", "Common Stock Dividend Paid"])
        sbc = self._to_series(cf, ["Stock Based Compensation"])

        total_assets = self._to_series(bal, ["Total Assets"])
        equity = self._to_series(bal, ["Stockholders Equity", "Total Stockholder Equity", "Total Equity Gross Minority Interest"])
        curr_assets = self._to_series(bal, ["Current Assets", "Total Current Assets"])
        curr_liab = self._to_series(bal, ["Current Liabilities", "Total Current Liabilities"])
        cash_eq = self._to_series(bal, ["Cash And Cash Equivalents", "Cash Cash Equivalents And Short Term Investments"])
        inventory = self._to_series(bal, ["Inventory"])
        recv = self._to_series(bal, ["Accounts Receivable", "Net Receivables"])
        payables = self._to_series(bal, ["Accounts Payable"])
        total_debt = self._to_series(bal, ["Total Debt"])
        st_debt = self._to_series(bal, ["Current Debt", "Short Long Term Debt"])
        lt_debt = self._to_series(bal, ["Long Term Debt"])
        shares = self._to_series(bal, ["Ordinary Shares Number", "Share Issued", "Common Stock Shares Outstanding"])
        retained_earnings = self._to_series(bal, ["Retained Earnings"])
        total_liabilities = self._to_series(bal, ["Total Liabilities Net Minority Interest", "Total Liabilities"])
        intangibles = self._to_series(bal, ["Goodwill And Other Intangible Assets", "Goodwill"])

        if fcf.empty and not ocf.empty and not capex.empty:
            fcf = ocf + capex

        idx = rev.index if not rev.empty else (net_inc.index if not net_inc.empty else total_assets.index)
        if idx is None or len(idx) == 0:
            idx = pd.Index([])

        sh = shares.reindex(idx).ffill().bfill() if not shares.empty else self._const_series(info.get("sharesOutstanding"), idx)
        price = self._const_series(info.get("regularMarketPrice") or info.get("currentPrice"), idx)
        mcap = self._const_series(info.get("marketCap"), idx)
        ev = self._const_series(info.get("enterpriseValue"), idx)

        yoy = lambda ss: (ss.pct_change(1) * 100) if isinstance(ss, pd.Series) and len(ss) > 1 else pd.Series(dtype=float)
        cagr = lambda ss: pd.Series([((float(ss.iloc[-1]) / float(ss.iloc[0])) ** (1 / max(len(ss)-1,1)) - 1) * 100], index=[ss.index[-1]]) if isinstance(ss, pd.Series) and len(ss) > 1 and ss.iloc[0] not in [0, np.nan] else pd.Series(dtype=float)

        avg_assets = ((total_assets + total_assets.shift(1)) / 2)
        avg_equity = ((equity + equity.shift(1)) / 2)

        eps = self._safe_div(net_inc, sh)
        dps = self._safe_div(dividends.abs(), sh)
        bps = self._safe_div(equity, sh)
        tbvps = self._safe_div((equity - intangibles.fillna(0)), sh)
        fcf_ps = self._safe_div(fcf, sh)
        owner_eps = self._safe_div((net_inc + ebitda.fillna(0) - ebit.fillna(0) - capex.abs().fillna(0)), sh)

        gross_m = self._safe_div(gp, rev) * 100
        op_m = self._safe_div(op_inc, rev) * 100
        ebitda_m = self._safe_div(ebitda, rev) * 100
        ebit_m = self._safe_div(ebit, rev) * 100
        net_m = self._safe_div(net_inc, rev) * 100
        fcf_m = self._safe_div(fcf, rev) * 100
        ocf_m = self._safe_div(ocf, rev) * 100
        pretax_m = self._safe_div(pretax, rev) * 100

        roe = self._safe_div(net_inc, avg_equity) * 100
        roa = self._safe_div(net_inc, avg_assets) * 100
        roic = self._safe_div(op_inc, (total_debt + equity)) * 100
        roce = self._safe_div(ebit, (total_assets - curr_liab)) * 100
        tax_rate = self._safe_div(tax_exp, pretax).fillna(0)
        rotic = self._safe_div(op_inc * (1 - tax_rate), (total_debt + equity)) * 100

        asset_turn = self._safe_div(rev, avg_assets)
        inv_turn = self._safe_div(rev, inventory)
        rec_turn = self._safe_div(rev, recv)
        pay_turn = self._safe_div(rev, payables)
        wc = curr_assets - curr_liab
        wc_turn = self._safe_div(rev, wc)
        dso = self._safe_div(recv * 365, rev)
        dio = self._safe_div(inventory * 365, rev)
        dpo = self._safe_div(payables * 365, rev)
        ccc = dso + dio - dpo

        curr_ratio = self._safe_div(curr_assets, curr_liab)
        quick_ratio = self._safe_div(curr_assets - inventory, curr_liab)
        cash_ratio = self._safe_div(cash_eq, curr_liab)
        ocf_ratio = self._safe_div(ocf, curr_liab)

        net_debt = total_debt - cash_eq
        dte = self._safe_div(total_debt, equity)
        dta = self._safe_div(total_debt, total_assets)
        nde = self._safe_div(net_debt, ebitda)
        tde = self._safe_div(total_debt, ebitda)
        int_exp = self._to_series(fin, ["Interest Expense", "Net Interest Income"])
        int_cov = self._safe_div(ebit, int_exp.abs())
        eq_ratio = self._safe_div(equity, total_assets)
        fin_lev = self._safe_div(total_assets, equity)
        fixed_cov = self._safe_div((ebit + int_exp.abs()), int_exp.abs() + capex.abs())

        pe = self._safe_div(price, eps)
        ps = self._safe_div(mcap, rev)
        pb = self._safe_div(mcap, equity)
        pfcf = self._safe_div(mcap, fcf)
        ev_rev = self._safe_div(ev, rev)
        ev_ebitda = self._safe_div(ev, ebitda)
        ev_ebit = self._safe_div(ev, ebit)
        eps_g = yoy(eps)
        peg = self._safe_div(pe, eps_g.replace(0, np.nan))
        div_yield = self._safe_div(dps, price) * 100
        earn_yield = self._safe_div(eps, price) * 100
        fcf_yield = self._safe_div(fcf, mcap) * 100
        buyback_yield = -yoy(sh)
        shareholder_yield = div_yield.add(buyback_yield, fill_value=np.nan)

        cash_conversion = self._safe_div(fcf, net_inc)
        accrual_ratio = self._safe_div(net_inc - ocf, avg_assets)
        capex_rev = self._safe_div(capex.abs(), rev)
        capex_ocf = self._safe_div(capex.abs(), ocf)
        sbc_rev = self._safe_div(sbc, rev) * 100

        wc_assets = self._safe_div(wc, total_assets)
        re_assets = self._safe_div(retained_earnings, total_assets)
        ebit_assets = self._safe_div(ebit, total_assets)
        sales_assets = self._safe_div(rev, total_assets)
        mve_tl = self._safe_div(mcap, total_liabilities)
        altman = 1.2*wc_assets + 1.4*re_assets + 3.3*ebit_assets + 0.6*mve_tl + 1.0*sales_assets

        piotroski = pd.Series(dtype=float)
        if len(idx) >= 2:
            piotroski = (
                (net_inc > 0).astype(int)
                + (ocf > 0).astype(int)
                + (roa > roa.shift(1)).astype(int)
                + (ocf > net_inc).astype(int)
                + (total_debt < total_debt.shift(1)).astype(int)
                + (curr_ratio > curr_ratio.shift(1)).astype(int)
                + (sh <= sh.shift(1)).astype(int)
                + (gross_m > gross_m.shift(1)).astype(int)
                + (asset_turn > asset_turn.shift(1)).astype(int)
            )

        beneish = pd.Series(dtype=float)
        if len(idx) >= 2 and not recv.empty and not rev.empty and not gp.empty and not total_assets.empty:
            dsri = self._safe_div(self._safe_div(recv, rev), self._safe_div(recv.shift(1), rev.shift(1)))
            gmi = self._safe_div((1 - self._safe_div(gp, rev).shift(1)), (1 - self._safe_div(gp, rev)))
            aqi = self._safe_div((1 - self._safe_div(curr_assets + self._to_series(bal, ["Property Plant Equipment", "Net PPE"]), total_assets)),
                                 (1 - self._safe_div((curr_assets + self._to_series(bal, ["Property Plant Equipment", "Net PPE"]).shift(1)), total_assets.shift(1))))
            sgi = self._safe_div(rev, rev.shift(1))
            depi = pd.Series(dtype=float)
            sga = self._to_series(fin, ["Selling General And Administration", "Selling And Marketing Expense"]) 
            sgai = self._safe_div(self._safe_div(sga, rev), self._safe_div(sga.shift(1), rev.shift(1))) if not sga.empty else pd.Series(dtype=float)
            lvgi = self._safe_div(self._safe_div(total_debt + total_liabilities, total_assets), self._safe_div((total_debt + total_liabilities).shift(1), total_assets.shift(1)))
            tata = self._safe_div((net_inc - ocf), total_assets)
            beneish = -4.84 + 0.92*dsri + 0.528*gmi + 0.404*aqi + 0.892*sgi + 0.115*depi.fillna(1) - 0.172*sgai.fillna(1) + 4.679*tata - 0.327*lvgi

        tax_burden = self._safe_div(net_inc, pretax)
        interest_burden = self._safe_div(pretax, ebit)

        rule40_fcf = yoy(rev) + fcf_m
        rule40_ebitda = yoy(rev) + ebitda_m

        metrics = []
        def add(mid, series):
            m = self._meta(mid)
            metrics.append({
                "id": mid,
                "title": m["displayName"],
                "category": m["category"],
                "series": self._limit_points(series, freq),
                "value_type": m["valueType"],
                "description": m["description"],
                "formula": m.get("formula", ""),
                "chart_type": m.get("chartType", "line"),
            })

        # Add all metrics
        add("revenue", rev); add("revenue_yoy", yoy(rev)); add("revenue_qoq", yoy(rev)); add("revenue_cagr", cagr(rev))
        add("gross_profit", gp); add("gross_profit_growth", yoy(gp)); add("operating_income", op_inc); add("operating_income_growth", yoy(op_inc))
        add("ebitda", ebitda); add("ebitda_growth", yoy(ebitda)); add("ebit", ebit); add("net_income", net_inc); add("net_income_growth", yoy(net_inc))
        add("eps_basic", eps); add("eps_diluted", eps); add("eps_growth", eps_g)
        add("operating_cash_flow", ocf); add("operating_cash_flow_growth", yoy(ocf)); add("free_cash_flow", fcf); add("free_cash_flow_growth", yoy(fcf))
        add("dividend_per_share", dps); add("dividend_growth", yoy(dps)); add("share_count", sh); add("share_count_dilution", yoy(sh))

        add("gross_margin", gross_m); add("operating_margin", op_m); add("ebitda_margin", ebitda_m); add("ebit_margin", ebit_m)
        add("net_profit_margin", net_m); add("free_cash_flow_margin", fcf_m); add("operating_cash_flow_margin", ocf_m); add("pretax_margin", pretax_m)

        add("roe", roe); add("roa", roa); add("roic", roic); add("roce", roce); add("rotic", rotic)

        add("asset_turnover", asset_turn); add("inventory_turnover", inv_turn); add("receivables_turnover", rec_turn); add("payables_turnover", pay_turn)
        add("working_capital_turnover", wc_turn); add("cash_conversion_cycle", ccc); add("dso", dso); add("dio", dio); add("dpo", dpo)

        add("current_ratio", curr_ratio); add("quick_ratio", quick_ratio); add("cash_ratio", cash_ratio); add("working_capital", wc); add("operating_cash_flow_ratio", ocf_ratio)

        add("total_debt", total_debt); add("short_term_debt", st_debt); add("long_term_debt", lt_debt); add("net_debt", net_debt)
        add("debt_to_equity", dte); add("debt_to_assets", dta); add("net_debt_to_ebitda", nde); add("total_debt_to_ebitda", tde)
        add("interest_coverage", int_cov); add("fixed_charge_coverage", fixed_cov); add("equity_ratio", eq_ratio)

        add("market_cap", mcap); add("enterprise_value", ev); add("pe", pe); add("forward_pe", self._const_series(info.get("forwardPE"), idx))
        add("ps", ps); add("pb", pb); add("pfcf", pfcf); add("ev_revenue", ev_rev); add("ev_sales", ev_rev); add("ev_ebitda", ev_ebitda); add("ev_ebit", ev_ebit)
        add("peg", peg); add("dividend_yield", div_yield); add("earnings_yield", earn_yield); add("fcf_yield", fcf_yield); add("buyback_yield", buyback_yield); add("shareholder_yield", shareholder_yield)

        add("cash_conversion", cash_conversion); add("accrual_ratio", accrual_ratio); add("capex", capex); add("capex_revenue", capex_rev); add("capex_ocf", capex_ocf)
        add("sbc", sbc); add("sbc_revenue", sbc_rev)

        add("altman_z", altman); add("piotroski_f", piotroski); add("beneish_m", beneish); add("interest_burden", interest_burden); add("tax_burden", tax_burden); add("financial_leverage", fin_lev)

        add("eps", eps); add("fcf_per_share", fcf_ps); add("book_value_per_share", bps); add("tangible_book_value_per_share", tbvps); add("owner_earnings_per_share", owner_eps)

        add("rule40_fcf", rule40_fcf); add("rule40_ebitda", rule40_ebitda)
        return metrics

    def _build_ui(self):
        layout = QVBoxLayout(self)
        top = QHBoxLayout()
        self.ticker_edit = QLineEdit(self.parent_window.current_ticker)
        self.freq_combo = QComboBox(); self.freq_combo.addItems(["Annual", "Quarterly"])
        self.theme_combo = QComboBox(); self.theme_combo.addItems(["Dark", "Light"])
        self.theme_combo.currentTextChanged.connect(self._apply_theme_choice)
        self.overlay_checkbox = QCheckBox("Overlay stock price")
        self.peer_input = QLineEdit(); self.peer_input.setPlaceholderText("Peer tickers comma-separated, e.g. MSFT,GOOGL,NVDA")
        self.peer_metric_combo = QComboBox(); self.peer_metric_combo.addItems([m for m in self.metric_registry().keys()])
        self.load_btn = QPushButton("Load Financial Dashboard")
        self.load_btn.clicked.connect(self.load_dashboard)
        self.open_statements_btn = QPushButton("Open statements")
        self.open_statements_btn.clicked.connect(lambda: FinancialStatementsWindow(self, self.ticker_edit.text().strip().upper() or self.parent_window.current_ticker).exec_())
        for w in [QLabel("Ticker"), self.ticker_edit, QLabel("Frequency"), self.freq_combo, QLabel("Theme"), self.theme_combo,
                  self.overlay_checkbox, QLabel("Peer metric"), self.peer_metric_combo, QLabel("Peers"), self.peer_input, self.load_btn, self.open_statements_btn]:
            top.addWidget(w)
        top.addStretch(1)
        layout.addLayout(top)

        self.summary = QLabel("Select ticker and load dashboard")
        self.status = QLabel("")
        layout.addWidget(self.summary)
        layout.addWidget(self.status)

        self.tabs = QTabWidget()

        metrics_tab = QWidget()
        metrics_layout = QVBoxLayout(metrics_tab)
        self.health_panel = QTextBrowser(); self.health_panel.setMaximumHeight(180)
        self.health_panel.setText("Company health snapshot will appear here")
        self.peer_plot = pg.PlotWidget(); self.peer_plot.setBackground("#0b111c"); self.peer_plot.showGrid(x=True, y=True, alpha=0.15)
        self.peer_plot.setMaximumHeight(320)
        summary_top = QWidget(); summary_layout = QVBoxLayout(summary_top)
        summary_layout.addWidget(QLabel("Quick health snapshot"))
        summary_layout.addWidget(self.health_panel)
        summary_layout.addWidget(QLabel("Peer comparison"))
        summary_layout.addWidget(self.peer_plot)

        self.group_combo = QComboBox()
        self.group_combo.currentIndexChanged.connect(self._render_selected_group)
        self.scroll = QScrollArea(); self.scroll.setWidgetResizable(True)
        self.container = QWidget(); self.container_layout = QVBoxLayout(self.container)
        self.container_layout.setContentsMargins(8, 8, 8, 8)
        self.scroll.setWidget(self.container)
        self.metrics_splitter = QSplitter(Qt.Vertical)
        self.metrics_splitter.addWidget(summary_top)
        group_block = QWidget(); group_block_layout = QVBoxLayout(group_block)
        group_row = QHBoxLayout()
        group_row.addWidget(QLabel("Metric group"))
        group_row.addWidget(self.group_combo, 1)
        group_block_layout.addLayout(group_row)
        group_block_layout.addWidget(self.scroll, 1)
        self.metrics_splitter.addWidget(group_block)
        self.metrics_splitter.setChildrenCollapsible(False)
        self.metrics_splitter.setSizes([300, 780])
        metrics_layout.addWidget(self.metrics_splitter, 1)

        valuation_tab = QWidget(); valuation_layout = QVBoxLayout(valuation_tab)
        self.valuation_summary = QTextBrowser(); self.valuation_summary.setMaximumHeight(200)
        assumptions = QHBoxLayout()
        self.rev_growth_spin = QDoubleSpinBox(); self.rev_growth_spin.setRange(-0.5, 1.0); self.rev_growth_spin.setValue(0.08); self.rev_growth_spin.setSingleStep(0.01)
        self.op_margin_spin = QDoubleSpinBox(); self.op_margin_spin.setRange(-0.2, 0.8); self.op_margin_spin.setValue(0.2); self.op_margin_spin.setSingleStep(0.01)
        self.wacc_spin = QDoubleSpinBox(); self.wacc_spin.setRange(0.02, 0.25); self.wacc_spin.setValue(0.1); self.wacc_spin.setSingleStep(0.005)
        self.term_growth_spin = QDoubleSpinBox(); self.term_growth_spin.setRange(0.0, 0.08); self.term_growth_spin.setValue(0.025); self.term_growth_spin.setSingleStep(0.0025)
        self.forecast_years_spin = QSpinBox(); self.forecast_years_spin.setRange(3, 15); self.forecast_years_spin.setValue(5)
        for label, widget in [("Rev growth", self.rev_growth_spin), ("Op margin", self.op_margin_spin), ("Discount", self.wacc_spin), ("Terminal g", self.term_growth_spin), ("Years", self.forecast_years_spin)]:
            assumptions.addWidget(QLabel(label)); assumptions.addWidget(widget)
        self.recalc_btn = QPushButton("Recalculate valuation")
        self.recalc_btn.clicked.connect(self._refresh_valuation_views)
        assumptions.addWidget(self.recalc_btn)
        assumptions.addStretch(1)
        self.scenario_table = QTableWidget(0, 5)
        self.scenario_table.setHorizontalHeaderLabels(["Scenario", "Fair Value", "Upside", "Rev Growth", "Discount"])
        self.scenario_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.sensitivity_table = QTableWidget(0, 0)
        self.sensitivity_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.sensitivity_table.verticalHeader().setSectionResizeMode(QHeaderView.Stretch)
        valuation_layout.addLayout(assumptions)
        valuation_layout.addWidget(QLabel("Fair Value Summary"))
        valuation_layout.addWidget(self.valuation_summary)
        valuation_layout.addWidget(QLabel("Scenario Analysis"))
        valuation_layout.addWidget(self.scenario_table)
        valuation_layout.addWidget(QLabel("DCF Sensitivity (terminal growth x discount rate)"))
        valuation_layout.addWidget(self.sensitivity_table)

        report_tab = QWidget(); report_layout = QVBoxLayout(report_tab)
        self.report_browser = QTextBrowser(); self.report_browser.setText("Load dashboard to generate investment report")
        report_layout.addWidget(self.report_browser)

        self.tabs.addTab(metrics_tab, "Financial Metrics")
        self.tabs.addTab(valuation_tab, "Valuation")
        self.tabs.addTab(report_tab, "Investment Report")
        layout.addWidget(self.tabs, 1)

        for ctrl in [self.ticker_edit, self.freq_combo, self.theme_combo, self.peer_metric_combo, self.peer_input]:
            ctrl.setMinimumWidth(170)
            ctrl.setMinimumHeight(34)

    def _theme(self):
        self.setStyleSheet(
            """
            QDialog, QWidget { background: #0b0f14; color: #d7deea; font-size: 10.5pt; }
            QLabel { color: #f6a500; font-weight: 600; }
            QPushButton { background: #1b2635; border: 1px solid #2f4057; border-radius: 4px; padding: 6px; color: #f0f4fb; }
            QPushButton:hover { background: #233247; }
            QComboBox, QLineEdit, QScrollArea, QTextBrowser, QCheckBox { background: #111823; border: 1px solid #263445; border-radius: 4px; color: #d7deea; }
            QTabWidget::pane { border: 1px solid #2f4057; top: -1px; }
            QTabBar::tab { background: #152233; color: #cdd8e8; padding: 8px 14px; border: 1px solid #2f4057; }
            QTabBar::tab:selected { background: #243851; color: #ffffff; }
            """
        )

    def _apply_theme_choice(self, choice):
        if choice == "Light":
            self.setStyleSheet(
                """
                QDialog, QWidget { background: #f4f6fb; color: #111827; font-size: 10.5pt; }
                QLabel { color: #1f3a8a; font-weight: 600; }
                QPushButton { background: #ffffff; border: 1px solid #94a3b8; border-radius: 4px; padding: 6px; color: #111827; }
                QComboBox, QLineEdit, QScrollArea, QTextBrowser, QCheckBox { background: #ffffff; border: 1px solid #cbd5e1; color: #111827; }
                """
            )
        else:
            self._theme()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "metrics_splitter"):
            total = max(self.metrics_splitter.height(), 1)
            top = int(total * 0.30)
            self.metrics_splitter.setSizes([top, total - top])

    def _clear_group_view(self):
        while self.container_layout.count():
            item = self.container_layout.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()

    def _render_selected_group(self):
        self._clear_group_view()
        cat = self.group_combo.currentData()
        items = self._grouped_metrics.get(cat, []) if cat else []
        if not items:
            msg = QLabel("No metrics available for this group")
            msg.setStyleSheet("color:#9ea9b7;")
            self.container_layout.addWidget(msg)
            self.container_layout.addStretch(1)
            return

        for card in items:
            self.container_layout.addWidget(card)
        self.container_layout.addStretch(1)

    @staticmethod
    def _last_value(series):
        if isinstance(series, pd.Series):
            s = series.dropna()
            if not s.empty:
                return float(s.iloc[-1])
        return None

    def _compute_dcf_fair(self, latest_revenue, shares, net_debt, growth, op_margin, discount, term_growth, years):
        if latest_revenue is None or shares is None or shares <= 0 or discount <= term_growth:
            return None
        rev = latest_revenue
        pv = 0.0
        tax = 0.21
        for year in range(1, years + 1):
            rev *= (1 + growth)
            fcf = rev * op_margin * (1 - tax) - rev * 0.05 - rev * 0.01
            pv += fcf / ((1 + discount) ** year)
        terminal_fcf = rev * op_margin * (1 - tax) - rev * 0.05 - rev * 0.01
        terminal_value = terminal_fcf * (1 + term_growth) / max(discount - term_growth, 1e-6)
        ev = pv + terminal_value / ((1 + discount) ** years)
        equity_value = ev - (net_debt or 0)
        return equity_value / shares

    def _compute_valuation(self, metrics_map, info):
        price = info.get('currentPrice') or info.get('regularMarketPrice')
        shares = self._last_value(metrics_map.get('share_count', pd.Series(dtype=float))) or info.get('sharesOutstanding')
        net_debt = self._last_value(metrics_map.get('net_debt', pd.Series(dtype=float)))
        revenue = self._last_value(metrics_map.get('revenue', pd.Series(dtype=float)))

        dcf = self._compute_dcf_fair(
            revenue, shares, net_debt,
            self.rev_growth_spin.value(), self.op_margin_spin.value(),
            self.wacc_spin.value(), self.term_growth_spin.value(), self.forecast_years_spin.value()
        )

        pe = self._last_value(metrics_map.get('pe', pd.Series(dtype=float)))
        eps = self._last_value(metrics_map.get('eps', pd.Series(dtype=float)))
        pfcf = self._last_value(metrics_map.get('pfcf', pd.Series(dtype=float)))
        fcf_ps = self._last_value(metrics_map.get('fcf_per_share', pd.Series(dtype=float)))
        mult_vals = []
        if pe and eps: mult_vals.append(pe * eps)
        if pfcf and fcf_ps: mult_vals.append(pfcf * fcf_ps)
        multiples_fair = float(np.nanmean(mult_vals)) if mult_vals else None
        blended = None
        if dcf is not None and multiples_fair is not None:
            blended = 0.6 * dcf + 0.4 * multiples_fair
        else:
            blended = dcf if dcf is not None else multiples_fair
        upside = ((blended - price) / price) if blended and price else None
        status = 'Insufficient data'
        if upside is not None:
            status = 'Undervalued' if upside > 0.15 else ('Overvalued' if upside < -0.15 else 'Fairly valued')
        return {
            'price': price, 'shares': shares, 'net_debt': net_debt,
            'dcf': dcf, 'multiples': multiples_fair, 'blended': blended,
            'upside': upside, 'status': status,
        }

    def _refresh_valuation_views(self):
        if not hasattr(self, '_last_metrics_map'):
            return
        metrics_map = self._last_metrics_map
        info = self._last_info
        val = self._compute_valuation(metrics_map, info)

        def fmt(v, typ='currency'):
            if v is None or not np.isfinite(v):
                return 'Insufficient data'
            if typ == 'currency': return f"${v:,.2f}"
            if typ == 'percent': return f"{v*100:.2f}%"
            return f"{v:,.3f}"

        self.valuation_summary.setText("\n".join([
                f"Current price: {fmt(val.get('price'))}",
                f"DCF fair value/share: {fmt(val.get('dcf'))}",
                f"Multiples fair value/share: {fmt(val.get('multiples'))}",
                f"Blended fair value/share: {fmt(val.get('blended'))}",
                f"Upside/Downside: {fmt(val.get('upside'), 'percent')}",
                f"Valuation status: {val.get('status')}",
            ])
        )

        scenarios = {
            'Bull': (0.03, 0.03, -0.01, 0.005),
            'Base': (0.0, 0.0, 0.0, 0.0),
            'Bear': (-0.03, -0.03, 0.01, -0.005),
        }
        self.scenario_table.setRowCount(0)
        base_rev = self._last_value(metrics_map.get('revenue', pd.Series(dtype=float)))
        for name, (dg, dm, dd, dt) in scenarios.items():
            fair = self._compute_dcf_fair(base_rev, val.get('shares'), val.get('net_debt'), self.rev_growth_spin.value() + dg,
                                          self.op_margin_spin.value() + dm, self.wacc_spin.value() + dd,
                                          self.term_growth_spin.value() + dt, self.forecast_years_spin.value())
            row = self.scenario_table.rowCount(); self.scenario_table.insertRow(row)
            upside = ((fair - val.get('price')) / val.get('price')) if fair and val.get('price') else None
            self.scenario_table.setItem(row, 0, QTableWidgetItem(name))
            self.scenario_table.setItem(row, 1, QTableWidgetItem(fmt(fair)))
            self.scenario_table.setItem(row, 2, QTableWidgetItem(fmt(upside, 'percent')))
            self.scenario_table.setItem(row, 3, QTableWidgetItem(f"{self.rev_growth_spin.value()+dg:.2%}"))
            self.scenario_table.setItem(row, 4, QTableWidgetItem(f"{self.wacc_spin.value()+dd:.2%}"))

        rows = [self.term_growth_spin.value() + x for x in (-0.01, -0.005, 0, 0.005, 0.01)]
        cols = [self.wacc_spin.value() + x for x in (-0.02, -0.01, 0, 0.01, 0.02)]
        self.sensitivity_table.setRowCount(len(rows)); self.sensitivity_table.setColumnCount(len(cols))
        self.sensitivity_table.setVerticalHeaderLabels([f"g {r:.1%}" for r in rows])
        self.sensitivity_table.setHorizontalHeaderLabels([f"WACC {c:.1%}" for c in cols])
        for i, g in enumerate(rows):
            for j, w in enumerate(cols):
                fair = self._compute_dcf_fair(base_rev, val.get('shares'), val.get('net_debt'), self.rev_growth_spin.value(),
                                              self.op_margin_spin.value(), w, g, self.forecast_years_spin.value())
                self.sensitivity_table.setItem(i, j, QTableWidgetItem(fmt(fair)))

        roic = self._last_value(metrics_map.get('roic', pd.Series(dtype=float)))
        net_margin = self._last_value(metrics_map.get('net_profit_margin', pd.Series(dtype=float)))
        debt_ebitda = self._last_value(metrics_map.get('net_debt_to_ebitda', pd.Series(dtype=float)))
        quality = min(max(((roic or 0) * 350 + (net_margin or 0) * 250 + (100 if (debt_ebitda or 9) < 3 else 50)), 0), 100)
        growth = min(max(((self._last_value(metrics_map.get('revenue_yoy', pd.Series(dtype=float))) or 0) * 400 + (self._last_value(metrics_map.get('eps_growth', pd.Series(dtype=float))) or 0) * 300), 0), 100)
        valuation_score = min(max(50 + (val.get('upside') or 0) * 220, 0), 100)
        risk = min(max(100 - ((debt_ebitda or 0) * 18), 0), 100)
        overall = np.nanmean([quality, growth, valuation_score, risk])

        verdict = 'Hold'
        if val.get('upside') is not None:
            if val['upside'] > 0.35 and overall > 70: verdict = 'Strong Buy'
            elif val['upside'] > 0.15: verdict = 'Buy'
            elif val['upside'] < -0.25: verdict = 'Sell'
            elif val['upside'] < -0.15: verdict = 'Reduce'

        strengths = []
        risks = []
        if (roic or 0) > 0.15: strengths.append('High ROIC')
        if (self._last_value(metrics_map.get('free_cash_flow_margin', pd.Series(dtype=float))) or 0) > 0.1: strengths.append('Strong free cash flow generation')
        if (debt_ebitda or 0) > 4: risks.append('High leverage risk')
        if (self._last_value(metrics_map.get('share_count_dilution', pd.Series(dtype=float))) or 0) > 0.03: risks.append('Share dilution risk')

        self.report_browser.setHtml("\n".join([
            f"<h2>Investment Report: {info.get('longName', self.ticker_edit.text().strip().upper())}</h2>",
            f"<b>Sector:</b> {info.get('sector', 'n/a')} | <b>Industry:</b> {info.get('industry', 'n/a')}",
            "<h3>Valuation Summary</h3>",
            f"Current price: {fmt(val.get('price'))} | Blended fair value: {fmt(val.get('blended'))} | Upside: {fmt(val.get('upside'), 'percent')} | Status: {val.get('status')}",
            "<h3>Scores (0-100)</h3>",
            f"Quality: {quality:.1f} | Growth: {growth:.1f} | Valuation: {valuation_score:.1f} | Risk: {risk:.1f} | Overall: {overall:.1f}",
            "<h3>Key Strengths</h3>",
            "<br>".join(strengths) if strengths else "No clear strengths from available data",
            "<h3>Key Risks</h3>",
            "<br>".join(risks) if risks else "No major risk flags from available data",
            f"<h3>Verdict: {verdict}</h3>",
        ]))

    def _build_health_snapshot(self, metrics_map):
        def latest(metric_id):
            s = metrics_map.get(metric_id, pd.Series(dtype=float))
            if isinstance(s, pd.Series) and len(s.dropna()) > 0:
                return float(s.dropna().iloc[-1])
            return None
        lines = [
            f"Revenue CAGR (5y): {latest('revenue_cagr') if latest('revenue_cagr') is not None else 'Insufficient data'}",
            f"EPS CAGR (5y): {latest('eps_growth') if latest('eps_growth') is not None else 'Insufficient data'}",
            f"FCF CAGR (5y): {latest('free_cash_flow_growth') if latest('free_cash_flow_growth') is not None else 'Insufficient data'}",
            f"ROIC: {latest('roic') if latest('roic') is not None else 'Insufficient data'}",
            f"Net Margin: {latest('net_profit_margin') if latest('net_profit_margin') is not None else 'Insufficient data'}",
            f"Debt / EBITDA: {latest('total_debt_to_ebitda') if latest('total_debt_to_ebitda') is not None else 'Insufficient data'}",
            f"Altman Z: {latest('altman_z') if latest('altman_z') is not None else 'Insufficient data'}",
            f"Piotroski F: {latest('piotroski_f') if latest('piotroski_f') is not None else 'Insufficient data'}",
        ]
        self.health_panel.setText("\n".join(map(str, lines)))

    def _plot_peer_comparison(self, ticker, freq):
        self.peer_plot.clear()
        metric_id = self.peer_metric_combo.currentText().strip()
        peer_text = self.peer_input.text().strip().upper()
        peers = [p.strip() for p in peer_text.split(',') if p.strip()]
        symbols = [ticker] + peers
        colors = ["#4ac6ff", "#f6a500", "#00d1b2", "#ff4d5a", "#c48bff", "#9f7fff", "#38bdf8"]
        plotted = 0
        for i, sym in enumerate(symbols):
            try:
                fin, bal, cf, info = self._get_frames(sym, freq)
                entries = self._build_metric_entries(fin, bal, cf, info, freq)
                row = next((e for e in entries if e["id"] == metric_id), None)
                if row is None or row["series"].dropna().empty:
                    continue
                s = row["series"].dropna()
                x = np.arange(len(s))
                self.peer_plot.plot(x, s.values.astype(float), pen=pg.mkPen(colors[i % len(colors)], width=1.8), symbol='o', symbolSize=4)
                plotted += 1
            except Exception:
                continue
        if plotted == 0:
            self.peer_plot.setTitle("Peer comparison: Insufficient data")
        else:
            self.peer_plot.setTitle(f"Peer comparison | {metric_id}")

    def load_dashboard(self):
        ticker = self.ticker_edit.text().strip().upper()
        freq = self.freq_combo.currentText()
        if not ticker:
            self.status.setText("Error: ticker is required")
            return

        self.status.setText("Loading financial metrics...")
        self.load_btn.setEnabled(False)
        QApplication.processEvents()
        try:
            fin, bal, cf, info = self._get_frames(ticker, freq)
            metrics = self._build_metric_entries(fin, bal, cf, info, freq)
            if not metrics:
                self.status.setText("Empty state: no financial metrics available")
                self._grouped_metrics = {}
                self.group_combo.clear()
                self._clear_group_view()
                self.load_btn.setEnabled(True)
                return

            grouped = {}
            metrics_map = {}
            for m in metrics:
                grouped.setdefault(m["category"], []).append(m)
                metrics_map[m["id"]] = m["series"]

            self._grouped_metrics = {}
            self.group_combo.blockSignals(True)
            self.group_combo.clear()
            price_series = self.fetch_market_data(ticker, "10y" if freq == "Annual" else "2y", "1mo" if freq == "Annual" else "1d", force_refresh=False)
            overlay = price_series["Close"] if isinstance(price_series, pd.DataFrame) and "Close" in price_series.columns else pd.Series(dtype=float)
            for cat in self.CATEGORY_ORDER:
                items = grouped.get(cat, [])
                cards = []
                for m in items:
                    overlay_series = overlay if self.overlay_checkbox.isChecked() and m["id"] in {"revenue", "eps", "free_cash_flow", "net_income", "operating_income"} else None
                    card = MetricChartCard(
                        m["title"], m["value_type"], m["series"],
                        description=m.get("description", ""),
                        formula=m.get("formula", ""),
                        chart_type=m.get("chart_type", "line"),
                        overlay_series=overlay_series,
                    )
                    cards.append(card)
                self._grouped_metrics[cat] = cards
                self.group_combo.addItem(f"{cat} ({len(cards)})", cat)

            self.group_combo.blockSignals(False)
            if self.group_combo.count() > 0:
                self.group_combo.setCurrentIndex(0)
                self._render_selected_group()
            else:
                self._clear_group_view()

            self._build_health_snapshot(metrics_map)
            self._plot_peer_comparison(ticker, freq)
            self._last_metrics_map = metrics_map
            self._last_info = info
            self._refresh_valuation_views()

            self.summary.setText(
                f"{ticker} | {info.get('longName', ticker)} | Sector: {info.get('sector', 'n/a')} | Industry: {info.get('industry', 'n/a')} | Last updated: {datetime.utcnow().strftime('%Y-%m-%d')} | Freq: {freq}"
            )
            self.status.setText("Loaded")
        except Exception as exc:
            self.status.setText(f"Error: {exc}")
        finally:
            self.load_btn.setEnabled(True)



class StartupHubWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Bloomberg-style Launchpad")
        self.resize(1100, 700)
        self.child_windows = []
        self.cache = {}
        root = QWidget(); self.setCentralWidget(root)
        layout = QVBoxLayout(root)
        self.title = QLabel("MARKET TERMINAL LAUNCHPAD")
        self.tape = QLabel("Loading prices...")
        self.title.setAlignment(Qt.AlignCenter)
        self.tape.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.title)
        layout.addWidget(self.tape)

        btn_row = QHBoxLayout()
        self.open_terminal_btn = QPushButton("Open Main Terminal")
        self.open_terminal_btn.clicked.connect(self.open_terminal)
        self.open_screener_btn = QPushButton("Open Dynamic Screener")
        self.open_screener_btn.clicked.connect(lambda: self.open_from_terminal("screener"))
        self.open_backtest_btn = QPushButton("Open Backtest Lab")
        self.open_backtest_btn.clicked.connect(lambda: self.open_from_terminal("backtest"))
        self.open_dashboard_btn = QPushButton("Open Financial Dashboard")
        self.open_dashboard_btn.clicked.connect(lambda: self.open_from_terminal("dashboard"))
        self.open_mix_btn = QPushButton("Open Mix Scanner")
        self.open_mix_btn.clicked.connect(lambda: self.open_from_terminal("mix_scanner"))
        for b in [self.open_terminal_btn, self.open_screener_btn, self.open_backtest_btn,
                  self.open_dashboard_btn, self.open_mix_btn]:
            btn_row.addWidget(b)
        layout.addLayout(btn_row)

        self.hint = QTextBrowser()
        self.hint.setText("Bloomberg-style terminal стартує звідси. Відкрий потрібний модуль кнопками вище.")
        layout.addWidget(self.hint, 1)

        self.setStyleSheet(
            """
            QMainWindow, QWidget { background: #050a12; color: #d7deea; font-family: 'Consolas'; font-size: 11pt; }
            QLabel { color: #f6a500; font-weight: 700; }
            QPushButton { background: #13263b; color: #f0f4fb; border: 1px solid #2f4057; border-radius: 4px; padding: 10px; }
            QPushButton:hover { background: #1f3854; }
            QTextBrowser { background: #0b111c; border: 1px solid #263445; }
            """
        )
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.update_tape)
        self.timer.start(45000)
        self.update_tape()

    def _fetch_info(self, ticker):
        try:
            return yfinance.Ticker(ticker).info
        except Exception:
            return {}

    def update_tape(self):
        syms = DEFAULT_UNIVERSE[:14]
        parts = []
        for sym in syms:
            info = self._fetch_info(sym)
            p = info.get("regularMarketPrice", "n/a")
            prev = info.get("regularMarketPreviousClose")
            if isinstance(p, (int, float)) and isinstance(prev, (int, float)) and prev:
                c = (p - prev) / prev * 100
                parts.append(f"{sym} {p:.2f} {c:+.2f}%")
            else:
                parts.append(f"{sym} {p}")
        self.tape.setText("  ||  ".join(parts))

    def open_terminal(self):
        wnd = BloombergTerminalWindow()
        wnd.show()
        self.child_windows.append(wnd)

    def open_from_terminal(self, what):
        wnd = BloombergTerminalWindow()
        wnd.show()
        self.child_windows.append(wnd)
        if what == "screener":
            wnd.open_screener()
        elif what == "backtest":
            wnd.open_backtest()
        elif what == "dashboard":
            wnd.open_financial_dashboard()
        elif what == "mix_scanner":
            wnd.open_mix_scanner()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    pg.setConfigOptions(antialias=True, foreground="#d7deea", background="#0b111c")
    window = StartupHubWindow()
    window.show()
    sys.exit(app.exec_())
