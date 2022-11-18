test_value = [-1, 1, -2, 3, 40, -5, -6, -7, -8, 9, -10, 11, -12, -13]
size = 3

index_list = []
value_list = []

for i in range(len(test_value) - size):
    if test_value[i] < 0:
        continue

    flag = True
    for n in range(1, size+1):
        if test_value[i+n] > 0:
            flag = False
            break
    if flag:
        value_list.append(test_value[i])
        index_list.append(i)

print('value_list', value_list)
print('index_list', index_list)

