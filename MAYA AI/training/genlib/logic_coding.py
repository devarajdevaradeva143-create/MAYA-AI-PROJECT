"""Logic and coding samples with computed answers."""

from __future__ import annotations

from genlib.common import text_sample

LOGIC_CASES = []

# 1. Addition
for a, b in [(12, 7), (25, 14), (36, 9), (48, 23), (57, 16), (63, 28), (74, 19), (85, 11), (96, 27), (108, 34),
             (117, 26), (129, 38), (134, 49), (146, 25), (158, 37), (169, 18), (173, 46), (184, 29), (195, 33), (206, 47)]:
    LOGIC_CASES.append((
        f"{a} + {b} evlo da?",
        f"{a} + {b} = {a + b} da.",
    ))

# 2. Subtraction
for a, b in [(20, 7), (35, 12), (48, 19), (56, 23), (67, 28), (78, 35), (89, 41), (94, 26), (105, 37), (116, 48),
             (127, 39), (138, 51), (149, 62), (154, 27), (165, 38), (176, 49), (187, 58), (198, 69), (209, 73), (220, 84)]:
    LOGIC_CASES.append((
        f"{a} - {b} evlo da?",
        f"{a} - {b} = {a - b} da.",
    ))

# 3. Multiplication
for a, b in [(7, 8), (9, 6), (12, 11), (15, 4), (18, 5), (21, 3), (24, 7), (27, 8), (32, 6), (35, 9),
             (42, 4), (45, 7), (48, 5), (52, 3), (56, 8), (63, 6), (72, 4), (81, 9), (96, 7), (108, 5)]:
    LOGIC_CASES.append((
        f"{a} x {b} evlo da?",
        f"{a} x {b} = {a * b} da.",
    ))

# 4. Division
for b, q in [(4, 7), (5, 8), (6, 9), (7, 6), (8, 11), (9, 7), (10, 12), (11, 5), (12, 8), (13, 6),
             (14, 7), (15, 9), (16, 5), (17, 4), (18, 6), (19, 3), (20, 7), (21, 5), (22, 4), (25, 6)]:
    a = b * q
    LOGIC_CASES.append((
        f"{a} / {b} evlo da?",
        f"{a} / {b} = {q} da.",
    ))

# 5. Mixed: a + b * c
for a, b, c in [(5, 7, 2), (8, 6, 3), (12, 4, 5), (15, 3, 7), (18, 5, 2), (21, 4, 6), (24, 3, 8), (27, 2, 9), (30, 6, 4), (33, 5, 7),
                (36, 4, 3), (39, 2, 8), (42, 7, 5), (45, 3, 9), (48, 6, 2), (51, 4, 7), (54, 5, 3), (57, 2, 6), (60, 7, 4), (63, 3, 8)]:
    LOGIC_CASES.append((
        f"{a} + {b} x {c} evlo da?",
        f"First {b} x {c} = {b * c}. Apram {a} + {b * c} = {a + b * c} da.",
    ))

# 6. Mixed: a * b - c
for a, b, c in [(6, 7, 5), (8, 4, 9), (9, 5, 12), (10, 6, 15), (11, 3, 8), (12, 4, 17), (13, 5, 20), (14, 2, 11), (15, 6, 25), (16, 3, 19),
                (17, 4, 28), (18, 5, 31), (19, 2, 14), (20, 6, 37), (21, 3, 22), (22, 4, 41), (23, 5, 46), (24, 2, 17), (25, 6, 53), (26, 3, 29)]:
    LOGIC_CASES.append((
        f"{a} x {b} - {c} evlo da?",
        f"First {a} x {b} = {a * b}. Apram {a * b} - {c} = {a * b - c} da.",
    ))

# 7. Percentage
for pct, num in [(10, 150), (20, 250), (25, 400), (15, 200), (30, 300), (40, 500), (12, 600), (35, 700), (18, 900), (45, 1000),
                 (5, 1200), (50, 800), (60, 1500), (75, 2000), (80, 2500), (90, 3000), (22, 1100), (28, 1400), (33, 1800), (66, 2200)]:
    LOGIC_CASES.append((
        f"{num}-la {pct}% evlo da?",
        f"{num} x {pct}/100 = {num * pct // 100} da.",
    ))

