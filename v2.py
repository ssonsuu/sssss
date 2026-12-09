import random
from fractions import Fraction

# ====================
# 參數設定
# ====================

ALGEBRA = ["x", "x^2", "x^{-1}", ""]
TERM_RANGE = (3, 6)
NUM_QUESTIONS = 10
FRACTION_PROB = 0.5

INTEGERS = [
    i for i in range(-5, 6) if i != 0
]

FRACTIONS = sorted({
    Fraction(p, q)
    for p in INTEGERS
    for q in range(2, 6)
    if Fraction(p, q).denominator != 1
})


def generate_coefficient():
    if random.random() < FRACTION_PROB:
        return random.choice(FRACTIONS)

    return Fraction(random.choice(INTEGERS))


def format_term(coefficient, variable):
    c = abs(coefficient)
    p = c.numerator
    q = c.denominator

    # 負指數整合至分母
    if variable == "x^{-1}":
        denominator = "x" if q == 1 else f"{q}x"
        return rf"\frac{{{p}}}{{{denominator}}}"

    # 整數係數
    if q == 1:
        if p == 1 and variable:
            return variable
        return str(p) + variable

    # 分數係數
    return rf"\frac{{{p}}}{{{q}}}" + variable


def generate_expression():
    n = random.randint(*TERM_RANGE)
    expression = ""

    for i in range(n):
        variable = random.choice(ALGEBRA)
        coefficient = generate_coefficient()

        sign = "+" if coefficient > 0 else "-"

        if i == 0 and sign == "+":
            sign = ""

        expression += sign + format_term(
            coefficient, variable
        )

    return expression


def generate_questions(n):
    return "\n".join(
        f"$${generate_expression()}$$"
        for _ in range(n)
    )


print(generate_questions(NUM_QUESTIONS))


$$5x^2+\frac{1}{4}x-\frac{1}{2}x^2$$