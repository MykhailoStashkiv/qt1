import os
import sys
from glb import *

import pandas as pd
from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QDockWidget, QWidget, QVBoxLayout, QPushButton,
    QDialog, QLabel, QComboBox, QFormLayout, QHBoxLayout, QCheckBox
)
from PyQt5.QtCore import QTimer
from config import Config
from MainWindow import *
import finplot as fplt
import yfinance
import numpy as np
from datetime import date
import time
from settings_form import Ui_Settings_form
from base_company import base


def safe_read_csv(path, default_columns=None):
    try:
        return pd.read_csv(path)
    except FileNotFoundError:
        return pd.DataFrame(columns=default_columns or [])




def _period_to_days(period_text):
    try:
        value = int(''.join(ch for ch in period_text if ch.isdigit()) or '0')
    except ValueError:
        return 0
    unit = ''.join(ch for ch in period_text if ch.isalpha()).lower()
    if unit == 'd':
        return value
    if unit == 'mo':
        return value * 30
    if unit == 'y':
        return value * 365
    if unit == 'm':
        return value * 30
    return value


def _normalize_period_interval(period, interval):
    intraday_7d = {'1m'}
    intraday_60d = {'2m', '5m', '15m', '30m', '60m', '90m', '1h'}
    days = _period_to_days(period)

    if interval in intraday_7d and days > 7:
        return '7d', interval
    if interval in intraday_60d and days > 60:
        return '60d', interval
    return period, interval

def _normalize_ohlcv(df):
    if df is None or df.empty:
        return pd.DataFrame(columns=['Open', 'High', 'Low', 'Close', 'Volume'])

    normalized = df.copy()
    if isinstance(normalized.columns, pd.MultiIndex):
        normalized.columns = normalized.columns.get_level_values(0)

    for col in ['Open', 'High', 'Low', 'Close', 'Volume']:
        if col not in normalized.columns:
            normalized[col] = np.nan

    return normalized


def cached_download(cache, symbol, period, interval, max_age_s=300):
    period, interval = _normalize_period_interval(period, interval)
    key = (symbol, period, interval)
    now = time.time()
    cache_item = cache.get(key)

    if cache_item is not None:
        ts, frame = cache_item
        if now - ts <= max_age_s:
            return frame.copy()

    data = yfinance.download(
        symbol,
        period=period,
        interval=interval,
        progress=False,
        auto_adjust=False,
        group_by='column',
        threads=False,
    )
    frame = _normalize_ohlcv(data)
    cache[key] = (now, frame)
    return frame.copy()


def price_choise(price_choise_text):
    price_choise_value = None
    if price_choise_text == 'Open':
        price_choise_value = 0
    elif price_choise_text == 'High':
        price_choise_value = 1
    elif price_choise_text == 'Low':
        price_choise_value = 2
    elif price_choise_text == 'Close':
        price_choise_value = 3
    return price_choise_value


def tendetion_split(points):
    res = list()

    tmp = list()
    prev = points[0]
    direction = ''
    for curr in points[1:]:
        tmp.append(prev)
        if not direction:
            direction = 'up' if curr > prev else 'down'

        if direction == 'up' and curr < prev or direction == 'down' and curr > prev:
            direction = (lambda d: 'down' if d == 'up' else 'up')(direction)
            res.append(tmp)
            tmp = list()
            tmp.append(prev)

        prev = curr

    tmp.append(prev)
    res.append(tmp)
    return res


def find_plus_index(all_list, size):
    find_plus_index_i = []

    for i in range(len(all_list) - size):

        if all_list[i] < 0:
            continue

        flag = True
        for n in range(1, size + 1):
            if all_list[i + n] > 0:
                flag = False
                break
        if flag:
            find_plus_index_i.append(i)
    return find_plus_index_i

    # 2 Функція для перевірки чи всі числа ПІСЛЯ є негативними


def if_value_after_is_negative(all_list, plus_value_index_list):
    # macd_value = self.check_macd()
    # find_plus_index = self.find_plus_index()
    marker = True
    for m in all_list[plus_value_index_list[-1] + 1:]:
        if m > 0:
            marker = False
    return marker

    # 3 Функція перевірки Чи ряд чисел ДО також є позитивним
    # find_plus_index = self.find_plus_index()
    # macd_value = self.check_macd()
    # proof_a_macd_trend_before = self.proof_period_before_macd


def if_value_before_is_positive(all_list, plus_value_index_list, proof_before):
    marker = True
    n_value = plus_value_index_list[-1]
    for m in range(proof_before + 1):
        if all_list[n_value - m] < 0:
            marker = False
    return marker

    # 4 Функція пошуку негативного числа після якого ряд чисел позитивний
    # FIND MINUS INDEX FUNC


def find_minus_index(all_list, size):
    finded_minus_index = []
    for i in range(len(all_list) - size):
        if all_list[i] > 0:
            continue

        flag = True
        for n in range(1, size + 1):
            if all_list[i + n] < 0:
                flag = False
                break
        if flag:
            finded_minus_index.append(i)
    return finded_minus_index

    #  5 Функція перевірки чи ряд чисел ПІСЛЯ є позитивний
    # IF VALUE_AFTER_IS_POSITIVE
    # RETURN MARKER


def if_value_after_is_positive(all_list, minus_value_index_list):
    marker = True
    for m in all_list[minus_value_index_list[-1] + 1:]:
        if m < 0:
            marker = False
    return marker

    # 6 Функція перевірки чи числа ДО також є негативними


def if_value_before_is_negative(all_list, plus_value_index_list, proof_before):
    marker = True
    n_n = plus_value_index_list[-1]
    for m in range(proof_before + 1):
        if all_list[n_n - m] > 0:
            marker = False
    return marker

    #     Де MACD і Signal line?

    # MACD Tendetion


def tendention_recognize(tendention_split):
    tnd = []
    value = tendention_split
    for i in value:
        if i[0] > i[-1]:
            tnd.append('Down')
        else:
            tnd.append('Up')
    return tnd


class SubWindow:
    def __init__(self):
        self.form = None
        self.ui = None