# 8. Discount
for price, pct in [(500, 10), (800, 20), (1200, 25), (1500, 15), (2000, 30), (2500, 40), (3000, 10), (3500, 20), (4000, 25), (4500, 50),
                   (5000, 12), (5500, 18), (6000, 35), (6500, 45), (7000, 5), (7500, 22), (8000, 28), (8500, 33), (9000, 66), (10000, 75)]:
    discount = price * pct // 100
    LOGIC_CASES.append((
        f"₹{price}-ku {pct}% discount na final price evlo da?",
        f"Discount = {price} x {pct}/100 = ₹{discount}. Final price = ₹{price - discount} da.",
    ))

# 9. Average
for n1, n2, n3 in [(10, 20, 30), (15, 25, 35), (12, 18, 24), (20, 40, 60), (5, 15, 25), (30, 40, 50), (7, 14, 21), (11, 22, 33), (9, 18, 27), (16, 24, 32),
                   (25, 35, 45), (8, 16, 24), (13, 26, 39), (17, 34, 51), (19, 38, 57), (21, 42, 63), (23, 46, 69), (27, 54, 81), (29, 58, 87), (31, 62, 93)]:
    LOGIC_CASES.append((
        f"{n1}, {n2}, {n3} average evlo da?",
        f"Sum = {n1 + n2 + n3}. Average = {n1 + n2 + n3}/3 = {(n1 + n2 + n3) // 3} da.",
    ))

# 10. Speed
for speed, time in [(40, 2), (50, 3), (60, 4), (70, 5), (80, 2), (90, 3), (100, 4), (110, 5), (120, 2), (130, 3),
                    (45, 4), (55, 6), (65, 2), (75, 3), (85, 4), (95, 5), (105, 2), (115, 3), (125, 4), (135, 5)]:
    LOGIC_CASES.append((
        f"Train {speed} km/h speed-la {time} hours travel panna evlo distance da?",
        f"Distance = {speed} x {time} = {speed * time} km da.",
    ))

# 11. Work
for men1, days1, men2 in [(4, 12, 6), (5, 10, 10), (6, 8, 12), (3, 15, 5), (8, 6, 4), (10, 5, 15), (2, 20, 4), (12, 4, 6), (7, 9, 21), (9, 7, 3),
                          (4, 18, 8), (5, 16, 10), (6, 12, 9), (8, 10, 16), (10, 8, 5), (3, 24, 6), (12, 6, 8), (15, 4, 10), (2, 30, 5), (20, 3, 12)]:
    total = men1 * days1
    LOGIC_CASES.append((
        f"{men1} man {days1} days-la work mudippanga. {men2} man na evlo days da?",
        f"Total work = {men1} x {days1} = {total} man-days. {total}/{men2} = {total // men2} days da.",
    ))

# 12. Ratio
for amount, r1, r2 in [(300, 1, 2), (600, 2, 4), (900, 3, 6), (1200, 4, 8), (1500, 5, 10), (1800, 2, 7), (2100, 3, 4), (2400, 5, 7), (2700, 4, 5), (3000, 7, 8),
                       (3300, 2, 9), (3600, 5, 4), (3900, 6, 7), (4200, 3, 4), (4500, 4, 5), (4800, 5, 7), (5100, 8, 9), (5400, 4, 5), (5700, 2, 4), (6000, 5, 7)]:
    total = r1 + r2
    LOGIC_CASES.append((
        f"₹{amount}-a {r1}:{r2} ratio-la split pannina, first share evlo da?",
        f"Total parts = {r1} + {r2} = {total}. First share = {amount} x {r1}/{total} = ₹{amount * r1 // total} da.",
    ))

# 13. Simple interest
for p, r, t in [(1000, 10, 2), (2000, 5, 3), (3000, 8, 4), (4000, 6, 5), (5000, 12, 2), (6000, 7, 3), (7000, 9, 4), (8000, 10, 5), (9000, 4, 2), (10000, 8, 3),
                (12000, 6, 4), (15000, 5, 5), (18000, 10, 2), (20000, 7, 3), (25000, 8, 4), (30000, 9, 5), (35000, 4, 2), (40000, 6, 3), (45000, 5, 4), (50000, 10, 5)]:
    interest = p * r * t // 100
    LOGIC_CASES.append((
        f"₹{p} ku {r}% simple interest, {t} years na interest evlo da?",
        f"Interest = {p} x {r} x {t}/100 = ₹{interest} da.",
    ))

