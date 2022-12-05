top_line_procent_diff = [0.00000000000000000001, 1.997054651672991, 0.1000000000032, 1.4565510370375137,
                         0.21081364615621112, 0.26272746535991587, 0.8497050074144852, -2.0086325491238313, 1.7837991938538806]

bottom_line_procent_diff = [-14.753399985366173, -14.521852804071685, 14.348882677775933, 9.098132105077667,
                            9.690305906225916, 9.495370780859488]

find_minus_value = []
find_minus_index = []
find_plus_value = []
find_plus_index = []
proof_period = 3


# 4 Функція пошуку негативного числа після якого ряд чисел позитивний
def find_minus_value_func(value):
    for i in range(len(value) - proof_period):
        if value[i] > 0:
            continue

        flag = True
        for n in range(1, proof_period + 1):
            if value[i + n] < 0:
                flag = False
                break
        if flag:
            find_minus_value.append(value[i])
            find_minus_index.append(i)


find_minus_value_func(bottom_line_procent_diff)

def if_value_after_is_positive(value):
    marker = True
    for m in value[find_minus_index[-1] + 1:]:
        if m < 0:
            marker = False
    return marker



print(find_minus_value)
print(if_value_after_is_positive(bottom_line_procent_diff))
