value_near_line = [176.87639802631747]
proof_range = 7
distance_diff = [11106.0927246093634, 1927.8916979337955, 1920.4483616879006, 1279.9897255345422, 1222.0722219366871, 176.87639802631747, 220.43301552221237, 712.9176115337177, 1685.2784282483626, 1496.639244962993]
marker = True

for i in value_near_line:
    if distance_diff.index(i) <= proof_range:
        for i_q in range(distance_diff.index(i)):

            if distance_diff[distance_diff.index(i) - i_q] < distance_diff[distance_diff.index(i) - (i_q + 1)]:
                print(distance_diff[distance_diff.index(i) - (i_q + 1)])
            else:
                marker = False
                break

print(distance_diff)
print(marker)
