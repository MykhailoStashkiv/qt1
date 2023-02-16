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
        self.load()

    def load(self):
        with open(f'{CFG_FOLDER}settings.cfg', 'r') as file:
            try:
                self.favorite_company_name = file.readline().strip()
                self.period_value = int(file.readline())
                self.interval_text = file.readline().strip()
                self.interval = file.readline().strip()
                self.favorite_company_list = json.loads(file.readline())
                self.rv_price_choise = file.readline().strip()
                self.rv_number_candles = int(file.readline())
                self.rv_trend = file.readline().strip()
                self.top_line_slider = int(file.readline().strip())
                self.bottom_line_slider = int(file.readline().strip())
                print(self.favorite_company_list)
            except:
                print('Error')

    def update(self):
        file = open(f'{CFG_FOLDER}settings.cfg', 'w')
        file.write(self.favorite_company_name + '\n')
        file.write(str(self.period_value) + '\n')
        file.write(self.interval_text + '\n')
        file.write(self.interval + '\n')
        js = json.dumps(self.favorite_company_list)
        file.write(js + '\n')
        file.write(self.rv_price_choise + '\n')
        file.write(str(self.rv_number_candles) + '\n')
        file.write(self.rv_trend + '\n')
        file.write(str(self.top_line_slider) + "\n")
        file.write(str(self.bottom_line_slider) + "\n")
        file.close()


if __name__ == '__main__':
    test_cfg = Config()
    test_cfg.favorite_company_name = 'MISHA'
