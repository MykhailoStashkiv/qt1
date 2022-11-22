find_minus_index = []
find_minus_value = []

find_plus_value = []
find_plus_index = []

macd_value = [-1, -2, -3, -4, -5, -6, -7, 8, 19, 10, 11, 12, 2, 11, 10, 9, 9, 10, 11, 12, 13, 1]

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
    for m in macd_value[find_plus_index[-1]+1:]:
        if m > 0:
            marker = False
    return marker


# 3 Функція перевірки Чи ряд чисел ДО також є позитивним

def if_value_before_is_positive():
    marker = True
    n = find_plus_index[-1]
    for m in range(proof_a_macd_trend_before+1):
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
    for m in macd_value[find_minus_index[-1]+1:]:
        if m < 0:
            marker = False
    return marker


# 6 Функція перевірки чи числа ДО також є негативними

def if_value_before_is_negative():
    marker = True
    n = find_minus_index[-1]
    for m in range(proof_a_macd_trend_before+1):
        if macd_value[n - m] > 0:
            marker = False
    return marker


# print('Список позитивних чисел після який йдуть негативні', find_plus_value)
# print('Індекси цих чисел', find_plus_index)
# print('Чи числа ДО також є позитивними?', if_value_before_is_positive())
# print('Чи всі числа пілся є негативними?', if_value_after_is_negative())
print('Список негативних чисел після якого йдуть позитивні', find_minus_value)
print('Індекси цих чисел', find_minus_index)
print('Чи числа ДО також є негативними?', if_value_before_is_negative())
print('Чи після нього всі позитивні?', if_value_after_is_positive())
