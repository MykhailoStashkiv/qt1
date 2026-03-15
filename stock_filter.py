import os
import sys
import time
import json
from datetime import datetime
from urllib import request, error

import numpy as np
import pandas as pd

os.environ.setdefault("PYQTGRAPH_QT_LIB", "PyQt5")
import pyqtgraph as pg
import yfinance
from PyQt5.QtCore import Qt, QTimer, QObject, QThread, pyqtSignal, pyqtSlot
from PyQt5.QtGui import QColor, QPainter, QPicture
from PyQt5.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QSpinBox,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QTextBrowser,
    QScrollArea,
    QToolBox,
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
        layout.addWidget(self.table)
        self.current_df = pd.DataFrame()

        self.load_statement()

    def get_statement_df(self):
        tk = yfinance.Ticker(self.ticker)
        freq = self.freq_combo.currentText()
        st = self.statement_combo.currentText()
        if st == "Income Statement":
            return tk.financials if freq == "Annual" else tk.quarterly_financials
        if st == "Balance Sheet":
            return tk.balance_sheet if freq == "Annual" else tk.quarterly_balance_sheet
        return tk.cashflow if freq == "Annual" else tk.quarterly_cashflow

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
                self.table.setItem(r, c, QTableWidgetItem(str(frame.iat[r, c])))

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

        # compact statements context
        try:
            tk = yfinance.Ticker(self.ticker)
            fin_raw = tk.financials.head(8).to_dict() if tk.financials is not None and not tk.financials.empty else {}
            bal_raw = tk.balance_sheet.head(8).to_dict() if tk.balance_sheet is not None and not tk.balance_sheet.empty else {}
            cf_raw = tk.cashflow.head(8).to_dict() if tk.cashflow is not None and not tk.cashflow.empty else {}
            fin = self._json_safe(fin_raw)
            bal = self._json_safe(bal_raw)
            cf = self._json_safe(cf_raw)
        except Exception:
            fin, bal, cf = {}, {}, {}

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
                {"role": "system", "content": "You are a trading assistant. Use ONLY app-provided data. Focus on dry numeric values: line coordinates, active indicator values, trend slope and signal behavior. Do not use external market data."},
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
            df = self.fetch_market_data(self.ticker, self.period, self.interval, force_refresh=False)
            if df.empty:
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
            macd, macd_sig, _ = self.compute_macd(df, merged_params["macd_fast"], merged_params["macd_slow"], merged_params["macd_signal"])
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
            self.failed.emit(f"{self.ticker}: worker error: {exc}")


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

        for w in [QLabel("Universe"), self.db_combo, QLabel("Period"), self.period_combo, QLabel("Interval"), self.interval_combo,
                  QLabel("Params"), self.param_mode_combo, self.start_btn, self.pause_btn, self.stop_btn, self.download_btn]:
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
            self.log.append(f"Scan started for {len(self.universe)} symbols")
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
        self.scan_busy = False
        self.scan_index = 0
        if self.worker_thread is not None:
            self.worker_thread.quit()
            self.worker_thread.wait(100)
            self.worker_thread = None
            self.worker = None
        self.log.append("Scan stopped")

    def scan_next(self):
        if not self.scan_active or self.scan_paused or self.scan_busy:
            return
        if self.scan_index >= len(self.universe):
            self.log.append("Scan complete")
            self.stop_scan()
            return

        ticker = self.universe[self.scan_index]
        self.scan_index += 1
        period = self.period_combo.currentText()
        interval = self.interval_combo.currentText()
        use_optimized = self.param_mode_combo.currentText() == "Optimized params"

        self.scan_busy = True
        self.worker_thread = QThread(self)
        self.worker = ScreenerScanWorker(self.parent_window, self.cache, ticker, period, interval, use_optimized)
        self.worker.moveToThread(self.worker_thread)
        self.worker_thread.started.connect(self.worker.run)
        self.worker.finished.connect(self.on_worker_finished)
        self.worker.failed.connect(self.on_worker_failed)
        self.worker.finished.connect(lambda *_: self.worker_thread.quit())
        self.worker.failed.connect(lambda *_: self.worker_thread.quit())
        self.worker_thread.finished.connect(self.on_worker_thread_finished)
        self.worker_thread.start()

    def on_worker_finished(self, row, message):
        self.rows.append(row)
        self.apply_filters()
        self.log.append(message)
        self.scan_busy = False

    def on_worker_failed(self, message):
        self.log.append(message)
        self.scan_busy = False

    def on_worker_thread_finished(self):
        if self.worker is not None:
            self.worker.deleteLater()
            self.worker = None
        if self.worker_thread is not None:
            self.worker_thread.deleteLater()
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
        self.chat_history_main = QTextBrowser(); self.chat_history_main.setMaximumHeight(170)
        self.chat_input_main = QLineEdit(); self.chat_input_main.setPlaceholderText("Ask AI about this company...")
        self.chat_send_main = QPushButton("Ask AI")
        self.chat_send_main.clicked.connect(self.ask_ai_main)

        rl.addWidget(QLabel("Company profile"))
        rl.addWidget(self.profile_main)
        rl.addWidget(QLabel("Order book"))
        rl.addWidget(self.order_book_main)
        rl.addWidget(QLabel("AI chat"))
        rl.addWidget(self.chat_history_main)
        rl.addWidget(self.chat_input_main)
        rl.addWidget(self.chat_send_main)

        buttons = [
            ("Refresh", lambda: self.refresh_data(force_refresh=True)),
            ("Start realtime", lambda: self.realtime_timer.start(30000)),
            ("Stop realtime", self.realtime_timer.stop),
            ("Open dynamic screener", self.open_screener),
            ("Open backtest lab", self.open_backtest),
            ("Open metrics & competitors", self.open_metrics_trends),
            ("Open financial dashboard", self.open_financial_dashboard),
            ("Open financial statements", self.open_financial_statements),
        ]
        for title, callback in buttons:
            btn = QPushButton(title)
            btn.clicked.connect(callback)
            rl.addWidget(btn)
        rl.addStretch(1)

        split.addWidget(left); split.addWidget(right); split.setSizes([1280, 390]); split.setStretchFactor(0, 5); split.setStretchFactor(1, 2); split.setChildrenCollapsible(False)

    def _setup_menu(self):
        tools_menu = self.menuBar().addMenu("Tools")
        backtest_action = tools_menu.addAction("Backtest Lab")
        backtest_action.triggered.connect(self.open_backtest)
        screener_action = tools_menu.addAction("Dynamic Screener")
        screener_action.triggered.connect(self.open_screener)
        metrics_action = tools_menu.addAction("Metrics & Competitors")
        metrics_action.triggered.connect(self.open_metrics_trends)
        dashboard_action = tools_menu.addAction("Financial Metrics Dashboard")
        dashboard_action.triggered.connect(self.open_financial_dashboard)
        statements_action = tools_menu.addAction("Financial Statements")
        statements_action.triggered.connect(self.open_financial_statements)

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
        self.render_chart(df)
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
        context = {
            "ticker": self.current_ticker,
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
        }
        return context

    def ask_ai_main(self):
        prompt = self.chat_input_main.text().strip()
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
            self.chat_history_main.append(f"[System] Invalid API key. Put OPENAI_API_KEY=sk-... in {OPENAI_KEY_FILE}")
            return

        context = self._build_main_ai_context()
        payload = {
            "model": "gpt-4o-mini",
            "messages": [
                {"role": "system", "content": "You are a trading assistant. Use ONLY app context. Analyze dry numbers: line coordinates, active indicator numeric values, trend slope and indicator behavior. No external market data."},
                {"role": "user", "content": f"Context:\n{json.dumps(context, ensure_ascii=False, default=str)[:12000]}\n\nQuestion:\n{prompt}"},
            ],
            "temperature": 0.2,
        }
        req = request.Request(
            "https://api.openai.com/v1/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json", "Authorization": f"Bearer {api_key}"},
            method="POST",
        )

        self.chat_history_main.append(f"[You] {prompt}")
        try:
            with request.urlopen(req, timeout=45) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            ans = data.get("choices", [{}])[0].get("message", {}).get("content", "No answer")
        except Exception as exc:
            ans = f"Request failed: {exc}"
        self.chat_history_main.append(f"[AI] {ans}")
        self.chat_input_main.clear()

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


