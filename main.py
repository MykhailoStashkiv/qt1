import json
import sys
from PyQt5.QtWidgets import QApplication, QMainWindow

from config import Config
from MainWindow import *
import finplot as fplt
import yfinance
import numpy as np


def price_choise(price_choise_text):
    global price_choise_value
    if price_choise_text == 'Open':
        price_choise_value = 0
    elif price_choise_text == 'High':
        price_choise_value = 1
    elif price_choise_text == 'Low':
        price_choise_value = 2
    elif price_choise_text == 'Close':
        price_choise_value = 3
    return price_choise_value


def tendetion(points):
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


class MyWindow(QMainWindow, Ui_MainWindow):
    def __init__(self, *args, **kwargs):
        super(MyWindow, self).__init__(*args, **kwargs)

        # Змінні які активовують функцію, їх перезаписується на True / False
        self.if_use_macd_tendention = None
        self.if_use_where_is_macd = None
        self.if_use_macd_cross = None
        self.if_use_rsi_tendention = None
        self.if_use_where_is_rsi = None
        self.if_use_lines = None
        self.if_use_ema = None

        # початки ГОЛОВНИХ СИГНАЛІВ!!!!
        self.main_signal = None
        self.main_signal_ema = None
        self.main_signal_macd = None
        self.main_signal_rsi = None
        self.main_signal_lines = None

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
        self.setupUi(self)

        # self.pushButton_test.clicked.connect(self.where_is_price)

        self.pushButton_test.clicked.connect(self.get_input_setting)
        self.pushButton_test.clicked.connect(self.check_macd)
        self.pushButton_test.clicked.connect(self.check_rsi)
        self.pushButton_test.clicked.connect(self.where_is_rsi)
        self.pushButton_test.clicked.connect(self.find_point_in_line)
        self.pushButton_test.clicked.connect(self.ema_func)
        self.pushButton_test.clicked.connect(self.main_signal_func)

        self.pushButton_show_graph.clicked.connect(fplt.close)
        self.pushButton_show_graph.clicked.connect(self.get_input_setting)
        self.pushButton_show_graph.clicked.connect(self.add_line)
        self.pushButton_show_graph.clicked.connect(fplt.show)

        self.pushButton_add_company.clicked.connect(self.add_to_list)
        self.pushButton_del_company.clicked.connect(self.del_from_file)

        self.pushButton_cycle.clicked.connect(self.cycle_mod)

        self.horizontalSlider_top_line.valueChanged.connect(self.slider_value_set_text)
        self.horizontalSlider_bottom_line.valueChanged.connect(self.slider_value_set_text)
        self.horizontalSlider_macd.valueChanged.connect(self.slider_value_set_text)
        self.horizontalSlider_rsi.valueChanged.connect(self.slider_value_set_text)
        self.horizontalSlider_macd_before.valueChanged.connect(self.slider_value_set_text)
        self.horizontalSlider_when_macd_cross.valueChanged.connect(self.slider_value_set_text)
        self.horizontalSlider_range_line.valueChanged.connect(self.slider_value_set_text)
        self.horizontalSlider_proof_period_line.valueChanged.connect(self.slider_value_set_text)

        self.pushButton_macd_standart_setting.clicked.connect(self.standrt_setting)
        self.checkBox_top_trend_line.stateChanged.connect(self.if_use_top_line)
        self.checkBox_botto_trend_line.stateChanged.connect(self.if_use_bottom_line)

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

        self.config = Config()

        revative_value_price = ['Open', 'Close', 'High', 'Low']
        for i in revative_value_price:
            self.comboBox_top_line_price.addItem(i)
            self.comboBox_bottom_line_price.addItem(i)

        valid_period = ['m', 'd', 'mo', 'y']
        for i in valid_period:
            self.comboBox_period.addItem(i)

        valid_interval = ['1m', '2m', '5m', '15m', '30m', '60m', '90m', '1h', '1d', '5d', '1wk', '1mo', '3mo']
        for i in valid_interval:
            self.comboBox_interval.addItem(i)

        for i in self.config.favorite_company_list:
            self.comboBox_favorite_company.addItem(i)

        self.lineEdit_ticker_name.setText(self.config.favorite_company_name)
        self.comboBox_favorite_company.setCurrentText(self.config.favorite_company_name)
        self.spinBox_period.setValue(self.config.period_value)
        self.comboBox_period.setCurrentText(self.config.interval_text)
        self.comboBox_interval.setCurrentText(self.config.interval)
        self.horizontalSlider_top_line.setValue(self.config.top_line_slider)
        self.horizontalSlider_bottom_line.setValue(self.config.bottom_line_slider)

        def save_cfg():
            self.config.favorite_company_name = self.lineEdit_ticker_name.text()
            self.config.period_value = self.spinBox_period.value()
            self.config.interval_text = self.comboBox_period.currentText()
            self.config.interval = self.comboBox_interval.currentText()
            self.config.top_line_slider = self.horizontalSlider_top_line.value()
            self.config.bottom_line_slider = self.horizontalSlider_bottom_line.value()
            # self.checkBox_relative_value.setChecked(False)
            self.config.update()

        self.spinBox_period.valueChanged.connect(save_cfg)
        self.comboBox_period.currentIndexChanged.connect(save_cfg)
        self.comboBox_interval.currentTextChanged.connect(save_cfg)
        self.comboBox_favorite_company.currentTextChanged.connect(save_cfg)
        self.horizontalSlider_top_line.valueChanged.connect(save_cfg)
        self.horizontalSlider_bottom_line.valueChanged.connect(save_cfg)

        self.company_name = self.comboBox_favorite_company.currentText()
        self.get_period = str(self.spinBox_period.value()) + self.comboBox_period.currentText()
        self.get_interval = self.comboBox_interval.currentText()
        self.df = yfinance.download(self.company_name, period=self.get_period, interval=self.get_interval)
        # self.df = yfinance.download(self.company_name, period=self.get_period, interval=self.get_interval)

        self.if_you_use_function_func()

    def cycle_mod(self):

        # companies = ['AAPL', 'MSFT', 'GOOG', 'GOOGL', 'AMZN', 'TSLA', 'NVDA', 'META', 'PEP', 'GEN', 'ASML', 'COST',
        # 'AVGO', 'AZN', 'CSCO', 'TMUS', 'TXN', 'ADBE', 'CMCSA', 'AMGN', 'HON', 'QCOM', 'NFLX', 'AMD', 'INTC',
        # 'SBUX', 'SNY', 'INTU', 'ADP', 'GILD', 'ISRG', 'AMAT', 'PYPL', 'MDLZ', 'ADI', 'PDD', 'JD', 'VRTX', 'REGN',
        # 'CHTR', 'BKNG', 'MRNA', 'CSX', 'FISV', 'MU', 'CME', 'LRCX', 'EQIX', 'ATVI', 'ABNB', 'PFE', 'KO', 'MRK',
        # 'NVO', 'PEP', 'GEN', 'ASML', 'COST', 'ORCL', 'AVGO', 'TMO', 'BABA', 'AZN', 'SHEL', 'TM', 'MCD', 'CSCO',
        # 'DHR', 'NVS', 'TMUS', 'ACN', 'ABT', 'WFC', 'DIS', 'LIN']

        f = open('settings.cfg', 'r')
        lines = f.readlines()
        company_lines = lines[4]
        company_lines_str = json.loads(company_lines)
        company_list = company_lines_str
        self.get_input_setting()
        for i in company_list:
            self.company_name = i
            self.check_macd()
            self.check_rsi()
            self.where_is_rsi()
            self.find_point_in_line()
            self.ema_func()
            self.main_signal_func()
            print(self.company_name)
        f.close()

    #    Змінні
    def get_input_setting(self):

        self.company_name = self.comboBox_favorite_company.currentText()

        self.get_period = str(self.spinBox_period.value()) + self.comboBox_period.currentText()
        self.get_interval = self.comboBox_interval.currentText()

        # Вибір ціни для верхньої лінії
        self.price_choise_text_top = self.comboBox_top_line_price.currentText()
        self.price_choise_value_top = price_choise(self.price_choise_text_top)
        # Вибір ціни для нижньої лінії
        self.price_choise_text_bottom = self.comboBox_bottom_line_price.currentText()
        self.price_choise_value_bottom = price_choise(self.price_choise_text_bottom)
        self.proof = self.horizontalSlider_macd.value()
        self.overbought = self.spinBox_overbought.value()
        self.oversold = self.spinBox_oversold.value()
        self.period_rsi = self.horizontalSlider_rsi.value()
        self.proof_period_before_macd = self.horizontalSlider_macd_before.value()
        self.df = yfinance.download(self.company_name, period=self.get_period, interval=self.get_interval)
        self.near_line = self.horizontalSlider_range_line.value()
        self.proof_period_line = self.horizontalSlider_proof_period_line.value()

    def rmax(self):
        return self.relative_max_func(self.horizontalSlider_top_line.value(), self.price_choise_value_top)

    def rmin(self):
        return self.relative_min_func(self.horizontalSlider_bottom_line.value(), self.price_choise_value_bottom)

    def show_log_text(self):
        print('Changes saved TEST')
        self.textBrowser_log.append('test')

    def slider_value_set_text(self):
        macd_proof = str(self.horizontalSlider_macd.value())
        top = str(self.horizontalSlider_top_line.value())
        bottom = str(self.horizontalSlider_bottom_line.value())
        rsi = str(self.horizontalSlider_rsi.value())
        before = str(self.horizontalSlider_macd_before.value())
        range_of_find = str(self.horizontalSlider_when_macd_cross.value())
        range_line = str(self.horizontalSlider_range_line.value())
        proof_period_line = str(self.horizontalSlider_proof_period_line.value())
        self.label_top_line.setText('Candles: ' + top)
        self.label_bottom_line.setText('Candles: ' + bottom)
        self.label_macd_slider.setText('Proof period for MACD : ' + macd_proof)
        self.label_rsi.setText('Period: ' + rsi)
        self.label_before.setText('Range to last crossing: ' + before)
        self.label_9.setText(' Range of search (When MACD Cross): ' + range_of_find)
        self.label_range_line.setText('The range between the price and the line (%): ' + range_line)
        self.label_proof_period_line.setText('Proof period: ' + proof_period_line)

    def add_to_list(self):
        tiker_name_input = self.lineEdit_ticker_name.text()
        error_add = 'The item {} already exists'.format(tiker_name_input)
        success_add = 'The item {} is added'.format(tiker_name_input)
        if tiker_name_input in self.config.favorite_company_list:
            self.textBrowser_log.append(error_add)
        else:
            self.textBrowser_log.append(success_add)
            self.comboBox_favorite_company.addItem(tiker_name_input)
            self.config.favorite_company_list.append(tiker_name_input)
            self.config.update()

    def del_from_file(self):
        selected_items = self.comboBox_favorite_company.currentText()
        error_del = 'List is empty'
        success_del = 'The item {} is deleted'.format(selected_items)
        index_item = self.comboBox_favorite_company.findText(self.comboBox_favorite_company.currentText())
        if len(self.config.favorite_company_list) <= 0:
            self.textBrowser_log.append(error_del)
        else:
            self.textBrowser_log.append(success_del)
            self.comboBox_favorite_company.removeItem(index_item)
            self.config.favorite_company_list.pop(index_item)
            self.config.update()

    def relative_max_func(self, size, price_choise):

        def get_price_list():
            max_list = list()
            list_size = len(self.df.index)
            for i_max in range(list_size):
                max_list.append(self.df.values[i_max][price_choise])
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

    def if_use_top_line(self):
        if self.checkBox_top_trend_line.isChecked():
            self.top_trend_line_use = True
            self.horizontalSlider_top_line.setEnabled(True)
            self.comboBox_top_line_price.setEnabled(True)
        else:
            self.top_trend_line_use = False
            self.horizontalSlider_top_line.setEnabled(False)
            self.comboBox_top_line_price.setEnabled(False)

    def if_use_bottom_line(self):
        if self.checkBox_botto_trend_line.isChecked():
            self.bottom_trend_line_use = True
            self.horizontalSlider_bottom_line.setEnabled(True)
            self.comboBox_bottom_line_price.setEnabled(True)

        else:
            self.bottom_trend_line_use = False
            self.horizontalSlider_bottom_line.setEnabled(False)
            self.comboBox_bottom_line_price.setEnabled(False)

    # Функція додавання лінії на графік
    def add_line(self):
        one_ema = self.spinBox_macd_12ema.value()
        two_ema = self.spinBox_macd_26ema.value()
        signal_line = self.spinBox_sigan_line.value()

        # rmax = self.relative_max_func(self.horizontalSlider_top_line.value(), self.price_choise_value_top)
        # rmin = self.relative_min_func(self.horizontalSlider_bottom_line.value(), self.price_choise_value_bottom)
        ax, ax2, axv = fplt.create_plot(self.company_name, rows=3)
        macd = self.df.Close.ewm(span=one_ema).mean() - self.df.Close.ewm(span=two_ema).mean()
        self.ema200 = self.df.Close.ewm(span=200).mean()
        signal = macd.ewm(span=signal_line).mean()
        self.df['macd_diff'] = macd - signal
        fplt.volume_ocv(self.df[['Open', 'Close', 'macd_diff']], ax=ax2, colorfunc=fplt.strength_colorfilter)
        fplt.plot(macd, ax=ax2, legend='MACD')
        fplt.plot(signal, ax=ax2, legend='Signal')

        # fplt.candle_bull_color = fplt.candle_bear_color = '#000'
        # fplt.volume_bull_color = fplt.volume_bear_color = '#333'
        fplt.candle_bull_body_color = fplt.volume_bull_body_color = '#fff'
        fplt.candlestick_ochl(self.df[['Open', 'Close', 'High', 'Low']], ax=ax)
        axo = ax.overlay()
        fplt.volume_ocv(self.df[['Open', 'Close', 'Volume']], ax=axo)
        fplt.plot(self.df.Volume.ewm(span=24).mean(), ax=axo, color=1)
        fplt.plot(self.ema200, ax=ax, color='red')
        diff = self.df.Close.diff().values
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
        self.df.rsi.plot(ax=axv, legend='RSI')
        fplt.set_y_range(10, 100, ax=axv)
        fplt.add_band(30, 70, ax=axv)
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

            self.top_line_start = (self.rmax()[0][0], self.rmax()[0][1])
            self.top_line_end = get_max_y_coord(self.rmax()[1:])
            x_top = len(self.df.values)
            y_top = get_y_coord_max(self.top_line_start, self.top_line_end, x_top)
            self.top_new_line_end = (x_top, y_top)
            fplt.add_line(self.top_line_start, self.top_new_line_end)
            # print('top start', self.top_line_start)
            # print('top new end', self.top_new_line_end)
            # fplt.add_line(top_line_end, (top_line_end[0], top_line_end[1]+10))
            # print(f'Координати верхньої лінії Start{top_line_start}, End{top_line_end}')

        if self.bottom_trend_line_use:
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
            fplt.add_line(self.bottom_line_start, self.bottom_new_line_end)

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
        if self.bottom_trend_line_use:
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

    def check_macd(self):
        macd_signal_list = []

        # Resel label
        self.label_macd_tendetion_ansver.setText('Neutral')
        self.label_where_macd_ansver.setText('Neutral')
        self.label_macd_cross_ansver.setText('Neutral')

        one_ema = self.spinBox_macd_12ema.value()
        two_ema = self.spinBox_macd_26ema.value()
        signal_line = self.spinBox_sigan_line.value()
        when_macd_cross = self.horizontalSlider_when_macd_cross.value()
        df = yfinance.download(self.company_name, period=self.get_period, interval=self.get_interval)
        macd = df.Close.ewm(span=one_ema).mean() - df.Close.ewm(span=two_ema).mean()
        signal = macd.ewm(span=signal_line).mean()
        df['macd_diff'] = macd - signal
        macd_list = list()
        macd_value = []
        list_size = len(df['macd_diff'].index)
        # Отримання значень MACD у вигляді списку

        for i in range(list_size):
            macd_list.append((i, df['macd_diff'].values[i]))
        for i in macd_list:
            macd_value.append(i[1])

        size = self.horizontalSlider_macd.value()
        proof_a_macd_trend_before = self.proof_period_before_macd

        find_minus_index = []
        find_minus_value = []

        find_plus_value = []
        find_plus_index = []

        # 1 Функція пошуку позитивного числа після якого ряд негативних чисел

        for i in range(len(macd_value) - size):

            if macd_value[i] < 0:
                continue

            flag = True
            for n in range(1, size + 1):
                if macd_value[i + n] > 0:
                    flag = False
                    break
            if flag:
                find_plus_value.append(macd_value[i])
                find_plus_index.append(i)

        # 2 Функція для перевірки чи всі числа ПІСЛЯ є негативними
        def if_value_after_is_negative():
            marker = True
            for m in macd_value[find_plus_index[-1] + 1:]:
                if m > 0:
                    marker = False
            return marker

        # 3 Функція перевірки Чи ряд чисел ДО також є позитивним

        def if_value_before_is_positive():
            marker = True
            n_value = find_plus_index[-1]
            for m in range(proof_a_macd_trend_before + 1):
                if macd_value[n_value - m] < 0:
                    marker = False
            return marker

        # 4 Функція пошуку негативного числа після якого ряд чисел позитивний

        for i in range(len(macd_value) - size):
            if macd_value[i] > 0:
                continue

            flag = True
            for n in range(1, size + 1):
                if macd_value[i + n] < 0:
                    flag = False
                    break
            if flag:
                find_minus_value.append(macd_value[i])
                find_minus_index.append(i)

        #  5 Функція перевірки чи ряд чисел ПІСЛЯ є позитивний

        def if_value_after_is_positive():
            marker = True
            for m in macd_value[find_minus_index[-1] + 1:]:
                if m < 0:
                    marker = False
            return marker

        # 6 Функція перевірки чи числа ДО також є негативними

        def if_value_before_is_negative():
            marker = True
            n_n = find_minus_index[-1]
            for m in range(proof_a_macd_trend_before + 1):
                if macd_value[n_n - m] > 0:
                    marker = False
            return marker

        #     Де MACD і Signal line?

        average = (macd[-1] + signal[-1]) / 2

        average_min = (min(macd) + min(signal)) / 2
        average_max = (max(macd) + max(macd)) / 2

        procent_negativ = self.oversold * average_min / 100
        procent_positiv = self.overbought * average_max / 100

        # MACD Tendetion
        def macd_tendention_func():
            if tendetion(macd_value)[-1][0] > tendetion(macd_value)[-1][-1]:
                self.label_macd_tendetion_ansver.setText('Value MACD falling')
                macd_signal_list.append('Sell')
                return 'Sell'
            else:
                self.label_macd_tendetion_ansver.setText('Value MACD rising')
                macd_signal_list.append('Buy')
                return 'Buy'

        # MACD Oversold or overbought zone
        def where_is_macd():
            if average > procent_positiv:
                self.label_where_macd_ansver.setText('MACD overbought')
                macd_signal_list.append('Sell')
                return 'Sell'
            else:
                if average < procent_negativ:
                    self.label_where_macd_ansver.setText('MACD oversold')
                    macd_signal_list.append('Buy')
                    return 'Buy'
                else:
                    macd_signal_list.append('Neutral')

        # MACD Cross?
        # print(macd_value)
        # print(find_plus_index)
        # print(find_plus_value)
        # print(find_minus_index)
        # print(find_minus_value)

        diff_plus = len(macd_value) - find_plus_index[-1]
        diff_minus = len(macd_value) - find_minus_index[-1]

        # print(diff_minus)

        def macd_cross_func():
            if find_plus_index[-1] < find_minus_index[-1]:
                if if_value_after_is_negative() and if_value_before_is_positive() and diff_plus <= when_macd_cross:
                    self.label_macd_cross_ansver.setText('MACD Cross Down')
                    macd_signal_list.append('Sell')
                    return 'Sell'
                else:
                    macd_signal_list.append('Neutral')
            else:
                if find_plus_index[-1] > find_minus_index[-1]:
                    if if_value_after_is_positive() and if_value_before_is_negative() and diff_minus <= when_macd_cross:
                        self.label_macd_cross_ansver.setText('MACD Cross Up')
                        macd_signal_list.append('Buy')
                        return 'Buy'
                    else:
                        macd_signal_list.append('Neutral')
                else:
                    macd_signal_list.append('Neutral')

        # Перевірка для основного сигналу
        if self.if_use_where_is_macd == 'True':
            where_is_macd()

        if self.if_use_macd_cross == 'True':
            macd_cross_func()

        if self.if_use_macd_tendention == 'True':
            macd_tendention_func()

        # Запис списку, щоб потім можна було з ним працювати поза функцією
        self.main_signal_macd = macd_signal_list

    def check_rsi(self):
        diff = self.df.Close.diff().values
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
        list_rsi = (100 - (100 / (1 + rs[-self.proof_period_before_macd:])))
        return rsi, list_rsi

    def where_is_rsi(self):
        # reset label text
        signal_list_rsi = []
        self.main_signal_rsi = signal_list_rsi

        self.label_rsi_tendetion_ansver.setText('Neutral')
        self.label_where_rsi_ansver.setText('Neutral')

        points = self.check_rsi()[1]

        # Check of values
        def where_rsi_func():
            if self.check_rsi()[0] > self.overbought:
                self.label_where_rsi_ansver.setText('RSI overbought')
                signal_list_rsi.append('Sell')
                return 'Sell'
            else:
                if self.check_rsi()[0] < self.oversold:
                    # print(self.oversold)
                    self.label_where_rsi_ansver.setText('RSI oversold')
                    signal_list_rsi.append('Buy')
                    return 'Buy'
                else:
                    signal_list_rsi.append('Neutral')

        def rsi_tendention_func():
            if tendetion(points)[-1][0] > tendetion(points)[-1][-1]:
                self.label_rsi_tendetion_ansver.setText('Value RSI falling')
                signal_list_rsi.append('Sell')
                return 'Sell'
            else:
                self.label_rsi_tendetion_ansver.setText('Value RSI rising')
                signal_list_rsi.append('Buy')
                return 'Buy'

        if self.if_use_where_is_rsi == 'True':
            where_rsi_func()

        if self.if_use_rsi_tendention == 'True':
            rsi_tendention_func()

        # Запис списку, щоб потім можна було з ним працювати поза функцією
        self.main_signal_rsi = signal_list_rsi

    def find_point_in_line(self):
        lines_signal_list = []

        self.label_lines_ansver.setText('Neutral')

        global if_value_after_is_negative_func_line, if_value_after_is_positive_func_line
        self.lines()
        near_line = self.near_line
        proof_period = self.proof_period_line
        proof_top = 0
        proof_bot = 0

        y_price_list = []
        x_date_list = []

        top_x_start = self.top_line_start[0]
        top_y_start = self.top_line_start[1]
        top_x_end = self.top_new_line_end[0]
        top_y_end = self.top_new_line_end[1]

        top_diff_x = top_x_end - top_x_start
        top_diff_y = top_y_end - top_y_start
        top_step_1 = top_diff_x * abs(top_y_start)
        top_step_2 = top_x_start * abs(top_diff_y)
        top_value_1 = top_y_start - top_y_end
        top_value_2 = top_x_start - top_x_end

        top_line_distance_diff = []
        top_line_procent_diff = []

        bottom_x_start = self.top_line_start[0]
        bottom_y_start = self.bottom_line_start[1]
        bottom_x_end = self.bottom_new_line_end[0]
        bottom_y_end = self.bottom_new_line_end[1]

        bottom_diff_x = bottom_x_end - bottom_x_start
        bottom_diff_y = bottom_y_end - bottom_y_start
        bottom_step_1 = bottom_diff_x * abs(bottom_y_start)
        bottom_step_2 = bottom_x_start * abs(bottom_diff_y)
        bottom_value_1 = bottom_y_start - bottom_y_end
        bottom_value_2 = bottom_x_start - bottom_x_end

        bottom_line_distance_diff = []
        bottom_line_procent_diff = []

        # print('last price', self.df.Close[-1])
        # print('top line', self.top_new_line_end[1])
        # print('bottom line', self.bottom_new_line_end[1])
        procent_for_top_line = self.df.Close[-1] * 100 / self.top_new_line_end[1]
        top_diff_procent = 100 - procent_for_top_line
        procent_for_bottom_line = self.bottom_new_line_end[1] * 100 / self.df.Close[-1]
        bottom_diff_procent = 100 - procent_for_bottom_line

        for i in range(20 + 1):
            if i == 0:
                continue

            x_find = len(self.df.values) - i
            # x_find = len(self.df.values)
            y_find = self.df.Close[- i]
            # y_find = self.df.Close[-1]
            top_result = (top_step_1 + top_step_2)
            bottom_result = (bottom_step_1 + bottom_step_2)
            # Значення росте. Якщо ціна ближче до лінії, значення збільшується, поки не стане 0. 0 і менше означає
            # перетин

            top_result_for_top_line = (abs(top_value_1) * x_find + abs(top_value_2) * y_find)
            bottom_resulr_for_bottom_line = (abs(bottom_value_1) * x_find + abs(bottom_value_2) * y_find)
            y_price_list.append(y_find)
            x_date_list.append(x_find)
            top_line_distance_diff.append(top_result - top_result_for_top_line)
            top_line_procent_diff.append(100 - (top_result_for_top_line * 100 / top_result))

            bottom_line_distance_diff.append(bottom_result - bottom_resulr_for_bottom_line)
            bottom_line_procent_diff.append(100 - (bottom_resulr_for_bottom_line * 100 / bottom_result))

        value = proof_period + 1
        plus_near_line_value_list = []
        minus_near_line_value_list = []
        top_range_of_search = top_line_procent_diff[:value]
        bot_range_of_search = bottom_line_procent_diff[:value]
        # bot_range_of_search = [-13.753399985366173, -14.521852804071685, -14.348882677775933, -9.098132105077667,
        #                        -9.690305906225916, -9.495370780859488]
        # Top line
        for i in top_range_of_search:
            if i > 0:
                plus_near_line_value_list.append(i)

        for i in bot_range_of_search:
            if i < 0:
                minus_near_line_value_list.append(i)

        top_index = top_range_of_search.index(min(top_range_of_search))
        bot_index = bot_range_of_search.index(max(bot_range_of_search))


        if self.checkBox_line.isChecked():
            # Запис значення [' '] щоб список був пустим якщо жодна перевірка не пройде
            lines_signal_list = ['Neutral']
            self.label_lines_ansver.setText('Neutral')

        if min(top_range_of_search) < near_line:
            for i in range(len(top_range_of_search)):
                if top_index - i <= 0:
                    continue
                if top_range_of_search[top_index - i - 1] > top_range_of_search[top_index - i]:
                    proof_top += 1
                    if proof_top >= proof_period:
                        self.label_lines_ansver.setText('The price bounced off the resistance line')
                        lines_signal_list = ['Sell']
                else:
                    self.label_lines_ansver.setText('Neutral')
                    break
        else:
            print('Немає данних для ТОП')

        if abs(max(bot_range_of_search)) < near_line:
            for i in range(len(bot_range_of_search)):
                if bot_index - i <= 0:
                    continue
                if bot_range_of_search[bot_index - i] > bot_range_of_search[bot_index - i - 1]:
                    proof_bot += 1
                    if proof_bot >= proof_period:
                        self.label_lines_ansver.setText('The price bounced off the support line')
                        lines_signal_list = ['Buy']
                else:
                    self.label_lines_ansver.setText('Neutral')
                    break
        else:
            print('Немає данних для БОТ')
        #     Підтвердження відскоку

        find_minus_value_func_line = []
        find_minus_index_func_line = []
        find_plus_value_func_line = []
        find_plus_index_func_line = []

        top_line_procent_diff.reverse()
        bottom_line_procent_diff.reverse()

        print(top_line_procent_diff, 'Top line procent diff')
        print(bottom_line_procent_diff, 'Bot line procent diff')
        # 4 Функція пошуку негативного числа після якого ряд чисел позитивний

        def find_minus_value_func(values):
            for i in range(len(values) - proof_period):
                if values[i] > 0:
                    continue

                flag = True
                for n in range(1, proof_period + 1):
                    if values[i + n] < 0:
                        flag = False
                        break
                if flag:
                    find_minus_value_func_line.append(values[i])
                    find_minus_index_func_line.append(i)

        find_minus_value_func(bottom_line_procent_diff)

        def if_value_after_is_positive_func_line():
            if len(find_minus_index_func_line) > 0:
                marker = 'Down'
                for m in bottom_line_procent_diff[find_minus_index_func_line[-1] + 1:]:
                    if m < 0:
                        marker = 'Neutral'
                return marker
            else:
                print('Немає данних if_value_after_is_positive_func_line')

        # 1 Функція пошуку позитивного числа після якого ряд негативних чисел
        def find_plus_value_func(values):
            for i in range(len(values) - proof_period):

                if values[i] < 0:
                    continue

                flag = True
                for n in range(1, proof_period + 1):
                    if values[i + n] > 0:
                        flag = False
                        break
                if flag:
                    find_plus_value_func_line.append(values[i])
                    find_plus_index_func_line.append(i)

        find_plus_value_func(top_line_procent_diff)

        def if_value_after_is_negative_func_line():
            if len(find_plus_index_func_line) > 0:
                marker = 'Up'
                for m in top_line_procent_diff[find_plus_index_func_line[-1] + 1:]:
                    if m > 0:
                        marker = 'Neutral'
                return marker
            else:
                print('Немає данних if_value_after_is_negative_func_line')

        # Перевірки

        if near_line >= top_diff_procent >= 0 and top_diff_procent < bottom_diff_procent:
            self.label_lines_ansver.setText('Price near Line of resistance')
            lines_signal_list = ['Sell']

        if near_line >= bottom_diff_procent >= 0 and bottom_diff_procent < top_diff_procent:
            self.label_lines_ansver.setText('Price near support line')
            lines_signal_list = ['Buy']

        if top_diff_procent < 0 and abs(top_diff_procent) < near_line:
            self.label_lines_ansver.setText('Above the resistance line (UP)')
            lines_signal_list = []

        if bottom_diff_procent < 0 and abs(bottom_diff_procent) < near_line:
            self.label_lines_ansver.setText('Below the support line (DOWN)')
            lines_signal_list = []

        if if_value_after_is_positive_func_line == 'Down':
            self.label_lines_ansver.setText('The support line has been broken (DOWN)')
            lines_signal_list = ['Sell']

        if if_value_after_is_negative_func_line == 'Up':
            self.label_lines_ansver.setText('The resistance line has been broken(UP)')
            lines_signal_list = ['Buy']

        # Запис списку, щоб потім можна було з ним працювати поза функцією
        self.main_signal_lines = lines_signal_list

    def ema_func(self):
        signal_ema_list = []
        self.label_trend_direction_ansver.setText('N/D')
        self.label_trend_ratio_ansver.setText('N/D')
        self.ema200 = self.df.Close.ewm(span=200).mean()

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
            if self.df['Close'][-1] < self.ema200[-1]:
                self.label_trend_direction_ansver.setText('Down')
                signal_ema_list.append('Sell')
            else:
                self.label_trend_direction_ansver.setText('UP')
                signal_ema_list.append('Buy')

        trend_ratio = round(pos * 100 / size, 2)
        str_trend_ration = str(trend_ratio)
        self.label_trend_ratio_ansver.setText(str_trend_ration)

        if self.if_use_ema == 'True':
            ema_func_check()

        # Запис списку, щоб потім можна було з ним працювати поза функцією
        self.main_signal_ema = signal_ema_list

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

    def main_signal_func(self):
        main_signal_list = []
        main_marker = None

        for i in self.main_signal_ema:
            main_signal_list.append(i)

        for i in self.main_signal_macd:
            main_signal_list.append(i)

        for i in self.main_signal_rsi:
            main_signal_list.append(i)

        for i in self.main_signal_lines:
            main_signal_list.append(i)

        buy_marker = None
        sell_marker = None
        neutral_marker = None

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

        if sell_marker is None and buy_marker is None:
            self.label_main_signal.setText('Neutral')

        print(main_signal_list)
        print(sell_marker, 'sell marker')
        print(buy_marker, 'buy marker')

    def standrt_setting(self):
        self.horizontalSlider_macd.setValue(10)
        self.horizontalSlider_rsi.setValue(14)
        self.spinBox_macd_12ema.setValue(12)
        self.spinBox_macd_26ema.setValue(26)
        self.spinBox_sigan_line.setValue(9)
        self.spinBox_period.setValue(1)
        self.spinBox_overbought.setValue(70)
        self.spinBox_oversold.setValue(30)
        self.comboBox_interval.setCurrentText('1d')
        self.comboBox_period.setCurrentText('y')
        self.comboBox_top_line_price.setCurrentText('High')
        self.comboBox_bottom_line_price.setCurrentText('Low')


if __name__ == '__main__':
    app = QApplication(sys.argv)
    myWin = MyWindow()
    myWin.show()
    sys.exit(app.exec_())
