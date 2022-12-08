top_line_procent_diff = [4.42769150592548, -0.508470548601835, -0.3316954034634563, -1.1724841899847718, -2.545086277329105, -2.6698110830820525, -3.0876654558058902, -3.0700170596395964, -1.2559373132181264, -2.997034370847132, -3.645195703896647, -4.569733056864209, -3.5722130151041824, -2.7128809833031653, -6.099665805347769, -6.161580783667532, -6.499871781905341, -4.895160256796444, -3.0308326484284294, -2.5609343259251744]

bottom_line_procent_diff = [-5.966593577550384, -12.064380981960866, -11.787079410423388, -12.778532049962521, -14.433078519709639, -14.531703531683078, -14.99581847594881, -14.916924814294703, -12.598142562221739, -14.712148659774925, -15.463422883828443, -16.55929780391854, -15.25864672930868, -14.130296002717103, -18.296235365842975, -18.31654565913051, -18.681456648454613, -16.62372611430436, -14.24229208728272, -13.599508550362259]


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