class MetricChartCard(QWidget):
    def __init__(self, title, value_type, series, description=""):
        super().__init__()
        self.value_type = value_type
        self.series = series
        lay = QVBoxLayout(self)
        self.title = QLabel(title)
        self.subtitle = QLabel(description)
        self.subtitle.setStyleSheet("color:#9ea9b7;font-size:9pt;")
        self.plot = pg.PlotWidget()
        self.plot.setBackground("#0b111c")
        self.plot.showGrid(x=True, y=True, alpha=0.15)
        lay.addWidget(self.title)
        if description:
            lay.addWidget(self.subtitle)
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
        if self.series is None or len(self.series.dropna()) == 0:
            self.plot.setTitle("Insufficient data")
            return
        s = self.series.dropna()
        xs = np.arange(len(s))
        ys = s.astype(float).values
        self.plot.plot(xs, ys, pen=pg.mkPen("#4ac6ff", width=1.8), symbol='o', symbolSize=4, symbolBrush="#f6a500")
        labels = [str(i)[:10] for i in s.index]
        ax = self.plot.getAxis('bottom')
        ax.setTicks([list(zip(xs, labels))])
        self.plot.setTitle(f"Latest: {self._fmt(float(ys[-1]))} | {labels[-1]}")


class FinancialMetricsDashboardWindow(QDialog, MarketDataMixin):
    def __init__(self, parent):
        super().__init__(parent)
        self.parent_window = parent
        self.cache = parent.cache
        self.setWindowTitle("Financial Metrics Dashboard")
        self.resize(1650, 980)
        self._build_ui()
        self._theme()

    @staticmethod
    def _safe_div(a, b):
        try:
            return a / b.replace(0, np.nan)
        except Exception:
            return pd.Series(dtype=float)

    @staticmethod
    def _to_series(frame, names):
        if frame is None or frame.empty:
            return pd.Series(dtype=float)
        for nm in names:
            if nm in frame.index:
                s = pd.to_numeric(frame.loc[nm], errors="coerce")
                s.index = pd.to_datetime(s.index, errors='coerce')
                s = s.dropna()
                return s.sort_index()
        return pd.Series(dtype=float)

    def _get_frames(self, ticker, freq):
        tk = yfinance.Ticker(ticker)
        q = freq == "Quarterly"
        if q:
            return tk.quarterly_financials, tk.quarterly_balance_sheet, tk.quarterly_cashflow, tk.info or {}
        return tk.financials, tk.balance_sheet, tk.cashflow, tk.info or {}

    def _const_series(self, value, index):
        if index is None or len(index) == 0 or value is None:
            return pd.Series(dtype=float)
        return pd.Series([value] * len(index), index=index)

    def _build_metric_entries(self, fin, bal, cf, info):
        rev = self._to_series(fin, ["Total Revenue", "Revenue"])
        gp = self._to_series(fin, ["Gross Profit"])
        op_inc = self._to_series(fin, ["Operating Income"])
        ebitda = self._to_series(fin, ["EBITDA"])
        ebit = self._to_series(fin, ["EBIT"])
        net_inc = self._to_series(fin, ["Net Income", "Net Income Common Stockholders"])
        pretax = self._to_series(fin, ["Pretax Income", "Income Before Tax"])
        tax_exp = self._to_series(fin, ["Tax Provision", "Tax Rate For Calcs"])  # partial

        ocf = self._to_series(cf, ["Operating Cash Flow", "Total Cash From Operating Activities"])
        fcf = self._to_series(cf, ["Free Cash Flow"])
        capex = self._to_series(cf, ["Capital Expenditure", "Capital Expenditures"])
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
        shares = self._to_series(bal, ["Ordinary Shares Number", "Share Issued"])

        if fcf.empty and (ocf is not None and capex is not None and not ocf.empty):
            fcf = ocf + capex

        idx = rev.index if not rev.empty else (net_inc.index if not net_inc.empty else total_assets.index)
        if idx is None or len(idx) == 0:
            idx = pd.Index([])

        sh = shares.reindex(idx).ffill().bfill() if not shares.empty else self._const_series(info.get("sharesOutstanding"), idx)
        price = self._const_series(info.get("regularMarketPrice"), idx)
        mcap = self._const_series(info.get("marketCap"), idx)
        ev = self._const_series(info.get("enterpriseValue"), idx)

        # helpers
        yoy = lambda s: (s.pct_change(1) * 100) if s is not None and len(s) > 1 else pd.Series(dtype=float)
        cagr = lambda s: pd.Series([((float(s.iloc[-1]) / float(s.iloc[0])) ** (1 / max(len(s)-1,1)) - 1) * 100], index=[s.index[-1]]) if s is not None and len(s) > 1 and s.iloc[0] not in [0, np.nan] else pd.Series(dtype=float)

        avg_assets = ((total_assets + total_assets.shift(1)) / 2)
        avg_equity = ((equity + equity.shift(1)) / 2)

        # core derived
        eps = self._safe_div(net_inc, sh)
        dps = self._safe_div(dividends.abs(), sh)
        bps = self._safe_div(equity, sh)
        tbvps = self._safe_div(equity, sh)
        fcf_ps = self._safe_div(fcf, sh)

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
        rotic = self._safe_div(op_inc * (1 - self._safe_div(tax_exp, pretax).fillna(0)), (total_debt + equity)) * 100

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

        # Risk scores approximations when available
        wc_assets = self._safe_div(wc, total_assets)
        re_assets = self._safe_div(self._to_series(bal, ["Retained Earnings"]), total_assets)
        ebit_assets = self._safe_div(ebit, total_assets)
        sales_assets = self._safe_div(rev, total_assets)
        mve_tl = self._safe_div(mcap, self._to_series(bal, ["Total Liabilities Net Minority Interest", "Total Liabilities"]))
        altman = 1.2*wc_assets + 1.4*re_assets + 3.3*ebit_assets + 0.6*mve_tl + 1.0*sales_assets
        piotroski = pd.Series(dtype=float)
        if len(idx) >= 2:
            score = (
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
            piotroski = score

        tax_burden = self._safe_div(net_inc, pretax)
        interest_burden = self._safe_div(pretax, ebit)

        # sector optional
        rule40_fcf = yoy(rev) + fcf_m
        rule40_ebitda = yoy(rev) + ebitda_m

        metrics = []
        def add(mid, title, cat, series, vtype="ratio", desc=""):
            metrics.append({"id": mid, "title": title, "category": cat, "series": series.dropna() if isinstance(series, pd.Series) else pd.Series(dtype=float), "value_type": vtype, "description": desc})

        # Growth
        add("revenue","Revenue","Growth",rev,"currency")
        add("revenue_yoy","Revenue growth YoY","Growth",yoy(rev),"percent")
        add("revenue_qoq","Revenue growth QoQ","Growth",yoy(rev),"percent")
        add("revenue_cagr","Revenue CAGR","Growth",cagr(rev),"percent")
        add("gross_profit","Gross profit","Growth",gp,"currency")
        add("gross_profit_growth","Gross profit growth","Growth",yoy(gp),"percent")
        add("operating_income","Operating income","Growth",op_inc,"currency")
        add("operating_income_growth","Operating income growth","Growth",yoy(op_inc),"percent")
        add("ebitda","EBITDA","Growth",ebitda,"currency")
        add("ebitda_growth","EBITDA growth","Growth",yoy(ebitda),"percent")
        add("ebit","EBIT","Growth",ebit,"currency")
        add("net_income","Net income","Growth",net_inc,"currency")
        add("net_income_growth","Net income growth","Growth",yoy(net_inc),"percent")
        add("eps_basic","EPS basic","Growth",eps,"perShare")
        add("eps_diluted","EPS diluted","Growth",eps,"perShare")
        add("eps_growth","EPS growth","Growth",eps_g,"percent")
        add("free_cash_flow","Free cash flow","Cash Flow",fcf,"currency")
        add("free_cash_flow_growth","Free cash flow growth","Cash Flow",yoy(fcf),"percent")
        add("operating_cash_flow","Operating cash flow","Cash Flow",ocf,"currency")
        add("operating_cash_flow_growth","Operating cash flow growth","Cash Flow",yoy(ocf),"percent")
        add("book_value_per_share","Book value per share","Per-share Metrics",bps,"perShare")
        add("tangible_book_value_per_share","Tangible book value/share","Per-share Metrics",tbvps,"perShare")
        add("dividend_per_share","Dividend per share","Per-share Metrics",dps,"perShare")
        add("dividend_growth","Dividend growth","Per-share Metrics",yoy(dps),"percent")
        add("share_count","Share count outstanding","Per-share Metrics",sh,"integer")
        add("share_count_dilution","Share count dilution","Per-share Metrics",yoy(sh),"percent")

        # Margins
        add("gross_margin","Gross margin","Margins",gross_m,"percent")
        add("operating_margin","Operating margin","Margins",op_m,"percent")
        add("ebitda_margin","EBITDA margin","Margins",ebitda_m,"percent")
        add("ebit_margin","EBIT margin","Margins",ebit_m,"percent")
        add("net_profit_margin","Net profit margin","Margins",net_m,"percent")
        add("fcf_margin","Free cash flow margin","Margins",fcf_m,"percent")
        add("ocf_margin","Operating cash flow margin","Margins",ocf_m,"percent")
        add("pretax_margin","Pretax margin","Margins",pretax_m,"percent")

        # Profitability/returns
        add("roe","ROE","Profitability / Returns",roe,"percent")
        add("roa","ROA","Profitability / Returns",roa,"percent")
        add("roic","ROIC","Profitability / Returns",roic,"percent")
        add("roce","ROCE","Profitability / Returns",roce,"percent")
        add("rotic","ROIC after tax","Profitability / Returns",rotic,"percent")

        # Efficiency
        add("asset_turnover","Asset turnover","Efficiency",asset_turn)
        add("inventory_turnover","Inventory turnover","Efficiency",inv_turn)
        add("receivables_turnover","Receivables turnover","Efficiency",rec_turn)
        add("payables_turnover","Payables turnover","Efficiency",pay_turn)
        add("working_capital_turnover","Working capital turnover","Efficiency",wc_turn)
        add("cash_conversion_cycle","Cash conversion cycle","Efficiency",ccc)
        add("dso","Days sales outstanding","Efficiency",dso)
        add("dio","Days inventory outstanding","Efficiency",dio)
        add("dpo","Days payable outstanding","Efficiency",dpo)

        # Liquidity
        add("current_ratio","Current ratio","Liquidity",curr_ratio)
        add("quick_ratio","Quick ratio","Liquidity",quick_ratio)
        add("cash_ratio","Cash ratio","Liquidity",cash_ratio)
        add("working_capital","Working capital","Liquidity",wc,"currency")
        add("operating_cash_flow_ratio","Operating cash flow ratio","Liquidity",ocf_ratio)

        # Debt/solvency
        add("total_debt","Total debt","Debt / Solvency",total_debt,"currency")
        add("short_term_debt","Short-term debt","Debt / Solvency",st_debt,"currency")
        add("long_term_debt","Long-term debt","Debt / Solvency",lt_debt,"currency")
        add("net_debt","Net debt","Debt / Solvency",net_debt,"currency")
        add("debt_to_equity","Debt to equity","Debt / Solvency",dte)
        add("debt_to_assets","Debt to assets","Debt / Solvency",dta)
        add("net_debt_to_ebitda","Net debt to EBITDA","Debt / Solvency",nde)
        add("total_debt_to_ebitda","Total debt to EBITDA","Debt / Solvency",tde)
        add("interest_coverage","Interest coverage","Debt / Solvency",int_cov)
        add("equity_ratio","Equity ratio","Debt / Solvency",eq_ratio)

        # Valuation
        add("market_cap","Market cap","Valuation",mcap,"currency")
        add("enterprise_value","Enterprise value","Valuation",ev,"currency")
        add("pe","P/E","Valuation",pe)
        add("forward_pe","Forward P/E","Valuation",self._const_series(info.get("forwardPE"), idx))
        add("ps","P/S","Valuation",ps)
        add("pb","P/B","Valuation",pb)
        add("pfcf","P/FCF","Valuation",pfcf)
        add("ev_revenue","EV/Revenue","Valuation",ev_rev)
        add("ev_sales","EV/Sales","Valuation",ev_rev)
        add("ev_ebitda","EV/EBITDA","Valuation",ev_ebitda)
        add("ev_ebit","EV/EBIT","Valuation",ev_ebit)
        add("peg","PEG","Valuation",peg)
        add("dividend_yield","Dividend yield","Valuation",div_yield,"percent")
        add("earnings_yield","Earnings yield","Valuation",earn_yield,"percent")
        add("fcf_yield","Free cash flow yield","Valuation",fcf_yield,"percent")
        add("buyback_yield","Buyback yield","Valuation",buyback_yield,"percent")
        add("shareholder_yield","Shareholder yield","Valuation",shareholder_yield,"percent")

        # Cash flow quality
        add("cash_conversion","Cash conversion (FCF/NI)","Cash Flow",cash_conversion)
        add("accrual_ratio","Accrual ratio","Cash Flow",accrual_ratio)
        add("capex","CapEx","Cash Flow",capex,"currency")
        add("capex_revenue","CapEx/Revenue","Cash Flow",capex_rev)
        add("capex_ocf","CapEx/Operating CF","Cash Flow",capex_ocf)
        add("sbc","Stock-based compensation","Cash Flow",sbc,"currency")
        add("sbc_revenue","SBC/Revenue","Cash Flow",sbc_rev,"percent")

        # Risk
        add("altman_z","Altman Z-Score","Financial Health / Risk",altman)
        add("piotroski_f","Piotroski F-Score","Financial Health / Risk",piotroski)
        add("interest_burden","Interest burden ratio","Financial Health / Risk",interest_burden)
        add("tax_burden","Tax burden ratio","Financial Health / Risk",tax_burden)
        add("financial_leverage","Financial leverage ratio","Financial Health / Risk",fin_lev)

        # Per-share
        add("eps","EPS","Per-share Metrics",eps,"perShare")
        add("fcf_per_share","FCF per share","Per-share Metrics",fcf_ps,"perShare")

        # optional sector
        add("rule40_fcf","Rule of 40 (growth + FCF margin)","Optional Sector Metrics",rule40_fcf,"percent")
        add("rule40_ebitda","Rule of 40 (growth + EBITDA margin)","Optional Sector Metrics",rule40_ebitda,"percent")
        return metrics

    def _build_ui(self):
        layout = QVBoxLayout(self)
        top = QHBoxLayout()
        self.ticker_edit = QLineEdit(self.parent_window.current_ticker)
        self.freq_combo = QComboBox(); self.freq_combo.addItems(["Annual", "Quarterly"])
        self.theme_combo = QComboBox(); self.theme_combo.addItems(["Dark", "Light"])
        self.theme_combo.currentTextChanged.connect(self._apply_theme_choice)
        self.load_btn = QPushButton("Load Financial Dashboard")
        self.load_btn.clicked.connect(self.load_dashboard)
        for w in [QLabel("Ticker"), self.ticker_edit, QLabel("Frequency"), self.freq_combo, QLabel("Theme"), self.theme_combo, self.load_btn]:
            top.addWidget(w)
        top.addStretch(1)
        layout.addLayout(top)

        self.summary = QLabel("Select ticker and load dashboard")
        self.status = QLabel("")
        layout.addWidget(self.summary)
        layout.addWidget(self.status)

        self.toolbox = QToolBox()
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.container = QWidget()
        self.container_layout = QVBoxLayout(self.container)
        self.container_layout.addWidget(self.toolbox)
        self.container_layout.addStretch(1)
        self.scroll.setWidget(self.container)
        layout.addWidget(self.scroll, 1)

    def _theme(self):
        self.setStyleSheet(
            """
            QDialog, QWidget { background: #0b0f14; color: #d7deea; font-size: 10.5pt; }
            QLabel { color: #f6a500; font-weight: 600; }
            QPushButton { background: #1b2635; border: 1px solid #2f4057; border-radius: 4px; padding: 6px; color: #f0f4fb; }
            QPushButton:hover { background: #233247; }
            QComboBox, QLineEdit, QToolBox, QScrollArea { background: #111823; border: 1px solid #263445; border-radius: 4px; color: #d7deea; }
            """
        )

    def _apply_theme_choice(self, choice):
        if choice == "Light":
            self.setStyleSheet(
                """
                QDialog, QWidget { background: #f4f6fb; color: #111827; font-size: 10.5pt; }
                QLabel { color: #1f3a8a; font-weight: 600; }
                QPushButton { background: #ffffff; border: 1px solid #94a3b8; border-radius: 4px; padding: 6px; color: #111827; }
                QComboBox, QLineEdit, QToolBox, QScrollArea { background: #ffffff; border: 1px solid #cbd5e1; color: #111827; }
                """
            )
        else:
            self._theme()

    def _clear_toolbox(self):
        while self.toolbox.count():
            w = self.toolbox.widget(0)
            self.toolbox.removeItem(0)
            w.deleteLater()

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
            metrics = self._build_metric_entries(fin, bal, cf, info)
            if not metrics:
                self.status.setText("Empty state: no financial metrics available")
                self._clear_toolbox()
                self.load_btn.setEnabled(True)
                return
            grouped = {}
            for m in metrics:
                grouped.setdefault(m["category"], []).append(m)
            order = [
                "Growth", "Margins", "Profitability / Returns", "Cash Flow", "Liquidity",
                "Debt / Solvency", "Valuation", "Efficiency", "Financial Health / Risk",
                "Per-share Metrics", "Optional Sector Metrics",
            ]
            self._clear_toolbox()
            for cat in order:
                items = grouped.get(cat, [])
                section = QWidget(); lay = QVBoxLayout(section)
                for m in items:
                    card = MetricChartCard(m["title"], m["value_type"], m["series"], m.get("description", ""))
                    lay.addWidget(card)
                lay.addStretch(1)
                self.toolbox.addItem(section, f"{cat} ({len(items)})")
            self.summary.setText(
                f"{ticker} | {info.get('longName', ticker)} | Sector: {info.get('sector', 'n/a')} | Freq: {freq}"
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
        self.open_metrics_btn = QPushButton("Open Metrics & Competitors")
        self.open_metrics_btn.clicked.connect(lambda: self.open_from_terminal("metrics"))
        self.open_dashboard_btn = QPushButton("Open Financial Dashboard")
        self.open_dashboard_btn.clicked.connect(lambda: self.open_from_terminal("dashboard"))
        for b in [self.open_terminal_btn, self.open_screener_btn, self.open_backtest_btn, self.open_metrics_btn, self.open_dashboard_btn]:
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
        elif what == "metrics":
            wnd.open_metrics_trends()
        elif what == "dashboard":
            wnd.open_financial_dashboard()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    pg.setConfigOptions(antialias=True, foreground="#d7deea", background="#0b111c")
    window = StartupHubWindow()
    window.show()
    sys.exit(app.exec_())
