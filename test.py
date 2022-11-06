import finplot as fplt
import yfinance


def absmax(data):
    am = []
    size = 2

    for i in range(len(data)):
        if size <= i < len(data) - size:
            check_status = True
            for step in range(1, size+1):
                if data[i] <= data[i+step] or data[i] <= data[i-step]:
                    check_status = False
                    break
            if check_status:
                am.append((i, data[i]))
    return am


def get_max_list(data_frame):
    max_list = list()

    list_size = len(data_frame.index)
    for i in range(list_size):
        max_list.append(data_frame.values[i][1])

    return max_list


# a - (Xa, Ya)
# b - (Bx, Yx)
# x - координати x шуканої точки
def get_y_coord(a, b, x):
    m = (a[1] - b[1]) / (a[0] - b[0])
    y = m * (x - a[0]) + a[1]
    return y


def is_candle_cross_line(line_start, line_end, candle):
    y_candle = candle[1]
    x_candle = candle[0]
    y_line = get_y_coord(line_start, line_end, x_candle)
    return y_candle > y_line


def get_max_y_coord(values):
    max_coords = (0, 0)
    for value in values:
        if value[1] > max_coords[1]:
            max_coords = value
    return max_coords


if __name__ == "__main__":
    df = yfinance.download('AAPL', period='10d', interval='1h')
    fplt.candlestick_ochl(df[['Open', 'Close', 'High', 'Low']])

    max_price_list = get_max_list(df)
    am = absmax(max_price_list)

    line_start = (am[0][0], am[0][1])
    line_end = get_max_y_coord(am[1:])
    x = len(df.values)
    y = get_y_coord(line_start, line_end, x)
    new_line_end = (x, y)

    line = fplt.add_line(line_start, new_line_end, color='#9900ff')
    fplt.show()