# 14. Unit conversion
for km in [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 12, 15, 18, 20, 25, 30, 40, 50, 75, 100]:
    LOGIC_CASES.append((
        f"{km} km-a meters-la maathu da.",
        f"{km} km x 1000 = {km * 1000} meters da.",
    ))

# 15. Profit
for cost, pct in [(100, 10), (200, 20), (300, 25), (400, 15), (500, 30), (600, 40), (700, 10), (800, 20), (900, 25), (1000, 50),
                  (1200, 12), (1500, 18), (1800, 35), (2000, 45), (2500, 5), (3000, 22), (3500, 28), (4000, 33), (4500, 66), (5000, 75)]:
    profit = cost * pct // 100
    LOGIC_CASES.append((
        f"₹{cost} cost-la {pct}% profit na selling price evlo da?",
        f"Profit = {cost} x {pct}/100 = ₹{profit}. Selling price = ₹{cost + profit} da.",
    ))


LOGIC_WRAPPERS = [
    "{q}",
    "Konjam sollu da: {q}",
]


def logic_samples(limit: int):
    count = 0
    for user, assistant in LOGIC_CASES:
        for wrapper in LOGIC_WRAPPERS:
            yield text_sample(wrapper.format(q=user), assistant)
            count += 1
            if count >= limit:
                return


