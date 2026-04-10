from glb import *
import json


class Config:
    def __init__(self):
        self.favorite_company_name = ''
        self.favorite_company_list = []
        self.period_value = 0
        self.interval_text = ''
        self.interval = ''
        self.rv_price_choise = ''
        self.rv_number_candles = 0
        self.rv_trend = ''
        self.top_line_slider = 0
        self.bottom_line_slider = 0
        self.watchlist_tickers = []
        self.load()

    def load(self):
        settings_path = f'{CFG_FOLDER}settings.cfg'
        try:
            with open(settings_path, 'r', encoding='utf-8') as file:
                self.favorite_company_name = file.readline().strip()
                self.period_value = int(file.readline() or 0)
                self.interval_text = file.readline().strip()
                self.interval = file.readline().strip()
                self.favorite_company_list = json.loads(file.readline() or '[]')
                self.rv_price_choise = file.readline().strip()
                self.rv_number_candles = int(file.readline() or 0)
                self.rv_trend = file.readline().strip()
                self.top_line_slider = int(file.readline().strip() or 0)
                self.bottom_line_slider = int(file.readline().strip() or 0)
                self.watchlist_tickers = json.loads(file.readline() or '[]')
        except (FileNotFoundError, json.JSONDecodeError, ValueError):
            self.update()

    def update(self):
        settings_path = f'{CFG_FOLDER}settings.cfg'
        with open(settings_path, 'w', encoding='utf-8') as file:
            file.write(self.favorite_company_name + '\n')
            file.write(str(self.period_value) + '\n')
            file.write(self.interval_text + '\n')
            file.write(self.interval + '\n')
            file.write(json.dumps(self.favorite_company_list) + '\n')
            file.write(self.rv_price_choise + '\n')
            file.write(str(self.rv_number_candles) + '\n')
            file.write(self.rv_trend + '\n')
            file.write(str(self.top_line_slider) + '\n')
            file.write(str(self.bottom_line_slider) + '\n')
            file.write(json.dumps(self.watchlist_tickers) + '\n')


if __name__ == '__main__':
    test_cfg = Config()
    test_cfg.favorite_company_name = 'MISHA'
