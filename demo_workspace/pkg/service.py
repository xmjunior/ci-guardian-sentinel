from pkg.maths_utils import add  # Intentional typo; real CI must repair this

def total(items):
    answer = 0
    for item in items:
        answer = add(answer, item)
    return answer