# Coding tasks: (task description, function name, code, list of argument tuples)
CODING_TASKS = [
    (
        "String reverse",
        "reverse_string",
        "def reverse_string(s):\n    return s[::-1]",
        [("hello",), ("maya",), ("python",), ("madam",)],
    ),
    (
        "Palindrome check",
        "is_palindrome",
        "def is_palindrome(s):\n    return s == s[::-1]",
        [("madam",), ("hello",), ("racecar",), ("level",)],
    ),
    (
        "Vowels count",
        "count_vowels",
        'def count_vowels(s):\n    return sum(1 for ch in s.lower() if ch in "aeiou")',
        [("hello",), ("maya",), ("python",), ("education",)],
    ),
    (
        "Factorial",
        "factorial",
        "def factorial(n):\n    result = 1\n    for i in range(2, n + 1):\n        result *= i\n    return result",
        [(5,), (6,), (7,), (8,)],
    ),
    (
        "Fibonacci nth number",
        "fibonacci",
        "def fibonacci(n):\n    a, b = 0, 1\n    for _ in range(n):\n        a, b = b, a + b\n    return a",
        [(5,), (7,), (10,), (12,)],
    ),
    (
        "Prime check",
        "is_prime",
        "def is_prime(n):\n    if n < 2:\n        return False\n    for i in range(2, int(n ** 0.5) + 1):\n        if n % i == 0:\n            return False\n    return True",
        [(7,), (10,), (13,), (21,)],
    ),
    (
        "List sum",
        "sum_list",
        "def sum_list(numbers):\n    return sum(numbers)",
        [([1, 2, 3],), ([5, 10, 15],), ([2, 4, 6, 8],), ([7, 3, 9],)],
    ),
    (
        "List maximum",
        "find_max",
        "def find_max(numbers):\n    return max(numbers)",
        [([1, 5, 3],), ([10, 2, 8],), ([4, 4, 4],), ([-1, -5, -2],)],
    ),
    (
        "Second largest",
        "second_largest",
        "def second_largest(numbers):\n    unique = sorted(set(numbers), reverse=True)\n    return unique[1] if len(unique) > 1 else None",
        [([1, 5, 3],), ([10, 2, 8],), ([4, 4, 4],), ([7, 7, 3],)],
    ),
    (
        "Remove duplicates",
        "remove_duplicates",
        "def remove_duplicates(numbers):\n    return list(dict.fromkeys(numbers))",
        [([1, 2, 2, 3],), ([4, 5, 4, 6],), ([1, 1, 1],), ([3, 2, 1, 3],)],
    ),
    (
        "Sort ascending",
        "sort_list",
        "def sort_list(numbers):\n    return sorted(numbers)",
        [([3, 1, 2],), ([5, 2, 8, 1],), ([4, 4, 2],), ([9, 7, 5],)],
    ),
    (
        "Count occurrences",
        "count_item",
        "def count_item(numbers, item):\n    return numbers.count(item)",
        [([1, 2, 2, 3], 2), ([4, 5, 4, 6], 4), ([1, 1, 1], 1), ([3, 2, 1, 3], 5)],
    ),
    (
        "Sum of digits",
        "sum_digits",
        "def sum_digits(n):\n    return sum(int(d) for d in str(n))",
        [(123,), (456,), (909,), (1001,)],
    ),
    (
        "GCD",
        "gcd",
        "def gcd(a, b):\n    while b:\n        a, b = b, a % b\n    return a",
        [(12, 18), (20, 30), (7, 13), (48, 60)],
    ),
    (
        "LCM",
        "lcm",
        "def gcd(a, b):\n    while b:\n        a, b = b, a % b\n    return a\n\ndef lcm(a, b):\n    return a * b // gcd(a, b)",
        [(4, 6), (5, 10), (7, 13), (12, 15)],
    ),
    (
        "Binary search",
        "binary_search",
        "def binary_search(numbers, target):\n    low, high = 0, len(numbers) - 1\n    while low <= high:\n        mid = (low + high) // 2\n        if numbers[mid] == target:\n            return mid\n        if numbers[mid] < target:\n            low = mid + 1\n        else:\n            high = mid - 1\n    return -1",
        [([1, 3, 5, 7, 9], 5), ([2, 4, 6, 8], 8), ([10, 20, 30], 10), ([1, 2, 3, 4, 5], 6)],
    ),
    (
        "Bubble sort",
        "bubble_sort",
        "def bubble_sort(numbers):\n    result = list(numbers)\n    n = len(result)\n    for i in range(n):\n        for j in range(0, n - i - 1):\n            if result[j] > result[j + 1]:\n                result[j], result[j + 1] = result[j + 1], result[j]\n    return result",
        [([3, 1, 2],), ([5, 2, 8, 1],), ([4, 4, 2],), ([9, 7, 5],)],
    ),
    (
        "Anagram check",
        "is_anagram",
        "def is_anagram(a, b):\n    return sorted(a) == sorted(b)",
        [("listen", "silent"), ("hello", "world"), ("rail safety", "fairy tales"), ("abc", "cba")],
    ),
    (
        "Word count",
        "word_count",
        "def word_count(s):\n    return len(s.split())",
        [("hello world",), ("maya is my friend",), ("python is fun",), ("I love Tamil",)],
    ),
    (
        "Capitalize words",
        "capitalize_words",
        "def capitalize_words(s):\n    return s.title()",
        [("hello world",), ("maya deva",), ("python is fun",), ("good morning",)],
    ),
]

CODE_PROMPTS = [
    "{task} panna Python function ezhuthu da. Input: {args}",
    "{task} ku Python code kudu. Example: {args}",
    "Python-la {task} epdi pannalam? Test: {args}",
    "{task} function ezhuthu. Sample input: {args}",
    "{task} solve panna code venum. Input: {args}",
    "{task} ku simple Python code ezhuthu da. Test: {args}",
]


def call_args(args: tuple) -> str:
    return ", ".join(repr(argument) for argument in args)


def coding_samples(limit: int):
    count = 0
    for task, func, code, inputs in CODING_TASKS:
        namespace: dict = {}
        exec(code, namespace)  # trusted, generator-owned code
        for args in inputs:
            expected = namespace[func](*args)
            for prompt in CODE_PROMPTS:
                user = prompt.format(task=task, args=call_args(args))
                assistant = (
                    f"Ithu {task.lower()} code da:\n\n```python\n{code}\n```\n\n"
                    f"Sample: `{func}({call_args(args)})` -> `{expected!r}`"
                )
                yield text_sample(user, assistant)
                count += 1
                if count >= limit:
                    return
