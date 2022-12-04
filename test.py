proof_range = 5
line_range = 7
distance_diff = [17.368453779648775, 10.608814567647869, 9.362017835471633, 6.005602652795602, 7.838598193702495, 10.196223444019992, 11.97301070107396, 10.345221298183489, 9.918002954804209, 11.894645064465792]


if min(distance_diff) < line_range and distance_diff.index(min(distance_diff)) <= proof_range:
    for i in range(distance_diff.index(min(distance_diff))):
        print(distance_diff.index(min(distance_diff)))
        if distance_diff[distance_diff.index(min(distance_diff)) - i]:
            print(distance_diff[distance_diff.index(min(distance_diff)) - (i + 1)])
            if



