top_line_procent_diff = [0.00000000000000000001, 1.997054651672991, 0.1000000000032, 1.4565510370375137,
                         0.21081364615621112, 0.26272746535991587, 0.8497050074144852, 2.0086325491238313, 1.7837991938538806]
bottom_line_procent_diff = [-14.753399985366173, -14.521852804071685, -14.348882677775933, -9.098132105077667, -9.690305906225916, -9.495370780859488]
 # Знаходимо найнище плюсове значення в діапазоні "Value"

value = 6
plus_near_line_value_list = []
minus_near_line_value_list = []
top_range_of_search = top_line_procent_diff[:value]
bot_range_of_search = bottom_line_procent_diff[:value]
line_range = 30

# Top line
for i in top_range_of_search:
    if i > 0:
        plus_near_line_value_list.append(i)

for i in bot_range_of_search:
    if i < 0:
        minus_near_line_value_list.append(i)

top_index = top_range_of_search.index(min(top_range_of_search))
bot_index = bot_range_of_search.index(max(bot_range_of_search))

top_marker = True
bot_marker = True

if min(top_range_of_search) < line_range:
    for i in range(len(top_range_of_search)):
        if top_index - i <= 0:
            continue
        if top_range_of_search[top_index - i - 1] < top_range_of_search[top_index - i]:
            top_marker = False

else:
    print('Немає данних для ТОП')

if abs(max(bot_range_of_search)) < line_range:
    for i in range(len(bot_range_of_search)):
        if bot_index - i <= 0:
            continue
        if bot_range_of_search[bot_index - i] > bot_range_of_search[bot_index - i -1]:
            print(bot_range_of_search[bot_index - i], bot_range_of_search[bot_index - i - 1])
            bot_marker = False

else:
    print('Немає данних для БОТ')

print(top_marker, 'top')
print(bot_marker, 'bot')
print(top_index, 'top index')
print(bot_index, 'bot index')
