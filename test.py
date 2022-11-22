import numpy as np
import matplotlib.pyplot as plt

# vals = [10, 9, 8, 7, 8, 7, 6, 5, 4, 3, 4, 5, 3, 2, 0, 5, 6, 7, 14]
#
#
# def split(points):
#     res = list()
#
#     tmp = list()
#     prev = points[0]
#     direction = ''
#     for curr in points[1:]:
#         tmp.append(prev)
#         if not direction:
#             direction = 'up' if curr > prev else 'down'
#
#         if direction == 'up' and curr < prev or direction == 'down' and curr > prev:
#             direction = (lambda d: 'down' if d == 'up' else 'up')(direction)
#             res.append(tmp)
#             tmp = list()
#             tmp.append(prev)
#
#         prev = curr
#
#     tmp.append(prev)
#     res.append(tmp)
#     return res
#
#
# print(split(vals)[-1][0])
# print(split(vals))
#
# if split(vals)[-1][0] < split(vals)[-1][-1]:
#     print('Up last')
# else:
#     print('Down last')
#
#


#
# if __name__ == '__main__':
#
#     vals = [10, 9, 8, 7, 8, 7, 6, 5, 4, 3, 4, 5, 3, 2, 0, 5, 6, 7, 14]
#     x = list(range(1, len(vals) + 1))
#
#     spl_vals = split(vals)
#     print(spl_vals)
#
#     fig, ax = plt.subplots(figsize=(5, 2.7), layout='constrained')
#     ax.plot(vals, label='Звичайні дані', color='blue')
#
#     last_seq_len = len(spl_vals[-1])
#     x_trend = x[len(x) - last_seq_len - 1:-1]
#     ax.plot(x_trend, spl_vals[-1], label='Остання послідовність', color='orange')
#
#     z = np.polyfit(x_trend, spl_vals[-1], 1)
#     p = np.poly1d(z)
#     plt.plot(x_trend, p(x_trend), "r--", label='Лінія тренду')
#     print(f'Координати Y лінії тренду: {p(x_trend)}')
#     print(x_trend)
#     print(p(x_trend))
#     ax.legend()
#     plt.show()