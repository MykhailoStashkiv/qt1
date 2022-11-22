import sys
from PyQt5.QtWidgets import QApplication, QGridLayout, QMainWindow, QGraphicsView, QComboBox, QLabel

import test
from config import Config
from MainWindow import *
import finplot as fplt
import yfinance
import numpy as np
import matplotlib.pyplot as plt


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


class MyWindow(QMainWindow, Ui_MainWindow):
    def __init__(self, *args, **kwargs):
        super(MyWindow, self).__init__(*args, **kwargs)
        self.proof_period_after_macd = None
        self.proof_period_before_macd = None
        self.period_rsi = None
        self.oversold = None
        self.overbought = None
        self.proof = None

        self.main_macd_signal = None
        self.main_rsi_signal = None

        self.price_choise_value_bottom = None
        self.price_choise_text_bottom = None
        self.price_choise_value_top = None
        self.price_choise_text_top = None
        self.rv_number_candles = None
        self.rv_price_choise = None
        self.top_trend_line_use = True
        self.bottom_trend_line_use = True
        self.setupUi(self)
        self.pushButton_show_graph.clicked.connect(self.add_line)
        self.pushButton_test.clicked.connect(self.check_rsi)
        self.pushButton_test.clicked.connect(self.check_macd)
        self.pushButton_test.clicked.connect(self.buy_or_sell_points)
        self.pushButton_test.clicked.connect(self.test)
        self.pushButton_add_company.clicked.connect(self.add_to_list)
        self.pushButton_del_company.clicked.connect(self.del_from_file)

        self.horizontalSlider_top_line.valueChanged.connect(self.slider_value_set_text)
        self.horizontalSlider_bottom_line.valueChanged.connect(self.slider_value_set_text)
        self.horizontalSlider_rv_num_candles.valueChanged.connect(self.slider_value_set_text)
        self.horizontalSlider_macd.valueChanged.connect(self.slider_value_set_text)
        self.horizontalSlider_rsi.valueChanged.connect(self.slider_value_set_text)
        self.horizontalSlider_macd_before.valueChanged.connect(self.slider_value_set_text)

        self.pushButton_relative_value.clicked.connect(self.relative_value_bottom)
        self.pushButton_macd_standart_setting.clicked.connect(self.standrt_setting)
        self.checkBox_top_trend_line.stateChanged.connect(self.if_use_top_line)
        self.checkBox_botto_trend_line.stateChanged.connect(self.if_use_bottom_line)
        self.config = Config()

        revative_value_trend = ['Maximum', 'Minimum']
        for i in revative_value_trend:
            self.comboBox_rv_trend.addItem(i)

        revative_value_price = ['Open', 'Close', 'High', 'Low']
        for i in revative_value_price:
            self.comboBox_rv_price.addItem(i)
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
        self.horizontalSlider_rv_num_candles.setValue(self.config.rv_number_candles)
        self.comboBox_rv_trend.setCurrentText(self.config.rv_trend)
        self.horizontalSlider_top_line.setValue(self.config.top_line_slider)
        self.horizontalSlider_bottom_line.setValue(self.config.bottom_line_slider)

        def save_cfg():
            self.config.favorite_company_name = self.lineEdit_ticker_name.text()
            self.config.period_value = self.spinBox_period.value()
            self.config.interval_text = self.comboBox_period.currentText()
            self.config.interval = self.comboBox_interval.currentText()
            self.config.rv_price_choise = self.comboBox_rv_price.currentText()
            self.config.rv_number_candles = self.horizontalSlider_rv_num_candles.value()
            self.config.rv_trend = self.comboBox_rv_trend.currentText()
            self.config.top_line_slider = self.horizontalSlider_top_line.value()
            self.config.bottom_line_slider = self.horizontalSlider_bottom_line.value()
            # self.checkBox_relative_value.setChecked(False)
            self.config.update()

        self.spinBox_period.valueChanged.connect(save_cfg)
        self.comboBox_period.currentIndexChanged.connect(save_cfg)
        self.comboBox_interval.currentTextChanged.connect(save_cfg)
        self.comboBox_favorite_company.currentTextChanged.connect(save_cfg)
        self.comboBox_rv_price.currentTextChanged.connect(save_cfg)
        self.horizontalSlider_rv_num_candles.valueChanged.connect(save_cfg)
        self.comboBox_rv_trend.currentTextChanged.connect(save_cfg)
        self.horizontalSlider_top_line.valueChanged.connect(save_cfg)
        self.horizontalSlider_bottom_line.valueChanged.connect(save_cfg)

        self.company_name = self.comboBox_favorite_company.currentText()
        self.get_period = str(self.spinBox_period.value()) + self.comboBox_period.currentText()
        self.get_interval = self.comboBox_interval.currentText()
        self.df = yfinance.download(self.company_name, period=self.get_period, interval=self.get_interval)
        # self.df = yfinance.download(self.company_name, period=self.get_period, interval=self.get_interval)

        self.rsi_tendetion_signal = 'Neutral'
        self.rsi_position_signal = 'Neutral'
        self.macd_tendetion_signal = 'Neutral'
        self.macd_position_signal = 'Neutral'
        self.macd_cross_signal = 'Neutral'


    def buy_or_sell_points(self):
        buy_points = 0
        sell_points = 0
        neutral_points = 0
        if self.rsi_tendetion_signal == 'Buy':
            buy_points += 1
        if self.rsi_tendetion_signal == 'Sell':
            sell_points += 1
        if self.rsi_tendetion_signal == 'Neutral':
            neutral_points += 1
        if self.rsi_position_signal == 'Buy':
            buy_points += 1
        if self.rsi_position_signal == 'Sell':
            sell_points += 1
        if self.rsi_position_signal == 'Neutral':
            neutral_points += 1
        if self.macd_tendetion_signal == 'Buy':
            buy_points += 1
        if self.macd_tendetion_signal == 'Sell':
            sell_points += 1
        if self.macd_tendetion_signal == 'Neutral':
            neutral_points += 1
        if self.macd_position_signal == 'Buy':
            buy_points += 1
        if self.macd_position_signal == 'Sell':
            sell_points += 1
        if self.macd_position_signal == 'Neutral':
            neutral_points += 1
        if self.macd_cross_signal == 'Buy':
            buy_points += 1
        if self.macd_cross_signal == 'Sell':
            sell_points += 1
        if self.macd_cross_signal == 'Neutral':
            neutral_points += 1

        self.label_buy_points.setText(str(buy_points))
        print('Buy points', buy_points, self.company_name)
        self.label_sell_points.setText(str(sell_points))
        print('Sell points', sell_points, self.company_name)
        self.label_neutral_points.setText(str(neutral_points))
        print('Neutral points', neutral_points, self.company_name)

        self.marker = 'On'

    def test(self):
        company_list = ["TSLA", "AAPL", "AMZN", "TWTR"]
        for i in company_list:
            self.company_name = i
            self.check_macd()
            self.buy_or_sell_points()

    #    Змінні
    def get_input_setting(self):
        if self.marker == 'On':
            self.company_name = self.comboBox_favorite_company.currentText()

        self.get_period = str(self.spinBox_period.value()) + self.comboBox_period.currentText()
        self.get_interval = self.comboBox_interval.currentText()
        self.df = yfinance.download(self.company_name, period=self.get_period, interval=self.get_interval)
        self.rv_price_choise = price_choise(self.comboBox_rv_price.currentText())
        self.rv_number_candles = self.horizontalSlider_rv_num_candles.value()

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

    def rmax(self):
        return self.relative_max_func(self.horizontalSlider_top_line.value(), self.price_choise_value_top)

    def rmin(self):
        return self.relative_min_func(self.horizontalSlider_bottom_line.value(), self.price_choise_value_bottom)

    def show_log_text(self):
        print('Changes saved TEST')
        self.textBrowser_message.append('test')

    def slider_value_set_text(self):
        macd_proof = str(self.horizontalSlider_macd.value())
        top = str(self.horizontalSlider_top_line.value())
        bottom = str(self.horizontalSlider_bottom_line.value())
        rv = str(self.horizontalSlider_rv_num_candles.value())
        rsi = str(self.horizontalSlider_rsi.value())
        before = str(self.horizontalSlider_macd_before.value())
        self.label_top_line.setText(top + ' Candles')
        self.label_bottom_line.setText(bottom + ' Candles')
        self.label_rv.setText(rv + " Candles")
        self.label_macd_slider.setText(macd_proof + ' Period')
        self.label_rsi.setText(rsi + ' Period')
        self.label_before.setText('Proof priod "Before" ' + before)

    def add_to_list(self):
        tiker_name_input = self.lineEdit_ticker_name.text()
        error_add = 'The item {} already exists'.format(tiker_name_input)
        success_add = 'The item {} is added'.format(tiker_name_input)
        if tiker_name_input in self.config.favorite_company_list:
            self.textBrowser_message.append(error_add)
        else:
            self.textBrowser_message.append(success_add)
            self.comboBox_favorite_company.addItem(tiker_name_input)
            self.config.favorite_company_list.append(tiker_name_input)
            self.config.update()

    def del_from_file(self):
        selected_items = self.comboBox_favorite_company.currentText()
        error_del = 'List is empty'
        success_del = 'The item {} is deleted'.format(selected_items)
        index_item = self.comboBox_favorite_company.findText(self.comboBox_favorite_company.currentText())
        if len(self.config.favorite_company_list) <= 0:
            self.textBrowser_message.append(error_del)
        else:
            self.textBrowser_message.append(success_del)
            self.comboBox_favorite_company.removeItem(index_item)
            self.config.favorite_company_list.pop(index_item)
            self.config.update()

    def relative_value_bottom(self):
        self.get_input_setting()
        trend = self.comboBox_rv_trend.currentText()
        tool_name = 'Revative {}'.format(trend)
        self.textBrowser_message.append('Candles: {}, Rrice: {} '
                                        .format(tool_name, self.rv_number_candles, self.rv_price_choise))
        #     Перевірка. Відносні Мінімум чи Максимум?
        if trend == 'Maximum':
            self.relative_max_func(self.rv_number_candles, self.rv_price_choise)
        else:
            self.relative_min_func(self.rv_number_candles, self.rv_price_choise)

    def relative_max_func(self, size, price_choise_value):
        df = self.df

        def get_price_list():
            max_list = list()
            list_size = len(df.index)
            for i_max in range(list_size):
                max_list.append(df.values[i_max][price_choise_value])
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
        self.get_input_setting()
        df = self.df

        def get_price_list():
            max_list = list()
            list_size = len(df.index)
            for i_min in range(list_size):
                max_list.append(df.values[i_min][price_choise_value])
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
            print('Top True')
            self.horizontalSlider_top_line.setEnabled(True)
            self.comboBox_top_line_price.setEnabled(True)
        else:
            self.top_trend_line_use = False
            print('Top False')
            self.horizontalSlider_top_line.setEnabled(False)
            self.comboBox_top_line_price.setEnabled(False)

    def if_use_bottom_line(self):
        if self.checkBox_botto_trend_line.isChecked():
            self.bottom_trend_line_use = True
            print('Bottom True')
            self.horizontalSlider_bottom_line.setEnabled(True)
            self.comboBox_bottom_line_price.setEnabled(True)

        else:
            self.bottom_trend_line_use = False
            print('Bottom False')
            self.horizontalSlider_bottom_line.setEnabled(False)
            self.comboBox_bottom_line_price.setEnabled(False)

    # Функція додавання лінії на графік
    def add_line(self):
        self.get_input_setting()
        one_ema = self.spinBox_macd_12ema.value()
        two_ema = self.spinBox_macd_26ema.value()
        signal_line = self.spinBox_sigan_line.value()

        # rmax = self.relative_max_func(self.horizontalSlider_top_line.value(), self.price_choise_value_top)
        # rmin = self.relative_min_func(self.horizontalSlider_bottom_line.value(), self.price_choise_value_bottom)
        df = self.df
        ax, ax2, axv = fplt.create_plot(self.company_name, rows=3)
        macd = df.Close.ewm(span=one_ema).mean() - df.Close.ewm(span=two_ema).mean()
        signal = macd.ewm(span=signal_line).mean()
        df['macd_diff'] = macd - signal
        fplt.volume_ocv(df[['Open', 'Close', 'macd_diff']], ax=ax2, colorfunc=fplt.strength_colorfilter)
        fplt.plot(macd, ax=ax2, legend='MACD')
        fplt.plot(signal, ax=ax2, legend='Signal')
        # fplt.candle_bull_color = fplt.candle_bear_color = '#000'
        # fplt.volume_bull_color = fplt.volume_bear_color = '#333'
        fplt.candle_bull_body_color = fplt.volume_bull_body_color = '#fff'
        fplt.candlestick_ochl(df[['Open', 'Close', 'High', 'Low']], ax=ax)
        axo = ax.overlay()
        fplt.volume_ocv(df[['Open', 'Close', 'Volume']], ax=axo)
        fplt.plot(df.Volume.ewm(span=24).mean(), ax=axo, color=1)

        # if self.trend_line_use:
        if self.top_trend_line_use:
            def get_y_coord_max(a, b, x):
                m = (a[1] - b[1]) / (a[0] - b[0])
                y = m * (x - a[0]) + a[1]
                return y

            def get_max_y_coord(values):
                max_coords = (0, 0)
                for value in values:
                    if value[1] > max_coords[1]:
                        max_coords = value
                return max_coords

            diff = df.Close.diff().values
            gains = diff
            losses = -diff
            with np.errstate(invalid='ignore'):
                gains[(gains < 0) | np.isnan(gains)] = 0.0
                losses[(losses <= 0) | np.isnan(losses)] = 1e-10  # we don't want divide by zero/NaN
            n = self.period_rsi
            m = (n - 1) / n
            ni = 1 / n
            g = gains[n] = np.nanmean(gains[:n])
            l = losses[n] = np.nanmean(losses[:n])
            gains[:n] = losses[:n] = np.nan
            for i, v in enumerate(gains[n:], n):
                g = gains[i] = ni * v + m * g
            for i, v in enumerate(losses[n:], n):
                l = losses[i] = ni * v + m * l
            rs = gains / losses
            df['rsi'] = 100 - (100 / (1 + rs))
            df.rsi.plot(ax=axv, legend='RSI')
            fplt.set_y_range(10, 100, ax=axv)
            fplt.add_band(30, 70, ax=axv)
            top_line_start = (self.rmax()[0][0], self.rmax()[0][1])
            top_line_end = get_max_y_coord(self.rmax()[1:])
            x_top = len(df.values)
            y_top = get_y_coord_max(top_line_start, top_line_end, x_top)
            top_new_line_end = (x_top, y_top)
            fplt.add_line(top_line_start, top_new_line_end)
            # fplt.add_line(top_line_end, (top_line_end[0], top_line_end[1]+10))
            # print(f'Координати верхньої лінії Start{top_line_start}, End{top_line_end}')

        if self.bottom_trend_line_use:
            def get_y_coord_min(a, b, x):
                m = (a[1] - b[1]) / (a[0] - b[0])
                y = m * (x - a[0]) + a[1]
                return y

            def get_min_y_coord(values):
                min_coords = (0, 0)
                for value in values:
                    if value[1] > min_coords[1]:
                        min_coords = value
                return min_coords

            # Побудова верхньої лінії
            # Побудова нижньої лінії
            bottom_line_start = (self.rmin()[0][0], self.rmin()[0][1])
            bottom_line_end = get_min_y_coord(self.rmin()[1:])
            x_bottom = len(df.values)
            y_bottom = get_y_coord_min(bottom_line_start, bottom_line_end, x_bottom)
            bottom_new_line_end = (x_bottom, y_bottom)
            fplt.add_line(bottom_line_start, bottom_new_line_end)
        fplt.show()

    #   Побудова лінії тренду

    def check_macd(self):
        global if_value_after_is_negative
        self.get_input_setting()
        one_ema = self.spinBox_macd_12ema.value()
        two_ema = self.spinBox_macd_26ema.value()
        signal_line = self.spinBox_sigan_line.value()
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

        # Функція пошуку тенденції для значень  MACD
        def macd_tendetion(points):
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
        try:
            def if_value_after_is_negative():
                marker = True
                for m in macd_value[find_plus_index[-1] + 1:]:
                    if m > 0:
                        marker = False
                return marker
        except:
            self.textBrowser_message.append('Error function: if_value_after_is_negative List too short')

        # 3 Функція перевірки Чи ряд чисел ДО також є позитивним

        def if_value_before_is_positive():
            marker = True
            n = find_plus_index[-1]
            for m in range(proof_a_macd_trend_before + 1):
                if macd_value[n - m] < 0:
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
            n = find_minus_index[-1]
            for m in range(proof_a_macd_trend_before + 1):
                if macd_value[n - m] > 0:
                    marker = False
            return marker

        #     Де MACD і Signal line?

        average = (macd[-1] + signal[-1]) / 2
        average_min = (min(macd) + min(signal)) / 2
        average_max = (max(macd) + max(macd)) / 2

        procent_negativ = self.oversold * average_min / 100
        procent_positiv = self.overbought * average_max / 100

        # Функція перевірки положення ліній

        # Перевірки
        self.label_macd_cross_ansver.setText('Neutral')
        self.label_macd_value_tendetion_ansver.setText('Neutral')
        self.label_where_macd_ansver.setText('Netural')

        macd_position_signal = 'Neutral'
        macd_tendetion_signal = 'Neutral'
        macd_cross_signal = 'Neutral'

        if average > procent_positiv:
            self.label_where_macd_ansver.setText('MACD Overbough (Sell)')
            macd_position_signal = 'Sell'
        if average < procent_negativ:
            self.label_where_macd_ansver.setText('MACD Oversold (Buy)')
            macd_position_signal = 'Buy'

        if if_value_after_is_negative() and if_value_before_is_positive():
            self.label_macd_cross_ansver.setText('MACD Cross Down (Sell)')
            macd_cross_signal = 'Sell'

        if if_value_after_is_positive() and if_value_before_is_negative():
            self.label_macd_cross_ansver.setText('MACD Cross Up (Buy)')
            macd_position_signal = 'Buy'

        if macd_tendetion(macd_value)[-1][0] < macd_tendetion(macd_value)[-1][-1]:
            self.label_macd_value_tendetion_ansver.setText('Value rising (Buy)')
            macd_tendetion_signal = 'Buy'
        else:
            self.label_macd_value_tendetion_ansver.setText('Value falling (Sell)')
            macd_tendetion_signal = 'Sell'

        self.macd_position_signal = macd_position_signal
        self.macd_tendetion_signal = macd_tendetion_signal
        self.macd_cross_signal = macd_cross_signal
        #     Функція узагальнення інформації

    def check_rsi(self):
        self.get_input_setting()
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
        l = losses[n] = np.nanmean(losses[:n])
        gains[:n] = losses[:n] = np.nan
        for i, v in enumerate(gains[n:], n):
            g = gains[i] = ni * v + m * g
        for i, v in enumerate(losses[n:], n):
            l = losses[i] = ni * v + m * l
        rs = gains / losses
        rsi = (100 - (100 / (1 + rs[-1])))
        list_rsi = (100 - (100 / (1 + rs[-self.proof_period_before_macd:])))

        # Функція знаходження тенденції RSI значень
        def rsi_tendetion(points):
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

        # Перевірки
        rsi_tendetion_signal = 'Neutral'
        rsi_position_signal = 'Neutral'

        self.label_where_rsi_ansver.setText('Neutral')
        self.label_tendetion_rsi_ansver.setText('Neutral')

        if rsi_tendetion(list_rsi)[-1][0] < rsi_tendetion(list_rsi)[-1][-1]:
            self.label_tendetion_rsi_ansver.setText('RSI Value rising (Buy)')
            rsi_tendetion_signal = 'Buy'
        else:
            self.label_tendetion_rsi_ansver.setText('RSI Value falling (Sell)')
            rsi_tendetion_signal = 'Sell'

        if rsi > self.overbought:
            self.label_where_rsi_ansver.setText('RSI in Overbought zone (Sell)')
            rsi_position_signal = 'Sell'
        if rsi < self.oversold:
            self.label_where_rsi_ansver.setText('RSI in Oversold zone (Buy)')
            rsi_position_signal = 'Buy'

        self.rsi_position_signal = rsi_position_signal
        self.rsi_tendetion_signal = rsi_tendetion_signal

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


# Функція для перевірки. Чи досягає ціна лінії тренду \ Чи знаходиться ціна в "Зоні лінії тренду"
if __name__ == '__main__':
    app = QApplication(sys.argv)
    myWin = MyWindow()
    myWin.show()
    sys.exit(app.exec_())
