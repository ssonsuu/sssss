import random

# ====================
# 參數設定
# ====================

ALGEBRA = ["x", "y", "x^2", "y^2", "", "z","xy"]
TERM_RANGE = (3, 6)
COEFFICIENTS = [i for i in range(-5, 6) if i != 0]
NUM_QUESTIONS = 10


def generate_expression():
    n = random.randint(*TERM_RANGE)
    expression = ""

    for i in range(n):
        variable = random.choice(ALGEBRA)
        coefficient = random.choice(COEFFICIENTS)

        # 決定正負號
        sign = "+" if coefficient > 0 else "-"

        # 處理係數為 1 的情況
        if variable and abs(coefficient) == 1:
            term = variable
        else:
            term = str(abs(coefficient)) + variable

        # 首項不顯示正號
        if i == 0 and sign == "+":
            sign = ""

        expression += sign + term

    return expression




def generate_questions(n):
    return "\n".join(
        f"$${generate_expression()}$$"
        for _ in range(n)
    )


print(generate_questions(NUM_QUESTIONS))