class ScreenerWindow(QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        self.parent_window = parent
        self.setWindowTitle('Screener')
        self.resize(420, 280)

        layout = QVBoxLayout(self)
        form = QFormLayout()

        self.data_base = QComboBox()
        self.data_base.addItems(['Nasdaq', 'NYSE', 'S&P 500', 'Crypto', 'My list', 'Forex'])
        self.mode = QComboBox()
        self.mode.addItems(['Filter', 'All value'])
        self.interval = QComboBox()
        self.interval.addItems(['1m', '5m', '15m', '1h', '1d', '1wk', '1mo'])
        self.indicator_checks = {}

        form.addRow(QLabel('Data base'), self.data_base)
        form.addRow(QLabel('Scan mode'), self.mode)
        form.addRow(QLabel('Interval'), self.interval)
        layout.addLayout(form)

        layout.addWidget(QLabel('Indicators for scan/graph'))
        for name, enabled in self.parent_window.graph_indicator_settings.items():
            cb = QCheckBox(name)
            cb.setChecked(enabled)
            self.indicator_checks[name] = cb
            layout.addWidget(cb)

        btn_row = QHBoxLayout()
        run_btn = QPushButton('Run scan')
        run_btn.clicked.connect(self.run_scan)
        close_btn = QPushButton('Close')
        close_btn.clicked.connect(self.close)
        btn_row.addWidget(run_btn)
        btn_row.addWidget(close_btn)
        layout.addLayout(btn_row)

    def run_scan(self):
        self.parent_window.comboBox_data_base.setCurrentText(self.data_base.currentText())
        for name, cb in self.indicator_checks.items():
            self.parent_window.graph_indicator_settings[name] = cb.isChecked()
        self.parent_window.comboBox_interval.setCurrentText(self.interval.currentText())
        if self.mode.currentText() == 'Filter':
            self.parent_window.radioButton_filter_mod.setChecked(True)
        else:
            self.parent_window.radioButton_all_value_mod.setChecked(True)
        self.parent_window.choise_mod()
        self.parent_window.get_input_setting()
        self.parent_window.call_cycle_or_filter_func()


class MyWindow(QMainWindow, Ui_MainWindow):
    def __init__(self, *args, **kwargs):
        super(MyWindow, self).__init__(*args, **kwargs)

        self.y_price_list = []
        self.top_line_y = []
        self.bot_line_y = []
        self.trend_ratio = None
        self.bot_line_candles = None
        self.top_line_candles = None
        self.when_macd_cross = None
        self.size = None
        self.fast = None
        self.slow = None
        self.signal = None

        wnd_list = [
            'setting'
        ]

        self.subwindows = {}
        for wnd in wnd_list:
            self.subwindows[wnd] = SubWindow()

        # Налаштування MACD
        self.macd_settings = {'1EMA': 26, '2EMA': 12, 'Signal line': 9, 'When MACD cross': 10, 'Proof period MACD': 1,
                              'Range to last crossing': 1}
        # Налаштування RSI
        self.rsi_settings = {'Period': 14, 'Overbought': 70, 'Oversold': 30}
        # Налаштування для ліній
        self.line_settings = {'Range between': 1, 'Proof period': 2, 'Resistance candles': 21, 'Support candles': 25,
                              'Resistance price': 'Close', 'Support price': 'Close'}

        self.clear_companyt_list = []
        self.signal = []

        # Змінні які активовують функцію, їх перезаписується на True / False
        self.df = None
        self.if_use_macd_tendention = None
        self.if_use_macd_cross = None
        self.if_use_where_is_macd = None
        self.if_use_rsi_tendention = None
        self.if_use_where_is_rsi = None
        self.if_use_lines = None
        self.if_use_ema = None

        # Filter mobe
        self.fm_if_use_macd_tendention = None
        self.fm_if_use_macd_cross = None
        self.fm_if_use_where_is_macd = None
        self.fm_if_use_rsi_tendention = None
        self.fm_if_use_where_is_rsi = None
        self.fm_if_use_lines = None
        self.fm_if_use_ema = None
        self.fm_if_use_trend_ratio = None
        self.fm_line_special = []

        # початки ГОЛОВНИХ СИГНАЛІВ!!!!
        self.main_signal = None
        self.main_signal_ema = None
        self.main_signal_rsi = None
        self.main_signal_lines = None
        self.main_signal_macd = None

        # КІНЕЦЬ ГОЛОВНІ СИГНАЛИ!!!!

        self.ema200 = None
        self.proof_period_line = None
        self.near_line = None
        self.bottom_new_line_end = None
        self.bottom_line_end = None
        self.bottom_line_start = None
        self.top_new_line_end = None
        self.top_line_end = None
        self.top_line_start = None
        self.proof_period_after_macd = None
        self.proof_period_before_macd = None
        self.period_rsi = None
        self.oversold = None
        self.overbought = None
        self.proof = None

        self.price_choise_value_bottom = None
        self.price_choise_text_bottom = None
        self.price_choise_value_top = None
        self.price_choise_text_top = None
        self.rv_number_candles = None
        self.rv_price_choise = None
        self.top_trend_line_use = True
        self.bottom_trend_line_use = True
        self.download_cache = {}
        self.realtime_timer = QTimer(self)
        self.realtime_timer.timeout.connect(self.refresh_realtime)
        self.realtime_interval_ms = 60_000
        self.graph_indicator_settings = {
            'EMA 20': True,
            'EMA 50': True,
            'SMA 20': False,
            'SMA 50': False,
            'Bollinger Bands': True,
            'VWAP': False,
            'MACD': True,
            'RSI': True,
        }

        self.setupUi(self)
        self.apply_modern_ui()
        self.setup_tool_dock()
        self.setup_indicator_menu()

        self.pushButton_show_graph.clicked.connect(fplt.close)
        self.pushButton_show_graph.clicked.connect(self.get_input_setting)
        self.pushButton_show_graph.clicked.connect(self.show_graf)
        self.pushButton_show_graph.clicked.connect(fplt.show)
        self.pushButton_show_graph.clicked.connect(self.start_realtime_updates)

        self.pushButton_add_company.clicked.connect(self.add_to_list)
        self.pushButton_add_company.clicked.connect(self.create_company_csv)
        self.pushButton_del_company.clicked.connect(self.del_from_file)
        self.pushButton_del_company.clicked.connect(self.create_company_csv)
        self.pushButton_buy.clicked.connect(self.journal_trade)

        self.pushButton_cycle.clicked.connect(self.get_input_setting)
        self.pushButton_cycle.clicked.connect(self.call_cycle_or_filter_func)
        # self.pushButton_cycle.clicked.connect(self.filter_mod)
        self.pushButton_settings.clicked.connect(self.open_settings_window)

        # If you use MACD
        self.checkBox_where_is_macd.stateChanged.connect(self.if_you_use_function_func)
        self.checkBox_macd_cross.stateChanged.connect(self.if_you_use_function_func)
        self.checkBox_macd_tendention.stateChanged.connect(self.if_you_use_function_func)
        # If you use RSI
        self.checkBox_where_is_rsi.stateChanged.connect(self.if_you_use_function_func)
        self.checkBox_rsi_value_tendention.stateChanged.connect(self.if_you_use_function_func)
        # If you use LINES
        self.checkBox_line.stateChanged.connect(self.if_you_use_function_func)
        # If you use EMA
        self.checkBox_trend_direction.stateChanged.connect(self.if_you_use_function_func)

        # Filter mod
        self.checkBox_fm_ema.stateChanged.connect(self.fm_if_you_use_func)
        self.checkBox_fm_where_is_macd.stateChanged.connect(self.fm_if_you_use_func)
        self.checkBox_fm_macd_cross.stateChanged.connect(self.fm_if_you_use_func)
        self.checkBox_fm_macd_value_rising_or_faling.stateChanged.connect(self.fm_if_you_use_func)
        self.checkBox_fm_where_is_rsi.stateChanged.connect(self.fm_if_you_use_func)
        self.checkBox_fm_rsi_value_rising_or_faling.stateChanged.connect(self.fm_if_you_use_func)
        self.checkBox_fm_lines.stateChanged.connect(self.fm_if_you_use_func)
        self.checkBox_fm_mtrend_ratio.stateChanged.connect(self.fm_if_you_use_func)

        # Choise mod
        self.radioButton_filter_mod.clicked.connect(self.choise_mod)
        self.radioButton_all_value_mod.clicked.connect(self.choise_mod)

        self.comboBox_data_base.currentTextChanged.connect(self.satlabel_data_base)

        self.config = Config()

        valid_period = ['y', 'mo', 'd', 'm']
        for i in valid_period:
            self.comboBox_period.addItem(i)

        valid_interval = ['1m', '2m', '5m', '15m', '30m', '60m', '90m', '1h', '1d', '5d', '1wk', '1mo', '3mo']
        for i in valid_interval:
            self.comboBox_interval.addItem(i)

        self.comboBox_interval.setCurrentText('1d')

        for i in self.config.favorite_company_list:
            self.comboBox_favorite_company.addItem(i)

        trend_direction_cb_list = ['Up', 'Down']
        where_macd_cb_list = ['MACD overbought', 'MACD oversold']
        macd_cross_cb_list = ['Cross up', 'Cross down']
        macd_value_fall_or_ris_cb_list = ['MACD value falling', 'MACD value rissing']
        where_rsi_cb_list = ['RSI overbought', 'RSI oversold']
        value_rsi_cb_list = ['Value RSI falling', 'Value RSI rising']
        lines_cb_list = ['The price is in the corridor', 'The price is above the resistance line',
                         'The price is below the support line', 'The price is approaching the resistance line',
                         'The price is approaching the support line',
                         'Bounce from the resistance line',
                         'Bounce from the support line',
                         'Fake breakdown resistance line', 'Fake breakdown support line']

        data_base = ['Nasdaq', 'NYSE', 'S&P 500', 'Crypto', 'My list', 'Forex']

        for i in data_base:
            self.comboBox_data_base.addItem(i)

        for i in trend_direction_cb_list:
            self.comboBox_fm_ema_signal.addItem(i)

        for i in where_macd_cb_list:
            self.comboBox_fm_where_is_macd.addItem(i)

        for i in macd_cross_cb_list:
            self.comboBox_fm_macd_cross.addItem(i)

        for i in macd_value_fall_or_ris_cb_list:
            self.comboBox_fm_macd_tendention.addItem(i)

        for i in where_rsi_cb_list:
            self.comboBox_fm_where_is_rsi.addItem(i)

        for i in value_rsi_cb_list:
            self.comboBox_fm_rsi_tendention.addItem(i)

        for i in lines_cb_list:
            self.comboBox_fm_lines.addItem(i)

        self.lineEdit_ticker_name.setText(self.config.favorite_company_name)
        self.comboBox_favorite_company.setCurrentText(self.config.favorite_company_name)
        self.spinBox_period.setValue(self.config.period_value)
        self.comboBox_period.setCurrentText(self.config.interval_text)
        self.comboBox_interval.setCurrentText(self.config.interval)
        self.comboBox_favorite_company.currentTextChanged.connect(self.show_info)

        def save_cfg():
            self.config.favorite_company_name = self.lineEdit_ticker_name.text()
            self.config.period_value = self.spinBox_period.value()
            self.config.interval_text = self.comboBox_period.currentText()
            self.config.interval = self.comboBox_interval.currentText()
            # self.checkBox_relative_value.setChecked(False)
            self.config.update()

        self.spinBox_period.valueChanged.connect(save_cfg)
        self.comboBox_period.currentIndexChanged.connect(save_cfg)
        self.comboBox_interval.currentTextChanged.connect(save_cfg)
        self.comboBox_favorite_company.currentTextChanged.connect(save_cfg)

        self.company_name = self.comboBox_favorite_company.currentText()
        self.get_period = str(self.spinBox_period.value()) + self.comboBox_period.currentText()
        self.get_interval = self.comboBox_interval.currentText()
        # self.df = cached_download(self.download_cache, self.company_name, self.get_period, self.get_interval)
        # self.df_test = yfinance.download(self.company_name, period=self.get_period, interval=self.get_interval)

        self.if_you_use_function_func()
        self.fm_if_you_use_func()
        QTimer.singleShot(0, self.show_info)
        QTimer.singleShot(250, self.open_home_chart)

    def apply_modern_ui(self):
        self.setStyleSheet("""
            QMainWindow, QWidget { background: #111827; color: #e5e7eb; font-size: 10pt; }
            QGroupBox { border: 1px solid #374151; border-radius: 8px; margin-top: 10px; padding-top: 10px; }
            QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 4px; color: #93c5fd; }
            QPushButton { background: #2563eb; border: none; border-radius: 6px; padding: 6px 10px; color: white; }
            QPushButton:hover { background: #1d4ed8; }
            QPushButton:pressed { background: #1e40af; }
            QLineEdit, QComboBox, QSpinBox, QTextBrowser { background: #1f2937; border: 1px solid #4b5563; border-radius: 6px; padding: 4px; }
            QCheckBox { spacing: 8px; }
            QLabel { color: #e5e7eb; }
        """)

    def setup_tool_dock(self):
        dock = QDockWidget('Tools', self)
        dock.setFeatures(QDockWidget.NoDockWidgetFeatures)
        panel = QWidget()
        layout = QVBoxLayout(panel)

        btn_graph = QPushButton('Graph')
        btn_graph.clicked.connect(self.show_graf)
        btn_screener = QPushButton('Screener')
        btn_screener.clicked.connect(self.open_screener_window)
        btn_refresh = QPushButton('Refresh now')
        btn_refresh.clicked.connect(self.refresh_realtime)

        self.graph_interval_combo = QComboBox()
        self.graph_interval_combo.addItems(['1m', '5m', '15m', '30m', '1h', '1d', '1wk', '1mo'])
        self.graph_interval_combo.setCurrentText(self.comboBox_interval.currentText())
        self.graph_interval_combo.currentTextChanged.connect(self.set_graph_interval)

        layout.addWidget(QLabel('Graph interval'))
        layout.addWidget(self.graph_interval_combo)
        layout.addWidget(btn_graph)
        layout.addWidget(btn_screener)
        layout.addWidget(btn_refresh)
        layout.addStretch(1)

        dock.setWidget(panel)
        self.addDockWidget(QtCore.Qt.LeftDockWidgetArea, dock)

    def setup_indicator_menu(self):
        menu = self.menuBar().addMenu('Indicators')
        for name in self.graph_indicator_settings:
            action = menu.addAction(name)
            action.setCheckable(True)
            action.setChecked(self.graph_indicator_settings[name])
            action.toggled.connect(lambda checked, indicator=name: self.set_indicator(indicator, checked))

        realtime_menu = self.menuBar().addMenu('Realtime')
        start_action = realtime_menu.addAction('Start realtime updates')
        stop_action = realtime_menu.addAction('Stop realtime updates')
        start_action.triggered.connect(self.start_realtime_updates)
        stop_action.triggered.connect(self.stop_realtime_updates)

    def set_indicator(self, name, enabled):
        self.graph_indicator_settings[name] = enabled

    def set_graph_interval(self, interval):
        self.comboBox_interval.setCurrentText(interval)
        self.get_input_setting(force_refresh=True)

    def open_screener_window(self):
        dialog = ScreenerWindow(self)
        dialog.exec_()

    def start_realtime_updates(self):
        if not self.realtime_timer.isActive():
            self.realtime_timer.start(self.realtime_interval_ms)

    def stop_realtime_updates(self):
        self.realtime_timer.stop()

    def refresh_realtime(self):
        self.get_input_setting(force_refresh=True)
        if self.df is None or self.df.empty:
            self.textBrowser_all_info.append('Realtime: no data to refresh.')
            return

        self.main_macd_func(self.fast, self.slow, self.signal)
        self.main_rsi_func()
        self.main_line_func()
        self.main_ema_func()
        self.main_signal_func()
        self.save_market_snapshot()

    def save_market_snapshot(self):
        if self.df is None or self.df.empty:
            return
        last = self.df.iloc[-1]
        row = {
            'timestamp': str(date.today()),
            'ticker': self.company_name,
            'interval': self.get_interval,
            'close': float(last.get('Close', np.nan)),
            'volume': float(last.get('Volume', np.nan)),
            'signal': self.label_main_signal.text(),
        }
        path = f'{CFG_FOLDER}market_snapshot.csv'
        try:
            existing = safe_read_csv(path)
            merged = pd.concat([existing, pd.DataFrame([row])], ignore_index=True)
        except Exception:
            merged = pd.DataFrame([row])
        merged.tail(2000).to_csv(path, index=False)

    def open_home_chart(self):
        self.get_input_setting(force_refresh=True)
        if self.df is not None and not self.df.empty:
            try:
                fplt.close()
                self.show_graf()
                fplt.show()
                self.start_realtime_updates()
            except Exception:
                self.textBrowser_all_info.append('Unable to auto-open chart.')

    def show_info(self):
        self.get_input_setting()
        if self.df is None or self.df.empty:
            self.textBrowser_all_info.append('No market data for selected ticker/interval.')
            return

        self.main_macd_func(self.fast, self.slow, self.signal)
        self.main_rsi_func()
        self.main_line_func()
        self.main_ema_func()
        self.main_signal_func()

    def create_company_csv(self):
        my_list = []
        company_list = self.config.favorite_company_list
        for i in company_list:
            d = dict(Symbol=i, Company_Name='None')
            my_list.append(d)
        df = pd.DataFrame(my_list)
        df.to_csv(f'{CFG_FOLDER}company_list.csv', index=False)

    def satlabel_data_base(self):
        nasdaq_base = safe_read_csv(f'{CFG_FOLDER}nasdaq.csv', ['Symbol'])
        nyse_base = safe_read_csv(f'{CFG_FOLDER}nyse.csv', ['Symbol'])
        sp500 = safe_read_csv(f'{CFG_FOLDER}sp500.csv', ['Symbol'])
        crypto = safe_read_csv(f'{CFG_FOLDER}Crypto (OPT Sharp Ratio).csv', ['Symbol'])
        my_list = safe_read_csv(f'{CFG_FOLDER}company_list.csv', ['Symbol'])
        forex_base = safe_read_csv(f'{CFG_FOLDER}forex.csv', ['Symbol'])
        nasdaq = len(nasdaq_base.get('Symbol', []))
        nyse = len(nyse_base.get('Symbol', []))
        sp500 = len(sp500.get('Symbol', []))
        crypto = len(crypto.get('Symbol', []))
        forex = len(forex_base.get('Symbol', []))
        my = len(my_list.get('Symbol', []))

        if self.comboBox_data_base.currentText() == 'Nasdaq':
            self.label_data_base.setText(f'Data Base Nasdaq: {nasdaq} items')
        if self.comboBox_data_base.currentText() == 'NYSE':
            self.label_data_base.setText(f'Data Base NYSE: {nyse} items')
        if self.comboBox_data_base.currentText() == 'My list':
            self.label_data_base.setText(f'Data Base My list: {my} items')
        if self.comboBox_data_base.currentText() == 'S&P 500':
            self.label_data_base.setText(f'Data Base S&P 500: {sp500} items')
        if self.comboBox_data_base.currentText() == 'Crypto':
            self.label_data_base.setText(f'Data Base Crypto: {crypto} items')
        if self.comboBox_data_base.currentText() == 'Forex':
            self.label_data_base.setText(f'Data Base Forex: {forex} items')

    def choise_mod(self):
        if self.radioButton_all_value_mod.isChecked():
            self.checkBox_fm_mtrend_ratio.setChecked(False)
            self.checkBox_fm_ema.setChecked(False)
            self.checkBox_fm_where_is_macd.setChecked(False)
            self.checkBox_fm_macd_cross.setChecked(False)
            self.checkBox_fm_macd_value_rising_or_faling.setChecked(False)
            self.checkBox_fm_where_is_rsi.setChecked(False)
            self.checkBox_fm_rsi_value_rising_or_faling.setChecked(False)
            self.checkBox_fm_lines.setChecked(False)
            self.groupBox_6.setEnabled(True)
            self.groupBox_2.setEnabled(False)
            self.checkBox_trend_direction.setChecked(True)
            self.checkBox_where_is_macd.setChecked(True)
            self.checkBox_macd_cross.setChecked(True)
            self.checkBox_macd_tendention.setChecked(True)
            self.checkBox_where_is_rsi.setChecked(True)
            self.checkBox_rsi_value_tendention.setChecked(True)
            self.checkBox_line.setChecked(True)
            self.label_trend_ratio_ansver.setEnabled(True)
            self.label_trend_ratio_question.setEnabled(True)

        if self.radioButton_filter_mod.isChecked():
            self.checkBox_trend_direction.setChecked(False)
            self.checkBox_where_is_macd.setChecked(False)
            self.checkBox_macd_cross.setChecked(False)
            self.checkBox_macd_tendention.setChecked(False)
            self.checkBox_where_is_rsi.setChecked(False)
            self.checkBox_rsi_value_tendention.setChecked(False)
            self.checkBox_line.setChecked(False)
            self.groupBox_2.setEnabled(True)
            self.groupBox_6.setEnabled(False)
            self.label_trend_ratio_ansver.setEnabled(False)
            self.label_trend_ratio_question.setEnabled(False)

            self.checkBox_fm_mtrend_ratio.setChecked(True)
            self.checkBox_fm_ema.setChecked(True)
            self.checkBox_fm_where_is_macd.setChecked(True)
            self.checkBox_fm_macd_cross.setChecked(True)
            self.checkBox_fm_macd_value_rising_or_faling.setChecked(True)
            self.checkBox_fm_where_is_rsi.setChecked(True)
            self.checkBox_fm_rsi_value_rising_or_faling.setChecked(True)
            self.checkBox_fm_lines.setChecked(True)

    def cycle_mod(self):
        tiker_name = []
        trend_ratio = []
        price = []
        today = []
        trend_direction = []
        where_macd = []
        macd_cross = []
        macd_tendention = []
        where_rsi = []
        rsi_tendention = []
        line = []
        cn = []
        fast = []
        slow = []
        signal = []
        total_result = []
        win_rate = []
        return_rate = []

        user_choise = self.comboBox_data_base.currentText()

        nasdaq_base = safe_read_csv(f'{CFG_FOLDER}nasdaq.csv', ['Symbol'])
        nyse_base = safe_read_csv(f'{CFG_FOLDER}nyse.csv', ['Symbol'])
        sp500 = safe_read_csv(f'{CFG_FOLDER}sp500.csv', ['Symbol'])
        crypto = safe_read_csv(f'{CFG_FOLDER}Crypto (OPT Sharp Ratio).csv', ['Symbol'])
        my_list = safe_read_csv(f'{CFG_FOLDER}company_list.csv', ['Symbol'])
        forex_base = safe_read_csv(f'{CFG_FOLDER}forex.csv', ['Symbol'])



        if user_choise == 'Forex':
            choise = forex_base

        elif user_choise == 'Nasdaq':
            choise = nasdaq_base

        elif user_choise == 'NYSE':
            choise = nyse_base

        elif user_choise == 'S&P 500':
            choise = sp500

        elif user_choise == 'My list':
            choise = my_list

        elif user_choise == 'Crypto':
            choise = crypto
        else:
            raise ValueError

        # company_list = ['AAPL', 'MSFT', 'GOOG', 'GOOGL', 'AMZN', 'TSLA', 'NVDA', 'META', 'PEP', 'GEN', 'ASML', 'COST',
        #                 'AVGO', 'AZN', 'CSCO', 'TMUS', 'TXN', 'ADBE', 'CMCSA', 'AMGN', 'HON', 'QCOM', 'NFLX', 'AMD',
        #                 'INTC',
        #                 'SBUX', 'SNY', 'INTU', 'ADP', 'GILD', 'ISRG', 'AMAT', 'PYPL', 'MDLZ', 'ADI', 'PDD', 'JD',
        #                 'VRTX', 'REGN',
        #                 'CHTR', 'BKNG', 'MRNA', 'CSX', 'FISV', 'MU', 'CME', 'LRCX', 'EQIX', 'ATVI', 'ABNB', 'PFE', 'KO',
        #                 'MRK',
        #                 'NVO', 'PEP', 'GEN', 'ASML', 'COST', 'ORCL', 'AVGO', 'TMO', 'BABA', 'AZN', 'SHEL', 'TM', 'MCD',
        #                 'CSCO',
        #                 'DHR', 'NVS', 'TMUS', 'ACN', 'ABT', 'WFC', 'DIS', 'LIN']

        # print(df_other_list['Symbol'][1])

        def cycle_func(data):
            if 'Win Rate' not in data.columns:
                print('Відсутня колонка Win Rate!')
                return

            total_size = len(data['Symbol'])

            for i in range(total_size):
                print('отримання данних', data['Symbol'][i])
                x = 100 * i / total_size
                x = round(x, 2)
                print(f'Виконано: {x} %')
                self.df = cached_download(self.download_cache, data['Symbol'][i], self.get_period, self.get_interval)
                if not len(self.df):
                    continue
                try:
                    fast_csv = (data['Fast'][i])
                    # fast_csv = 12
                    slow_csv = (data['Slow'][i])
                    # slow_csv = 26
                    signal_csv = (data['Signal'][i])
                    # signal_csv = 9

                    wr = (data['Win Rate'][i])
                    rr = (data['Return'][i])

                    print(data['Symbol'][i], 'ok')

                    # print(self.fast)
                    # print(self.slow)
                    # print(self.signal)
                    print('FAST', fast_csv)
                    print('SLOW', slow_csv)
                    print('SIGNAL', signal_csv)

                    macd_func = self.main_macd_func(fast_csv, slow_csv, signal_csv)
                    ema_func = self.main_ema_func()
                    rsi_func = self.main_rsi_func()
                    self.main_line_func()

                    today.append(str(date.today()))
                    tiker_name.append(data['Symbol'][i])
                    price.append(self.df['Close'].iloc[-1])
                    trend_direction.append(ema_func[0])
                    trend_ratio.append(self.trend_ratio)

                    where_macd.append(macd_func[0])
                    macd_cross.append(macd_func[1])
                    macd_tendention.append(macd_func[2])

                    rsi_tendention.append(rsi_func[1])
                    where_rsi.append(rsi_func[0])

                    line.append(self.label_lines_ansver.text())
                    cn.append(data['Symbol'][i])
                    fast.append(fast_csv)
                    slow.append(slow_csv)
                    signal.append(signal_csv)
                    win_rate.append(wr)
                    return_rate.append(rr)
                except:
                    print(f'Проблема при обробці тікеру {data["Symbol"][i]}')

        cycle_func(choise)
        try:
            os.remove(f'{CFG_FOLDER}all_value_mod.csv')
        except FileNotFoundError or PermissionError:
            pass

        for tk, tr, p, t, td, wm, mc, wt, wr, rt, l, cn, f, s, sg, win_r, ret_r in zip(tiker_name, trend_ratio, price, today, trend_direction,
                                                               where_macd,
                                                               macd_cross, macd_tendention, where_rsi, rsi_tendention,
                                                               line, cn, fast, slow, signal, win_rate, return_rate):
            temp = [tk, tr, p, t, td, wm, mc, wt, wr, rt, l, cn, f, s, sg, win_r, ret_r]
            total_result.append(temp)

        df = pd.DataFrame(total_result, columns=['Tiker_name', 'Trend ratio', 'Price', 'Today', 'Trend_direction',
                                                 'Where is MACD', 'MACD Cross', 'MACD Tendention',
                                                 'Where id RSI', 'RSI Tendention', 'Line', 'Company name', 'Fast',
                                                 'Slow', 'Signal', 'Win Rate', 'Return'])

        df.to_csv(f'{CFG_FOLDER}all_value_mod.csv', index=False)
        self.textBrowser_all_info.append(f'Information has been updated!')

    def filter_mod(self):

        main_ema_cd_dictionary = {'Up': 'Buy', 'Down': 'Sell'}
        where_macd_cb_dictionary = {'MACD overbought': 'Sell', 'MACD oversold': 'Buy'}
        macd_cross_cb_dictionary = {'Cross up': 'Buy', 'Cross down': 'Sell'}
        macd_tendention_cb_dictionary = {'MACD value falling': 'Sell', 'MACD value rissing': 'Buy'}
        where_rsi_cb_dictionary = {'RSI overbought': 'Sell', 'RSI oversold': 'Buy'}
        rsi_tendention_cb_dictionary = {'Value RSI falling': 'Sell', 'Value RSI rising': 'Buy'}

        tiker_name = []
        price = []
        trend_direction = []
        where_macd = []
        macd_cross = []
        macd_tendention = []
        where_rsi = []
        rsi_tendention = []
        line = []
        today = []
        comp_name = []
        trend_ratio = []
        total_result = []

        user_choise = self.comboBox_data_base.currentText()

        nasdaq_base = safe_read_csv(f'{CFG_FOLDER}nasdaq.csv', ['Symbol'])
        nyse_base = safe_read_csv(f'{CFG_FOLDER}nyse.csv', ['Symbol'])
        sp500 = safe_read_csv(f'{CFG_FOLDER}sp500.csv', ['Symbol'])
        crypto = safe_read_csv(f'{CFG_FOLDER}Crypto (OPT Sharp Ratio).csv', ['Symbol'])

        my_list = safe_read_csv(f'{CFG_FOLDER}company_list.csv', ['Symbol'])

        if user_choise == 'Nasdaq':
            choise = nasdaq_base
        elif user_choise == 'NYSE':
            choise = nyse_base
        elif user_choise == 'S&P 500':
            choise = sp500
        elif user_choise == 'My list':
            choise = my_list
        elif user_choise == 'Crypto':
            choise = crypto
        else:
            raise ValueError

        def filter_func(data):
            for i in range(len(data['Symbol'])):
                print(f'отримання данних', data['Symbol'][i])
                self.df = cached_download(self.download_cache, data['Symbol'][i], self.get_period, self.get_interval)
                if not len(self.df):
                    continue
                try:
                    test = self.df['Close'].iloc[-1] * 2
                    print(test / 2)
                    print(data['Symbol'][i], 'ok')
                    print('************ ', data['Symbol'][i], 'Period: ', self.get_period, 'Interval: ',
                          self.get_interval,
                          '************')
                    self.main_ema_func()
                    self.main_macd_func(self.fast, self.slow, self.signal)
                    self.main_rsi_func()
                    self.main_line_func()
                    det_errors = 0

                    if self.fm_if_use_trend_ratio == 'True':
                        if self.trend_ratio > self.spinBox_trend_ratio.value():
                            det_errors += 1

                    if self.fm_if_use_ema == 'True':
                        if main_ema_cd_dictionary[self.comboBox_fm_ema_signal.currentText()] != self.main_signal_ema[0]:
                            det_errors += 1

                    if self.fm_if_use_where_is_macd == 'True':
                        if where_macd_cb_dictionary[self.comboBox_fm_where_is_macd.currentText()] \
                                != self.main_signal_macd[0]:
                            det_errors += 2

                    if self.fm_if_use_macd_cross == 'True':
                        if macd_cross_cb_dictionary[self.comboBox_fm_macd_cross.currentText()] != \
                                self.main_signal_macd[1]:
                            det_errors += 4

                    if self.fm_if_use_macd_tendention == 'True':
                        if macd_tendention_cb_dictionary[self.comboBox_fm_macd_tendention.currentText()] != \
                                self.main_signal_macd[2]:
                            det_errors += 8

                    if self.fm_if_use_where_is_rsi == 'True':
                        if where_rsi_cb_dictionary[self.comboBox_fm_where_is_rsi.currentText()] != \
                                self.main_signal_rsi[0]:
                            det_errors += 16

                    if self.fm_if_use_rsi_tendention == 'True':
                        if rsi_tendention_cb_dictionary[self.comboBox_fm_rsi_tendention.currentText()] != \
                                self.main_signal_rsi[1]:
                            det_errors += 32

                    if self.fm_if_use_lines == 'True':
                        if self.comboBox_fm_lines.currentText() != self.fm_line_special[0]:
                            det_errors += 64

                    if det_errors == 0:
                        print(data['Symbol'][i], 'TRUE за всіми критеріями!')
                        tiker_name.append(data['Symbol'][i])
                        price.append(self.df['Close'].iloc[-1])
                        today.append(str(date.today()))
                        comp_name.append(data['Company_Name'][i])

                        if self.fm_if_use_trend_ratio == 'True':
                            trend_ratio.append(self.trend_ratio)
                        else:
                            trend_ratio.append('False')

                        if self.fm_if_use_ema == 'True':
                            trend_direction.append(self.comboBox_fm_ema_signal.currentText())
                        else:
                            trend_direction.append('False')
                        if self.fm_if_use_where_is_macd == 'True':
                            where_macd.append(self.comboBox_fm_where_is_macd.currentText())
                        else:
                            where_macd.append('False')
                        if self.fm_if_use_macd_cross == 'True':
                            macd_cross.append(self.comboBox_fm_macd_cross.currentText())
                        else:
                            macd_cross.append('False')
                        if self.fm_if_use_macd_tendention == 'True':
                            macd_tendention.append(self.comboBox_fm_macd_tendention.currentText())
                        else:
                            macd_tendention.append('False')
                        if self.fm_if_use_where_is_rsi == 'True':
                            where_rsi.append(self.comboBox_fm_where_is_rsi.currentText())
                        else:
                            where_rsi.append('False')
                        if self.fm_if_use_rsi_tendention == 'True':
                            rsi_tendention.append(self.comboBox_fm_rsi_tendention.currentText())
                        else:
                            rsi_tendention.append('False')
                        if self.fm_if_use_lines == 'True':
                            line.append(self.comboBox_fm_lines.currentText())
                        else:
                            line.append('False')

                    # print(price)
                    else:
                        print(f'не підійшли критерії {det_errors}', base[i]["Symbol"])
                except:
                    continue

        filter_func(choise)

        try:
            os.remove(f'{CFG_FOLDER}filter_mod.csv')
        except FileNotFoundError:
            pass

        for tk, tr, p, t, td, wm, mc, wt, wr, rt, l, kn in zip(tiker_name, trend_ratio, price, today, trend_direction,
                                                               where_macd,
                                                               macd_cross, macd_tendention, where_rsi, rsi_tendention,
                                                               line, comp_name):
            temp = [tk, tr, p, t, td, wm, mc, wt, wr, rt, l, kn]
            total_result.append(temp)

        df = pd.DataFrame(total_result, columns=['Tiker_name', 'Trend ratio', 'Price', 'Today', 'Trend_direction',
                                                 'Where is MACD', 'MACD Cross', 'MACD Tendention',
                                                 'Where id RSI', 'RSI Tendention', 'Line', 'Company_name'])
        df.to_csv(f'{CFG_FOLDER}filter_mod.csv', index=False)
        self.textBrowser_all_info.append(f'Information has been updated!')

    def call_cycle_or_filter_func(self):
        if self.radioButton_filter_mod.isChecked():
            self.filter_mod()
        else:
            self.cycle_mod()

    def fm_if_you_use_func(self):

        if self.checkBox_fm_mtrend_ratio.isChecked():
            self.fm_if_use_trend_ratio = 'True'
            self.spinBox_trend_ratio.setEnabled(True)
        else:
            self.fm_if_use_trend_ratio = 'False'
            self.spinBox_trend_ratio.setEnabled(False)

        if self.checkBox_fm_ema.isChecked():
            self.fm_if_use_ema = 'True'
            self.comboBox_fm_ema_signal.setEnabled(True)
        else:
            self.fm_if_use_ema = 'False'
            self.comboBox_fm_ema_signal.setEnabled(False)

        if self.checkBox_fm_where_is_macd.isChecked():
            self.fm_if_use_where_is_macd = 'True'
            self.comboBox_fm_where_is_macd.setEnabled(True)
        else:
            self.fm_if_use_where_is_macd = 'False'
            self.comboBox_fm_where_is_macd.setEnabled(False)

        if self.checkBox_fm_macd_cross.isChecked():
            self.fm_if_use_macd_cross = 'True'
            self.comboBox_fm_macd_cross.setEnabled(True)
        else:
            self.fm_if_use_macd_cross = 'False'
            self.comboBox_fm_macd_cross.setEnabled(False)

        if self.checkBox_fm_macd_value_rising_or_faling.isChecked():
            self.fm_if_use_macd_tendention = 'True'
            self.comboBox_fm_macd_tendention.setEnabled(True)
        else:
            self.fm_if_use_macd_tendention = 'False'
            self.comboBox_fm_macd_tendention.setEnabled(False)

        if self.checkBox_fm_where_is_rsi.isChecked():
            self.fm_if_use_where_is_rsi = 'True'
            self.comboBox_fm_where_is_rsi.setEnabled(True)
        else:
            self.fm_if_use_where_is_rsi = 'False'
            self.comboBox_fm_where_is_rsi.setEnabled(False)

        if self.checkBox_fm_rsi_value_rising_or_faling.isChecked():
            self.fm_if_use_rsi_tendention = 'True'
            self.comboBox_fm_rsi_tendention.setEnabled(True)
        else:
            self.fm_if_use_rsi_tendention = 'False'
            self.comboBox_fm_rsi_tendention.setEnabled(False)

        if self.checkBox_fm_lines.isChecked():
            self.fm_if_use_lines = 'True'
            self.comboBox_fm_lines.setEnabled(True)
        else:
            self.fm_if_use_lines = 'False'
            self.comboBox_fm_lines.setEnabled(False)

    def open_settings_window(self):
        self.wnd_open_settings()

    def get_company_name_text(self):
        self.company_name = self.comboBox_favorite_company.currentText()
        print(self.company_name)
        return self.company_name

    #    Змінні
    def get_input_setting(self, force_refresh=False):

        self.company_name = self.comboBox_favorite_company.currentText()

        self.get_period = str(self.spinBox_period.value()) + self.comboBox_period.currentText()
        self.get_interval = self.comboBox_interval.currentText()

        # Вибір ціни для верхньої лінії
        self.price_choise_text_top = self.line_settings['Resistance price']
        self.price_choise_value_top = price_choise(self.price_choise_text_top)
        # Вибір ціни для нижньої лінії
        self.price_choise_text_bottom = self.line_settings['Support price']
        self.price_choise_value_bottom = price_choise(self.price_choise_text_bottom)

        self.overbought = self.rsi_settings['Overbought']
        self.oversold = self.rsi_settings['Oversold']
        self.period_rsi = self.rsi_settings['Period']

        self.proof_period_before_macd = self.macd_settings['Range to last crossing']
        self.when_macd_cross = self.macd_settings['When MACD cross']
        self.size = self.macd_settings['Proof period MACD']

        self.slow = self.macd_settings['1EMA']
        self.fast = self.macd_settings['2EMA']
        self.signal = self.macd_settings['Signal line']

        self.near_line = self.line_settings['Range between']
        self.proof_period_line = self.line_settings['Proof period']
        self.top_line_candles = self.line_settings['Resistance candles']
        self.bot_line_candles = self.line_settings['Support candles']
        normalized_period, normalized_interval = _normalize_period_interval(self.get_period, self.get_interval)
        if normalized_period != self.get_period or normalized_interval != self.get_interval:
            self.textBrowser_all_info.append(
                f'Adjusted request window to {normalized_period}/{normalized_interval} (Yahoo limit).'
            )
            self.get_period = normalized_period
            self.get_interval = normalized_interval

        cache_age = 0 if force_refresh else 300
        self.df = cached_download(self.download_cache, self.company_name, self.get_period, self.get_interval, max_age_s=cache_age)

    def rmax(self):
        return self.relative_max_func(self.top_line_candles, self.price_choise_value_top)

    def rmin(self):
        return self.relative_min_func(self.bot_line_candles, self.price_choise_value_bottom)

    def show_log_text(self):
        print('Changes saved TEST')
        self.textBrowser_all_info.append('test')

    def add_to_list(self):
        tiker_name_input = self.lineEdit_ticker_name.text()
        error_add = 'The item {} already exists'.format(tiker_name_input)
        success_add = 'The item {} is added'.format(tiker_name_input)
        if tiker_name_input in self.config.favorite_company_list:
            self.textBrowser_all_info.append(error_add)
        else:
            self.textBrowser_all_info.append(success_add)
            self.comboBox_favorite_company.addItem(tiker_name_input)
            self.config.favorite_company_list.append(tiker_name_input)
            self.config.update()

    def del_from_file(self):
        selected_items = self.comboBox_favorite_company.currentText()
        error_del = 'List is empty'
        success_del = 'The item {} is deleted'.format(selected_items)
        index_item = self.comboBox_favorite_company.findText(self.comboBox_favorite_company.currentText())
        if len(self.config.favorite_company_list) <= 0:
            self.textBrowser_all_info.append(error_del)
        else:
            self.textBrowser_all_info.append(success_del)
            self.comboBox_favorite_company.removeItem(index_item)
            self.config.favorite_company_list.pop(index_item)
            self.config.update()

    def relative_max_func(self, size, price_choise_v):

        def get_price_list():
            max_list = list()
            list_size = len(self.df.index)
            for i_max in range(list_size):
                max_list.append(self.df.values[i_max][price_choise_v])
            return max_list

        amax = []
        data = get_price_list()
        #  Функція для отримання відносних макс
        for i in range(len(data)):
            if size <= i < len(data) - size:
                check_status = True
                for step in range(1, size + 1):
                    if data[i] <= data[i + step] or data[i] <= data[i - step]:
                        check_status = False
                        break
                if check_status:
                    amax.append((i, data[i]))
        return amax

    # Функція пошуку відносних мінімумів

    def relative_min_func(self, size, price_choise_value):

        def get_price_list():
            max_list = list()
            list_size = len(self.df.index)
            for i_min in range(list_size):
                max_list.append(self.df.values[i_min][price_choise_value])
            return max_list

        amin = []
        data = get_price_list()
        #  Функція для отримання відносних макс
        for i in range(len(data)):
            if size <= i < len(data) - size:
                check_status = True
                for step in range(1, size + 1):
                    if data[i] >= data[i + step] or data[i] >= data[i - step]:
                        check_status = False
                        break
                if check_status:
                    amin.append((i, data[i]))
        return amin

    # def ichimoku_cloud(self, data_prices ,period_perevorot, period_standart, period_verh_line_2):
    #
    #     perevorot = (max(data_prices.Close[-period_perevorot:])) - (min(data_prices.Close[-period_perevorot:])) / 2
    #
    #     standart = (max(data_prices.Close[-period_standart:])) - min(data_prices.Close[-period_standart:])
    #     late_line = data_prices.Close[-1]
    #     Запізнююча лінія наноситься на графік на 26 періодів назад
        # verh_line = perevorot + standart / 2
        # Верхня ліня наноситься на графік на 26 періодів вперед
        # verh_line_2 = (max(data_prices.Close[-period_verh_line_2:])) - (min(data_prices.Close[-period_verh_line_2:])) / 2
        # Верхня лінія 2 наноситься на 26 періодів веред
        # plot price and volume
        # print(df.Close[-period_perevorot:])
        # return perevorot, standart, late_line, verh_line, verh_line_2

    # Функція додавання лінії на графік
    def show_graf(self):
        if self.df is None or self.df.empty:
            self.textBrowser_all_info.append('No data to draw graph.')
            return

        one_ema = self.fast
        two_ema = self.slow
        signal_line = self.signal

        temp_test = 1
        rows = 1
        if self.graph_indicator_settings['MACD']:
            rows += 1
        if self.graph_indicator_settings['RSI']:
            rows += 1

        axes = fplt.create_plot(self.company_name, rows=rows)
        if not isinstance(axes, (tuple, list)):
            axes = (axes,)

        if rows == 1:
            ax = axes[0]
            ax2 = ax
            axv = ax
        elif rows == 2:
            ax, ax2 = axes[0], axes[1]
            axv = ax2
        else:
            ax, ax2, axv = axes[0], axes[1], axes[2]

        macd = self.df['Close'].ewm(span=one_ema).mean() - self.df['Close'].ewm(span=two_ema).mean()
        self.ema200 = self.df['Close'].ewm(span=200).mean()
        signal = macd.ewm(span=signal_line).mean()
        self.df['macd_diff'] = macd - signal

        fplt.candle_bull_body_color = fplt.volume_bull_body_color = '#fff'
        fplt.candlestick_ochl(self.df[['Open', 'Close', 'High', 'Low']], ax=ax)
        axo = ax.overlay()
        fplt.volume_ocv(self.df[['Open', 'Close', 'Volume']], ax=axo)
        fplt.plot(self.df['Volume'].ewm(span=24).mean(), ax=axo, color=1)

        if self.graph_indicator_settings['EMA 20']:
            fplt.plot(self.df['Close'].ewm(span=20).mean(), ax=ax, legend='EMA 20', color='#f59e0b')
        if self.graph_indicator_settings['EMA 50']:
            fplt.plot(self.df['Close'].ewm(span=50).mean(), ax=ax, legend='EMA 50', color='#22c55e')
        if self.graph_indicator_settings['SMA 20']:
            fplt.plot(self.df['Close'].rolling(20).mean(), ax=ax, legend='SMA 20', color='#38bdf8')
        if self.graph_indicator_settings['SMA 50']:
            fplt.plot(self.df['Close'].rolling(50).mean(), ax=ax, legend='SMA 50', color='#a78bfa')
        if self.graph_indicator_settings['Bollinger Bands']:
            sma20 = self.df['Close'].rolling(20).mean()
            std20 = self.df['Close'].rolling(20).std()
            fplt.plot(sma20 + 2 * std20, ax=ax, legend='BB Upper', color='#94a3b8')
            fplt.plot(sma20 - 2 * std20, ax=ax, legend='BB Lower', color='#94a3b8')
        if self.graph_indicator_settings['VWAP'] and 'Volume' in self.df.columns:
            typical = (self.df['High'] + self.df['Low'] + self.df['Close']) / 3
            vwap = (typical * self.df['Volume']).cumsum() / self.df['Volume'].replace(0, np.nan).cumsum()
            fplt.plot(vwap, ax=ax, legend='VWAP', color='#e11d48')

        if self.graph_indicator_settings['MACD']:
            fplt.volume_ocv(self.df[['Open', 'Close', 'macd_diff']], ax=ax2, colorfunc=fplt.strength_colorfilter)
            fplt.plot(macd, ax=ax2, legend='MACD')
            fplt.plot(signal, ax=ax2, legend='Signal')

        # fplt.plot(self.ichimoku_cloud(self.df,9,26,52), ax=ax, color='red')
        diff = self.df['Close'].diff().values
        gains = diff
        losses = -diff
        with np.errstate(invalid='ignore'):
            gains[(gains < 0) | np.isnan(gains)] = 0.0
            losses[(losses <= 0) | np.isnan(losses)] = 1e-10  # we don't want divide by zero/NaN
        n = self.period_rsi
        m = (n - 1) / n
        ni = 1 / n
        g = gains[n] = np.nanmean(gains[:n])
        l_data = losses[n] = np.nanmean(losses[:n])
        gains[:n] = losses[:n] = np.nan
        for i, v in enumerate(gains[n:], n):
            g = gains[i] = ni * v + m * g
        for i, v in enumerate(losses[n:], n):
            l_data = losses[i] = ni * v + m * l_data
        rs = gains / losses
        self.df['rsi'] = 100 - (100 / (1 + rs))
        if self.graph_indicator_settings['RSI']:
            self.df['rsi'].plot(ax=axv, legend='RSI')
            fplt.set_y_range(10, 100, ax=axv)
            fplt.add_horizontal_band(30, 70, ax=axv)
        # if self.trend_line_use:
        if self.top_trend_line_use:
            def get_y_coord_max(a, b, x):
                m_data = (a[1] - b[1]) / (a[0] - b[0])
                y = m_data * (x - a[0]) + a[1]
                return y

            def get_max_y_coord(values):
                max_coords = (0, 0)
                for value in values:
                    if value[1] > max_coords[1]:
                        max_coords = value
                return max_coords

            rmax_points = self.rmax()
            if len(rmax_points) >= 2:
                self.top_line_start = (rmax_points[0][0], rmax_points[0][1])
                self.top_line_end = get_max_y_coord(rmax_points[1:])
                x_top = len(self.df.values)
                y_top = get_y_coord_max(self.top_line_start, self.top_line_end, x_top)
                self.top_new_line_end = (x_top, y_top)
                fplt.add_line(self.top_line_start, self.top_new_line_end)
            # print('top start', self.top_line_start)
            # print('top new end', self.top_new_line_end)
            # fplt.add_line(top_line_end, (top_line_end[0], top_line_end[1]+10))
            # print(f'Координати верхньої лінії Start{top_line_start}, End{top_line_end}')

        if temp_test == 1:
            def get_y_coord_min(a, b, x):
                m_point = (a[1] - b[1]) / (a[0] - b[0])
                y = m_point * (x - a[0]) + a[1]
                return y

            def get_min_y_coord(values):
                min_coords = (0, 0)
                for value in values:
                    if value[1] > min_coords[1]:
                        min_coords = value
                return min_coords

            rmin_points = self.rmin()
            if len(rmin_points) >= 2:
                self.bottom_line_start = (rmin_points[0][0], rmin_points[0][1])
                self.bottom_line_end = get_min_y_coord(rmin_points[1:])
                x_bottom = len(self.df.values)
                y_bottom = get_y_coord_min(self.bottom_line_start, self.bottom_line_end, x_bottom)
                self.bottom_new_line_end = (x_bottom, y_bottom)
                fplt.add_line(self.bottom_line_start, self.bottom_new_line_end)

    # Функція повертає df_test

    # Функція рахує кооридинати без показу графіку

    def lines(self):
        # top
        def get_y_coord_max(a, b, x):
            m_data = (a[1] - b[1]) / (a[0] - b[0])
            y = m_data * (x - a[0]) + a[1]
            return y

        def get_max_y_coord(values):
            max_coords = (0, 0)
            for value in values:
                if value[1] > max_coords[1]:
                    max_coords = value
            return max_coords

        self.top_line_start = (self.rmax()[0][0], self.rmax()[0][1])
        self.top_line_end = get_max_y_coord(self.rmax()[1:])
        x_top = len(self.df.values)
        y_top = get_y_coord_max(self.top_line_start, self.top_line_end, x_top)
        self.top_new_line_end = (x_top, y_top)
        # Bottom
        temp_test = 1
        if temp_test == 1:
            def get_y_coord_min(a, b, x):
                m_point = (a[1] - b[1]) / (a[0] - b[0])
                y = m_point * (x - a[0]) + a[1]
                return y

            def get_min_y_coord(values):
                min_coords = (0, 0)
                for value in values:
                    if value[1] > min_coords[1]:
                        min_coords = value
                return min_coords

            self.bottom_line_start = (self.rmin()[0][0], self.rmin()[0][1])
            self.bottom_line_end = get_min_y_coord(self.rmin()[1:])
            x_bottom = len(self.df.values)
            y_bottom = get_y_coord_min(self.bottom_line_start, self.bottom_line_end, x_bottom)
            self.bottom_new_line_end = (x_bottom, y_bottom)

        # print('Top start', self.top_line_start)
        # print('Top end', self.top_new_line_end)
        # print('bot start', self.bottom_line_start)
        # print('bot end', self.bottom_new_line_end)

    def main_macd_func(self, fast, slow, signal):
        self.label_macd_cross_ansver.setText('Neutral')
        self.label_macd_tendetion_ansver.setText('Neutral')
        self.label_where_macd_ansver.setText('Neutral')

        # one_ema = self.macd_settings['1EMA']
        # two_ema = self.macd_settings['2EMA']
        # signal_line = self.macd_settings['Signal line']
        # print(fast)
        # print(slow)
        # print(signal)

        if self.df is None or self.df.empty:
            self.main_signal_macd = ['Neutral', 'Neutral', 'Neutral']
            return self.main_signal_macd

        macd = self.df['Close'].ewm(span=fast).mean() - self.df['Close'].ewm(span=slow).mean()
        signal = macd.ewm(span=signal).mean()
        self.df['macd_diff'] = macd - signal
        macd_list = list()
        macd_value = []
        list_size = len(self.df['macd_diff'].index)
        # Отримання значень MACD у вигляді списку
        # print(self.quick_ema)
        # print(self.slow_ema)
        # print(self.signal_line)

        for i in range(list_size):
            macd_list.append((i, self.df['macd_diff'].values[i]))
        for i in macd_list:
            macd_value.append(i[1])

        value = macd_value

        size = self.size
        proof_macd_period_before = self.proof_period_before_macd
        when_macd_cross = self.when_macd_cross

        macd_signal_list = []

        find_plus_index_v = find_plus_index(value, size)
        find_minus_index_v = find_minus_index(value, size)

        if not find_plus_index_v or not find_minus_index_v:
            self.main_signal_macd = ['Neutral', 'Neutral', 'Neutral']
            return self.main_signal_macd

        if_value_after_is_negative_v = if_value_after_is_negative(value, find_plus_index_v)
        if_value_before_is_positive_v = if_value_before_is_positive(value, find_plus_index_v, proof_macd_period_before)
        if_value_after_is_positive_v = if_value_after_is_positive(value, find_minus_index_v)
        if_value_before_is_negative_v = if_value_before_is_negative(value, find_minus_index_v, proof_macd_period_before)
        diff_plus = len(value) - find_plus_index_v[-1]
        diff_minus = len(value) - find_minus_index_v[-1]

        #     tendention

        # where is macd

        def where_is_macd():

            average = (macd.iloc[-1] + signal.iloc[-1]) / 2

            average_min = (min(macd) + min(signal)) / 2
            average_max = (max(macd) + max(macd)) / 2

            procent_negativ = self.oversold * average_min / 100
            procent_positiv = self.overbought * average_max / 100

            if average > procent_positiv:
                if self.if_use_where_is_macd == 'True':
                    self.label_where_macd_ansver.setText('MACD overbought')
                    macd_signal_list.append('Sell')
                if self.fm_if_use_where_is_macd == 'True':
                    macd_signal_list.append('Sell')
            else:
                if average < procent_negativ:
                    if self.if_use_where_is_macd == 'True':
                        self.label_where_macd_ansver.setText('MACD oversold')
                        macd_signal_list.append('Buy')
                    if self.fm_if_use_where_is_macd == 'True':
                        macd_signal_list.append('Buy')
                else:
                    macd_signal_list.append('Neutral')

        def macd_cross():
            if find_plus_index_v[-1] < find_minus_index_v[-1]:
                if if_value_before_is_negative_v and if_value_after_is_positive_v and diff_minus <= when_macd_cross:
                    if self.if_use_macd_cross == 'True':
                        self.label_macd_cross_ansver.setText('Cross up')
                        macd_signal_list.append('Buy')
                    if self.fm_if_use_macd_cross == 'True':
                        macd_signal_list.append('Buy')
                else:
                    macd_signal_list.append('Neutral')

            if find_plus_index_v[-1] > find_minus_index_v[-1]:
                if if_value_before_is_positive_v and if_value_after_is_negative_v and diff_plus <= when_macd_cross:
                    if self.if_use_macd_cross == 'True':
                        self.label_macd_cross_ansver.setText('Cross down')
                        macd_signal_list.append('Sell')
                    if self.fm_if_use_macd_cross == 'True':
                        macd_signal_list.append('Sell')
                else:
                    macd_signal_list.append('Neutral')

        def macd_tendention():
            if tendetion_split(value)[-1][0] > tendetion_split(value)[-1][-1]:
                if self.if_use_macd_tendention == 'True':
                    self.label_macd_tendetion_ansver.setText('MACD value falling')
                    macd_signal_list.append('Sell')
                if self.fm_if_use_macd_tendention == 'True':
                    macd_signal_list.append('Sell')
            else:
                if self.if_use_macd_tendention == 'True':
                    self.label_macd_tendetion_ansver.setText('MACD value rissing')
                    macd_signal_list.append('Buy')
                if self.fm_if_use_macd_tendention == 'True':
                    macd_signal_list.append('Buy')

        if self.if_use_where_is_macd == 'True':
            where_is_macd()
        else:
            if self.fm_if_use_where_is_macd == 'True':
                where_is_macd()
            else:
                macd_signal_list.append('Neutral')

        if self.if_use_macd_cross == 'True':
            macd_cross()
        else:
            if self.fm_if_use_macd_cross == 'True':
                macd_cross()
            else:
                macd_signal_list.append('Neutral')

        if self.if_use_macd_tendention == 'True':
            macd_tendention()
        else:
            if self.fm_if_use_macd_tendention == 'True':
                macd_tendention()
            else:
                macd_signal_list.append('Neutral')

        #        Передача сигналу в Main MACD Signal
        self.main_signal_macd = macd_signal_list
        return macd_signal_list

    def check_rsi(self):
        diff = self.df['Close'].diff().values
        gains = diff
        losses = -diff
        with np.errstate(invalid='ignore'):
            gains[(gains < 0) | np.isnan(gains)] = 0.0
            losses[(losses <= 0) | np.isnan(losses)] = 1e-10  # we don't want divide by zero/NaN
        n = self.period_rsi
        m = (n - 1) / n
        ni = 1 / n
        g = gains[n] = np.nanmean(gains[:n])
        l_number = losses[n] = np.nanmean(losses[:n])
        gains[:n] = losses[:n] = np.nan
        for i, v in enumerate(gains[n:], n):
            g = gains[i] = ni * v + m * g
        for i, v in enumerate(losses[n:], n):
            l_number = losses[i] = ni * v + m * l_number
        rs = gains / losses
        rsi = (100 - (100 / (1 + rs[-1])))
        list_rsi = (100 - (100 / (1 + rs[-5:])))
        return rsi, list_rsi

    def main_rsi_func(self):
        # reset label text
        signal_list_rsi = []
        self.main_signal_rsi = signal_list_rsi

        self.label_rsi_tendetion_ansver.setText('Neutral')
        self.label_where_rsi_ansver.setText('Neutral')

        points = self.check_rsi()[1]

        # Check of values
        def where_rsi_func():
            if self.check_rsi()[0] > self.overbought:
                if self.if_use_where_is_rsi == 'True':
                    self.label_where_rsi_ansver.setText('RSI overbought')
                    signal_list_rsi.append('Sell')
                if self.fm_if_use_where_is_rsi == 'True':
                    signal_list_rsi.append('Sell')
                return 'Sell'
            else:
                if self.check_rsi()[0] < self.oversold:
                    # print(self.oversold)
                    if self.if_use_where_is_rsi == 'True':
                        self.label_where_rsi_ansver.setText('RSI oversold')
                        signal_list_rsi.append('Buy')
                    if self.fm_if_use_where_is_rsi == 'True':
                        signal_list_rsi.append('Buy')
                    return 'Buy'
                else:
                    signal_list_rsi.append('Neutral')

        def rsi_tendention_func():
            if tendetion_split(points)[-1][0] > tendetion_split(points)[-1][-1]:
                if self.if_use_rsi_tendention == 'True':
                    self.label_rsi_tendetion_ansver.setText('Value RSI falling')
                    signal_list_rsi.append('Sell')
                if self.fm_if_use_rsi_tendention == 'True':
                    signal_list_rsi.append('Sell')
                return 'Sell'
            else:
                if self.if_use_rsi_tendention == 'True':
                    self.label_rsi_tendetion_ansver.setText('Value RSI rising')
                    signal_list_rsi.append('Buy')
                if self.fm_if_use_rsi_tendention == 'True':
                    signal_list_rsi.append('Buy')
                return 'Buy'

        if self.if_use_where_is_rsi == 'True':
            where_rsi_func()
        else:
            if self.fm_if_use_where_is_rsi == 'True':
                where_rsi_func()
            else:
                signal_list_rsi.append('Neutral')

        if self.if_use_rsi_tendention == 'True':
            rsi_tendention_func()
        else:
            if self.fm_if_use_rsi_tendention == 'True':
                rsi_tendention_func()
            else:
                signal_list_rsi.append('Neutral')

        # print(self.overbought)
        # print(self.check_rsi()[0])
        # print(self.oversold)
        # print(self.main_signal_rsi)
        # Запис списку, щоб потім можна було з ним працювати поза функцією

        self.main_signal_rsi = signal_list_rsi

        return signal_list_rsi

    def main_line_func(self):

        self.lines()
        y_price_list = []
        x_date_list = []
        top_line_diff = []
        bottom_line_diff = []
        self.y_price_list = []
        self.top_line_y = []
        self.bot_line_y = []

        self.label_lines_ansver.setText('Neutral')
        if self.top_line_start is None or self.bottom_line_start is None:
            self.main_signal_lines = ['Neutral']
            return self.main_signal_lines
        proof_period = self.line_settings['Proof period']
        near_line_value = self.line_settings['Range between']

        def find_y_coords(x_find):

            t_data = (self.top_line_start[1] - self.top_line_end[1]) / (self.top_line_start[0] - self.top_line_end[0])
            b_data = (self.bottom_line_start[1] - self.bottom_line_end[1]) / (
                    self.bottom_line_start[0] - self.bottom_line_end[0])
            top_y = t_data * (x_find - self.top_line_start[0]) + self.top_line_start[1]
            bot_y = b_data * (x_find - self.bottom_line_start[0]) + self.bottom_line_start[1]
            return top_y, bot_y

        # Отримання списків з цінами (y координати) та порядковим номером (x координати)
        for i in range(10):
            if i == 0:
                continue
            value = len(self.df['Close'])
            x_date_list.append((value + 1) - i)
            y_price_list.append(self.df['Close'].iloc[-i])

        y_price_list.reverse()
        x_date_list.reverse()

        self.y_price_list = y_price_list

        # Отримання списків з різницями між ціною та лініями
        for x, r in zip(x_date_list, range(len(x_date_list))):
            top_line_diff.append(find_y_coords(x)[0] - y_price_list[r])
            self.top_line_y.append(find_y_coords(x)[0])
            # print('TOP: Координати лінії ', find_y_coords(x)[0], "Координати ціни ", y_price_list[r], 'Різниця ',
            #       find_y_coords(x)[0] - y_price_list[r])
            bottom_line_diff.append(find_y_coords(x)[1] - y_price_list[r])
            self.bot_line_y.append(find_y_coords(x)[1])
            # print('BOT: Координати лінії ', find_y_coords(x)[1], "Координати ціни ", y_price_list[r], 'Різниця ',
            #       find_y_coords(x)[1] - y_price_list[r])

        if self.if_use_lines == 'True':
            self.price_near_line(top_line_diff, bottom_line_diff, proof_period, near_line_value)

        else:
            self.main_signal_lines = []

        if self.fm_if_use_lines == 'True':
            self.price_near_line(top_line_diff, bottom_line_diff, proof_period, near_line_value)

        return self.main_signal_lines

    def price_near_line(self, top_line_diff, bottom_line_diff, proof, near_value):

        result_top = False
        result_bot = False

        lines_signal_list = []
        self.textBrowser_all_info.setText('_Hello trader__')

        all_value_top = tendetion_split(top_line_diff)
        value_for_rebound_split_top = all_value_top[-2:]
        value_for_fake_rebound_split_top = all_value_top[-2:]

        rebound_tendention_recognize_top = tendention_recognize(value_for_rebound_split_top)
        fake_rebount_tendention_recognize_top = tendention_recognize(value_for_fake_rebound_split_top)

        all_value_bottom = tendetion_split(bottom_line_diff)

        value_for_rebound_split_bottom = all_value_bottom[-2:]
        value_for_fake_rebound_split_bottom = all_value_bottom[-2:]

        rebound_tendention_recognize_bottom = tendention_recognize(value_for_rebound_split_bottom)
        fake_rebount_tendention_recognize_bottom = tendention_recognize(value_for_fake_rebound_split_top)

        top_y = self.top_new_line_end[1]
        bot_y = self.bottom_new_line_end[1]
        price_y = self.df['Close'].iloc[-1]
        where_price = None

        price = tendetion_split(self.y_price_list)[-2:]
        price_value = price[-1][0]
        index_price = (self.y_price_list.index(price_value))
        procent_top = (self.top_line_y[index_price] * near_value / 100)
        top_value = self.top_line_y[index_price] - procent_top
        procent_bot = self.bot_line_y[index_price] * near_value / 100
        bot_value = self.bot_line_y[index_price] + procent_bot

        if price_value > top_value:
            result_top = True

        if price_value < bot_value:
            result_bot = True

        if top_y > price_y > bot_y:
            self.textBrowser_all_info.append(f'Ціна в торговому діапазоні {self.company_name}')
            if self.if_use_lines == 'True':
                self.label_lines_ansver.setText('The price is in the corridor')
                where_price = 'Midle'
            if self.fm_if_use_lines == 'True':
                self.fm_line_special = ['The price is in the corridor']
                where_price = 'Midle'

        if price_y > top_y:
            self.textBrowser_all_info.append(f'Ціна над лінією опору {self.company_name}')
            if self.if_use_lines == 'True':
                self.label_lines_ansver.setText('The price is above the resistance line')
                where_price = 'Up'
            if self.fm_line_special == 'True':
                self.fm_line_special = ['The price is above the resistance line']
                where_price = 'Up'

        if price_y < bot_y:
            if self.if_use_lines == 'True':
                self.label_lines_ansver.setText('The price is below the support line')
                where_price = 'Down'
            if self.fm_if_use_lines == 'True':
                self.fm_line_special = ['The price is below the support line']
                where_price = 'Down'

        if rebound_tendention_recognize_top[-1] == 'Down':
            if result_top and value_for_rebound_split_top[-1][-1] > 0:
                if self.if_use_lines == 'True':
                    self.textBrowser_all_info.append(f'Ціна наближається до лінії з низу вверх {self.company_name} ')
                    self.label_lines_ansver.setText('The price is approaching the resistance line')
                    lines_signal_list.append('Neutral')
                if self.fm_if_use_lines == 'True':
                    self.fm_line_special = ['The price is approaching the resistance line']

        if rebound_tendention_recognize_bottom[-1] == 'Up':
            if result_bot and value_for_rebound_split_bottom[-1][-1] < 0:
                if self.if_use_lines == 'True':
                    self.label_lines_ansver.setText('The price is approaching the support line')
                    self.textBrowser_all_info.append(f'Ціна наближається до лінії зверху вниз {self.company_name}')
                    lines_signal_list.append('Neutral')
                if self.fm_if_use_lines == 'True':
                    self.fm_line_special = ['The price is approaching the support line']

        if rebound_tendention_recognize_top[0] == 'Down':
            if min(value_for_rebound_split_top[0]) and min(value_for_rebound_split_top[1]) > 0:
                if min(value_for_rebound_split_top[0]) == value_for_rebound_split_top[0][-1]:
                    if result_top:
                        if proof <= len(value_for_rebound_split_top[1]) < proof + 2:
                            if where_price == 'Midle':
                                if self.if_use_lines == 'True':
                                    self.textBrowser_all_info.append(
                                        f'Відскок від лінії опору вниз {self.company_name}')
                                    self.label_lines_ansver.setText('Bounce from the resistance line')
                                    lines_signal_list.append('Sell')
                                if self.fm_if_use_lines == 'True':
                                    self.fm_line_special = ['Bounce from the resistance line']

        def new_proof_bot():
            index_plus = find_plus_index(value_for_fake_rebound_split_bottom[-1], 1)[-1]
            len_value_b = len(value_for_rebound_split_bottom[-1]) - 1
            result_bot = len_value_b - index_plus
            return result_bot

        def new_proof_top():
            index_minus = find_minus_index(value_for_rebound_split_top[-1], 1)[-1]
            len_value = len(value_for_rebound_split_top[-1]) - 1
            result_p_t = len_value - index_minus
            return result_p_t

        if rebound_tendention_recognize_bottom[0] == 'Up':
            if max(value_for_rebound_split_bottom[0]) and max(value_for_rebound_split_bottom[1]) < 0:
                if max(value_for_rebound_split_bottom[0]) == value_for_rebound_split_bottom[0][-1]:
                    if result_bot:
                        if len(value_for_rebound_split_bottom[1]) >= proof and len(value_for_rebound_split_top[1]) \
                                < proof + 2:
                            if self.if_use_lines == 'True':
                                self.textBrowser_all_info.append(
                                    f'Відскок від лінії підтримки вверх {self.company_name}')
                                self.label_lines_ansver.setText('Bounce from the support line')
                                lines_signal_list.append('Buy')
                            if self.fm_if_use_lines == 'True':
                                self.fm_line_special = ['Bounce from the support line']

        if fake_rebount_tendention_recognize_top[0] == 'Down':
            if where_price == 'Midle':
                for i in range(len(value_for_fake_rebound_split_top)):
                    for x in value_for_fake_rebound_split_top[i]:
                        if x < 0:
                            if value_for_fake_rebound_split_top[0][0] > 0 and \
                                    value_for_fake_rebound_split_top[-1][-1] > 0:
                                if proof <= new_proof_top() <= proof + 2:
                                    if self.if_use_lines == 'True':
                                        self.textBrowser_all_info.append(
                                            'Фейковий пробой лінії ціною з низу вверх, ціна '
                                            f'повернулась вниз під лінію {self.company_name}')
                                        self.label_lines_ansver.setText('Fake breakdown resistance line')
                                        lines_signal_list.append('Sell')
                                        break
                                    if self.fm_if_use_lines == 'True':
                                        self.fm_line_special = ['Fake breakdown resistance line']
                                    break
                    break

        if rebound_tendention_recognize_top[0] == 'Down':
            if where_price == 'Up':
                plus_index = find_plus_index(value_for_rebound_split_top[1], 1)
                if len(plus_index) >= 1:
                    result = if_value_after_is_negative(value_for_rebound_split_top[1], plus_index)
                    if result:
                        value = len(value_for_rebound_split_top[1])
                        value_2 = value - (plus_index[-1] + 1)
                        if proof <= value_2 <= proof + 2:
                            if self.if_use_lines == 'True':
                                self.textBrowser_all_info.append(f'Пробой лінія опору {self.company_name}')
                                self.label_lines_ansver.setText('Breakdown resistance line')
                                lines_signal_list.append('Buy')
                            if self.fm_if_use_lines == 'True':
                                self.fm_line_special = ['Breakdown resistance line']

        if rebound_tendention_recognize_bottom[0] == 'Down':
            if where_price == 'Down':
                minus_index = find_minus_index(value_for_rebound_split_bottom[1], 1)
                if len(minus_index) >= 1:
                    result_b = if_value_after_is_positive(value_for_rebound_split_bottom[1], minus_index)
                    if result_b:
                        value_b = len(value_for_rebound_split_bottom[1])
                        value_b_2 = value_b - (minus_index[-1] + 1)
                        if proof <= value_b_2 <= proof + 2:
                            if self.if_use_lines == 'True':
                                self.textBrowser_all_info.append(f'Пробой лінії підтримки  {self.company_name}')
                                self.label_lines_ansver.setText('Breakdown support line')
                                lines_signal_list.append('Sell')
                            if self.fm_if_use_lines == 'True':
                                self.fm_line_special = ['Breakdown support line']

        if fake_rebount_tendention_recognize_bottom[0] == 'Up':
            if where_price == 'Midle':
                for i in range(len(value_for_fake_rebound_split_bottom)):
                    for x in value_for_fake_rebound_split_bottom[i]:
                        if x > 0:
                            if value_for_fake_rebound_split_bottom[0][0] < 0 and \
                                    value_for_fake_rebound_split_bottom[-1][-1] < 0:
                                if proof <= new_proof_bot() <= proof + 2:
                                    if self.if_use_lines == 'True':
                                        self.textBrowser_all_info.append('Фейковий пробой лінію ціною з верху вниз, '
                                                                         'ціна '
                                                                         f'повернулась вверх над лінією {self.company_name}')
                                        self.label_lines_ansver.setText('Fake breakdown support line')
                                        lines_signal_list.append('Buy')
                                        break
                                    if self.fm_if_use_lines == 'True':
                                        self.fm_line_special = ['Fake breakdown support line']
                        break

        # print(top_y)
        # print(price_y)
        # print(bot_y)

        if len(lines_signal_list) < 1:
            lines_signal_list.append('Neutral')

        if len(self.fm_line_special) < 1:
            self.fm_line_special.append('Neutral')

        self.main_signal_lines = lines_signal_list
        return lines_signal_list

    def main_ema_func(self):
        signal_ema_list = []
        self.label_trend_direction_ansver.setText('Neutral')
        self.label_trend_ratio_ansver.setText('Neutral')
        self.ema200 = self.df['Close'].ewm(span=200).mean()

        self.main_signal_ema = 'Neutral'

        # Trend ratio
        pos, neg = 0, 0
        size = len(self.df['Close'])
        for p, ema in zip(self.df['Close'], self.ema200):
            if p > ema:
                pos += 1
            else:
                neg += 1

        def ema_func_check():
            if self.df['Close'].iloc[-1] < self.ema200.iloc[-1]:
                signal_ema_list.append('Sell')
                if self.if_use_ema == 'True':
                    self.label_trend_direction_ansver.setText('Down')
            else:
                signal_ema_list.append('Buy')
                if self.if_use_ema == 'True':
                    self.label_trend_direction_ansver.setText('UP')

        trend_ratio = round(pos * 100 / size, 2)
        str_trend_ration = str(trend_ratio)
        self.trend_ratio = trend_ratio

        if self.if_use_ema == 'True':
            self.label_trend_ratio_ansver.setText(str_trend_ration)

        if self.if_use_ema == 'True':
            ema_func_check()
        else:
            if self.fm_if_use_ema == 'True':
                ema_func_check()
            else:
                signal_ema_list.append('Neutral')

        # Запис списку, щоб потім можна було з ним працювати поза функцією
        self.main_signal_ema = signal_ema_list
        return signal_ema_list

    def if_you_use_function_func(self):

        if self.checkBox_where_is_macd.isChecked():
            self.if_use_where_is_macd = 'True'
            self.label_where_macd_ansver.setEnabled(True)
            self.label_where_macd_question.setEnabled(True)
        else:
            self.if_use_where_is_macd = 'False'
            self.label_where_macd_ansver.setEnabled(False)
            self.label_where_macd_question.setEnabled(False)

        if self.checkBox_macd_cross.isChecked():
            self.if_use_macd_cross = 'True'
            self.label_macd_cross_ansver.setEnabled(True)
            self.label_macd_cross_question.setEnabled(True)
        else:
            self.if_use_macd_cross = 'False'
            self.label_macd_cross_ansver.setEnabled(False)
            self.label_macd_cross_question.setEnabled(False)

        if self.checkBox_macd_tendention.isChecked():
            self.if_use_macd_tendention = 'True'
            self.label_macd_tendetion_ansver.setEnabled(True)
            self.label_macd_tendetion_question.setEnabled(True)
        else:
            self.if_use_macd_tendention = 'False'
            self.label_macd_tendetion_ansver.setEnabled(False)
            self.label_macd_tendetion_question.setEnabled(False)

        if self.checkBox_where_is_rsi.isChecked():
            self.if_use_where_is_rsi = 'True'
            self.label_where_rsi_question.setEnabled(True)
            self.label_where_rsi_ansver.setEnabled(True)
        else:
            self.if_use_where_is_rsi = 'False'
            self.label_where_rsi_ansver.setEnabled(False)
            self.label_where_rsi_question.setEnabled(False)

        if self.checkBox_rsi_value_tendention.isChecked():
            self.if_use_rsi_tendention = 'True'
            self.label_rsi_tendetion_question.setEnabled(True)
            self.label_rsi_tendetion_ansver.setEnabled(True)
        else:
            self.if_use_rsi_tendention = 'False'
            self.label_rsi_tendetion_question.setEnabled(False)
            self.label_rsi_tendetion_ansver.setEnabled(False)

        if self.checkBox_line.isChecked():
            self.if_use_lines = 'True'
            self.label_lines_question.setEnabled(True)
            self.label_lines_ansver.setEnabled(True)
        else:
            self.if_use_lines = 'False'
            self.label_lines_question.setEnabled(False)
            self.label_lines_ansver.setEnabled(False)

        if self.checkBox_trend_direction.isChecked():
            self.if_use_ema = 'True'
            self.label_trend_direction_question.setEnabled(True)
            self.label_trend_direction_ansver.setEnabled(True)
        else:
            self.if_use_ema = 'False'
            self.label_trend_direction_question.setEnabled(False)
            self.label_trend_direction_ansver.setEnabled(False)

    def selected_indicator_signal(self):
        if self.df is None or self.df.empty:
            return 'Neutral'

        score = 0
        close = self.df['Close'].iloc[-1]

        if self.graph_indicator_settings.get('EMA 20'):
            ema20 = self.df['Close'].ewm(span=20).mean().iloc[-1]
            score += 1 if close > ema20 else -1

        if self.graph_indicator_settings.get('EMA 50'):
            ema50 = self.df['Close'].ewm(span=50).mean().iloc[-1]
            score += 1 if close > ema50 else -1

        if self.graph_indicator_settings.get('SMA 20'):
            sma20 = self.df['Close'].rolling(20).mean().iloc[-1]
            if not np.isnan(sma20):
                score += 1 if close > sma20 else -1

        if self.graph_indicator_settings.get('SMA 50'):
            sma50 = self.df['Close'].rolling(50).mean().iloc[-1]
            if not np.isnan(sma50):
                score += 1 if close > sma50 else -1

        if self.graph_indicator_settings.get('RSI') and 'rsi' in self.df.columns:
            rsi = self.df['rsi'].iloc[-1]
            if rsi > 70:
                score -= 1
            elif rsi < 30:
                score += 1

        if score > 0:
            return 'Buy'
        if score < 0:
            return 'Sell'
        return 'Neutral'

    def main_signal_func(self):
        main_signal_list = []
        main_marker = None
        self.textBrowser_all_info.setText('_Hello_trader_')
        #
        for i in self.main_signal_ema:
            main_signal_list.append(i)
        #
        for i in self.main_signal_macd:
            main_signal_list.append(i)

        for i in self.main_signal_rsi:
            main_signal_list.append(i)

        for i in self.main_signal_lines:
            main_signal_list.append(i)

        main_signal_list.append(self.selected_indicator_signal())

        buy_marker = None
        sell_marker = None
        # neutral_marker = None

        for i in main_signal_list:
            if i == 'Sell':
                sell_marker = 'Sell'
            else:
                if i == 'Buy' or i == 'Neutral':
                    sell_marker = None
                    break

        for i in main_signal_list:
            if i == 'Buy':
                buy_marker = 'Buy'
            else:
                if i == 'Sell' or i == 'Neutral':
                    buy_marker = None
                    break

        if sell_marker == 'Sell':
            main_marker = 'Sell'

        if buy_marker == 'Buy':
            main_marker = 'Buy'

        self.label_main_signal.setText(main_marker)

        com_name = 'Ticker name: ' + self.company_name + " "
        price_now = 'Price: ' + str(self.df['Close'].iloc[-1]) + " "
        today = 'Today: ' + str(date.today()) + " "
        interval = 'Interval: ' + str(self.comboBox_interval.currentText()) + " "
        period = 'Period: ' + str(self.comboBox_period.currentText()) + " "
        direction = 'Trend direction: ' + self.label_trend_direction_ansver.text()
        where_is_macd = 'Where is MACD: ' + self.label_where_macd_ansver.text()
        macd_cross = 'MACD Cross?: ' + self.label_macd_cross_ansver.text()
        macd_tendetion = 'MACD value tendention: ' + self.label_macd_tendetion_ansver.text()
        where_is_rsi = 'Where is RSI: ' + self.label_where_rsi_ansver.text()
        rsi_tendention = 'RSI value tendention: ' + self.label_rsi_tendetion_ansver.text()
        line = 'Trend line information: ' + self.label_lines_ansver.text()
        top_line = 'Resisnace line candles: ' + str(self.line_settings['Resistance candles'])
        bot_line = 'Support line candles: ' + str(self.line_settings['Support candles'])
        range_between = 'Near line range: ' + str(self.line_settings['Range between'])
        text = 'Not a trading recommendation'

        my_list = [com_name, price_now, today, interval, period, top_line, bot_line, range_between]
        user_list = [today, com_name, price_now, interval, direction, where_is_macd, macd_cross, macd_tendetion,
                     where_is_rsi,
                     rsi_tendention, line, text]
        for i in user_list:
            self.textBrowser_all_info.append(i)

        if sell_marker is None and buy_marker is None:
            self.label_main_signal.setText('Neutral')

        # print(self.main_signal_ema, 'EMA')
        # print(self.main_signal_macd, 'MACD')
        # print(self.main_signal_rsi, 'RSI')
        # print(self.main_signal_lines, 'LINES')
        return main_marker

    def wnd_open_settings(self):
        wnd = self.subwindows['setting']
        wnd.form = QtWidgets.QWidget()
        wnd.ui = Ui_Settings_form()

        wnd.ui.setupUi(wnd.form)
        wnd.form.show()

        def load_prev_settings():
            # RSI
            wnd.ui.horizontalSlider_period_rsi.setValue(self.rsi_settings['Period'])
            wnd.ui.spinBox_overbought.setValue(self.rsi_settings['Overbought'])
            wnd.ui.spinBox_oversold.setValue(self.rsi_settings['Oversold'])
            # MACD
            wnd.ui.spinBox_ema_1.setValue(self.macd_settings['1EMA'])
            wnd.ui.spinBox_ema_2.setValue(self.macd_settings['2EMA'])
            wnd.ui.spinBox_signal_line.setValue(self.macd_settings['Signal line'])
            wnd.ui.horizontalSlider_range_of_search.setValue(self.macd_settings['When MACD cross'])
            wnd.ui.horizontalSlider_proof_period.setValue(self.macd_settings['Proof period MACD'])
            wnd.ui.horizontalSlider_range_to_last_crossing.setValue(self.macd_settings['Range to last crossing'])
            # Lines
            wnd.ui.horizontalSlider_range_between_price_and_line.setValue(self.line_settings['Range between'])
            wnd.ui.horizontalSlider_proof_period_lines.setValue(self.line_settings['Proof period'])
            wnd.ui.horizontalSlider_candles_top.setValue(self.line_settings['Resistance candles'])
            wnd.ui.horizontalSlider_candles_support.setValue(self.line_settings['Support candles'])
            wnd.ui.comboBox_resistance.setCurrentText(self.line_settings['Resistance price'])
            wnd.ui.comboBox_support.setCurrentText(self.line_settings['Support price'])
            # Додавання значень в ComboBOX
            set_text_cb()

        def save_settings():
            self.macd_settings['1EMA'] = wnd.ui.spinBox_ema_1.value()
            self.macd_settings['2EMA'] = wnd.ui.spinBox_ema_2.value()
            self.macd_settings['Signal line'] = wnd.ui.spinBox_signal_line.value()
            self.macd_settings['When MACD cross'] = wnd.ui.horizontalSlider_range_of_search.value()
            self.macd_settings['Proof period MACD'] = wnd.ui.horizontalSlider_proof_period.value()
            self.macd_settings['Range to last crossing'] = wnd.ui.horizontalSlider_range_to_last_crossing.value()

            self.rsi_settings['Period'] = wnd.ui.horizontalSlider_period_rsi.value()
            self.rsi_settings['Overbought'] = wnd.ui.spinBox_overbought.value()
            self.rsi_settings['Oversold'] = wnd.ui.spinBox_oversold.value()

            self.line_settings['Range between'] = wnd.ui.horizontalSlider_range_between_price_and_line.value()
            self.line_settings['Proof period'] = wnd.ui.horizontalSlider_proof_period_lines.value()
            self.line_settings['Resistance candles'] = wnd.ui.horizontalSlider_candles_top.value()
            self.line_settings['Support candles'] = wnd.ui.horizontalSlider_candles_support.value()
            self.line_settings['Resistance price'] = wnd.ui.comboBox_resistance.currentText()
            self.line_settings['Support price'] = wnd.ui.comboBox_support.currentText()
            wnd.form.close()

        def reset_value():
            wnd.ui.spinBox_overbought.setValue(70)
            wnd.ui.spinBox_oversold.setValue(30)
            wnd.ui.horizontalSlider_period_rsi.setValue(14)
            wnd.ui.spinBox_ema_1.setValue(12)
            wnd.ui.spinBox_ema_2.setValue(26)
            wnd.ui.spinBox_signal_line.setValue(9)

            # wnd.form.close()

        def set_label_text():
            str_period = str(wnd.ui.horizontalSlider_period_rsi.value())
            top_candles = str(wnd.ui.horizontalSlider_candles_top.value())
            bot_candles = str(wnd.ui.horizontalSlider_candles_support.value())
            range_between = str(wnd.ui.horizontalSlider_range_between_price_and_line.value())
            proof_line = str(wnd.ui.horizontalSlider_proof_period_lines.value())
            macd_r_o_s = str(wnd.ui.horizontalSlider_range_of_search.value())
            proof_macd = str(wnd.ui.horizontalSlider_proof_period.value())
            range_t_l_c = str(wnd.ui.horizontalSlider_range_to_last_crossing.value())

            wnd.ui.label_period_rsi.setText('Period: ' + str_period)
            wnd.ui.label_candles_resistance.setText('Resistance candles: ' + top_candles)
            wnd.ui.label_candles_support.setText('Support candles: ' + bot_candles)
            wnd.ui.label_range_between_price_and_line.setText('"Near" line range: ' + range_between)
            wnd.ui.label_proof_period_lines.setText('Proof period: ' + proof_line)
            wnd.ui.label_range_of_search.setText('Range of search: ' + macd_r_o_s)
            wnd.ui.label_proof_period.setText('Proof period: ' + proof_macd)
            wnd.ui.label_range_to_last_crossing.setText('Range to last crossing: ' + range_t_l_c)

        def set_text_cb():
            prices = ['Close', 'Open', 'High', 'Low']
            for i in prices:
                wnd.ui.comboBox_resistance.addItem(i)
                wnd.ui.comboBox_support.addItem(i)

        wnd.ui.horizontalSlider_period_rsi.valueChanged.connect(set_label_text)
        wnd.ui.horizontalSlider_candles_top.valueChanged.connect(set_label_text)
        wnd.ui.horizontalSlider_candles_support.valueChanged.connect(set_label_text)
        wnd.ui.horizontalSlider_range_between_price_and_line.valueChanged.connect(set_label_text)

        wnd.ui.horizontalSlider_range_of_search.valueChanged.connect(set_label_text)
        wnd.ui.horizontalSlider_proof_period.valueChanged.connect(set_label_text)
        wnd.ui.horizontalSlider_range_to_last_crossing.valueChanged.connect(set_label_text)
        wnd.ui.horizontalSlider_proof_period_lines.valueChanged.connect(set_label_text)
        wnd.ui.pushButton_save_settings.clicked.connect(save_settings)
        wnd.ui.pushButton_reset.clicked.connect(reset_value)

        load_prev_settings()

    def journal_trade(self):
        if self.df is None or self.df.empty:
            self.textBrowser_all_info.append('No data for journal entry.')
            return

        com_name = 'Ticker name: ' + self.company_name + " "
        price_now = 'Price: ' + str(self.df['Close'].iloc[-1]) + " "
        today = 'Today: ' + str(date.today()) + " "
        interval = 'Interval: ' + str(self.comboBox_interval.currentText()) + " "
        period = 'Period: ' + str(self.comboBox_period.currentText()) + " "
        direction = 'Trend direction: ' + self.label_trend_direction_ansver.text()
        where_is_macd = 'Where is MACD: ' + self.label_where_macd_ansver.text()
        macd_cross = 'MACD Cross?: ' + self.label_macd_cross_ansver.text()
        macd_tendetion = 'MACD value tendention: ' + self.label_macd_tendetion_ansver.text()
        where_is_rsi = 'Where is RSI: ' + self.label_where_rsi_ansver.text()
        rsi_tendention = 'RSI value tendention: ' + self.label_rsi_tendetion_ansver.text()
        line = 'Trend line information: ' + self.label_lines_ansver.text()
        top_line = 'Resisnace line candles: ' + str(self.line_settings['Resistance candles'])
        bot_line = 'Support line candles: ' + str(self.line_settings['Support candles'])
        range_between = 'Near line range: ' + str(self.line_settings['Range between'])
        user_list = [today, com_name, price_now, interval, direction, where_is_macd, macd_cross, macd_tendetion,
                     where_is_rsi,
                     rsi_tendention, line]
        print(user_list)


if __name__ == '__main__':
    app = QApplication(sys.argv)
    myWin = MyWindow()
    myWin.show()
    sys.exit(app.exec_())
