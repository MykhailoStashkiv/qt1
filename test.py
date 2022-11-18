test_value = [8, 7, 6, 5, 4, 3, 2, 1, 0, -1, -2, -3, 1, 2, 3, 4, 5, 8, 9, 10]

positive_value = []
negative_value = []
size = 3
signal_buy = []
signal_sell = []

for i in range(len(test_value) - size):
    while test_value[i] < test_value[i + 1]:
        positive_value.append(test_value[i])
        if len(positive_value) >= size:
            signal_buy.append(test_value[i])
            positive_value = []

            break

        # else:
        #     negative_value.append([test_value[i]])
        #     if len(negative_value) > size:
        #         signal_sell.append(test_value[i])
        #         negative_value = []

# print(signal_buy[:-size])
# print(signal_sell)


