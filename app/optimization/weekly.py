"""Решение недельного ЛП для двух изделий без внешнего решателя."""
from fractions import Fraction
from itertools import combinations
from math import inf


def bounds(week, limit, guaranteed):
    # Границы суммарного количества на складе до отгрузки.
    columns = list(zip(*(d for _, d in week.demand)))
    lower = tuple(map(max, columns)) if guaranteed else week.contracts
    upper = tuple(min(col) + m for col, m in zip(columns, limit))
    return lower, upper


def simplex_column(rows):
    """max y при y >= 0 и v*y <= free. Строки в точной арифметике.

    Словарь начального базиса: slack_i = free_i - v_i*y.
    Входит y. При единственной небазисной переменной достаточно одного
    поворота, после него в цели остаётся неположительная оценка.
    """
    if any(free < 0 for v, free in rows):
        return None
    leaving = min((i for i, (v, _) in enumerate(rows) if v > 0),
                  key=lambda i: rows[i][1] / rows[i][0])
    pivot, rhs = rows[leaving]
    # y = rhs / pivot - slack_leaving / pivot. Подставляем в остальные
    # строки. При нулевом свободном члене возможен вырожденный поворот.
    value, reduced_cost = rhs / pivot, -1 / pivot
    residuals = [free - v * value for v, free in rows]
    if min(residuals) < 0 or reduced_cost > 0:
        raise ArithmeticError("Нарушена допустимость недельного базиса")
    return value


def frontier(week, step, upper):
    """Для фиксированного A1 решаем недельное ЛП и округляем B1 вниз."""
    da, db = step
    rates = [tuple(Fraction(str(v)) for v in row) for row in week.resources]
    for a in range(0, upper[0] + 1, da):
        rows = [(v, capacity - u*a) for u, v, capacity in rates]
        rows.append((Fraction(1), Fraction(upper[1])))
        limit = simplex_column(rows)
        if limit is None:
            return
        yield a, limit // db * db


def continuous_lp(problem, guaranteed=False):
    """Независимая проверка одной недели. Перебор вершин линейных областей."""
    if len(problem.weeks) != 1:
        raise ValueError("Для проверки нужна одна неделя")
    w = problem.weeks[0]
    lo, hi = bounds(w, problem.limit, guaranteed)
    a, b = problem.initial
    lines = list(w.resources)
    for x, y in [lo, hi, problem.initial, *(d for _, d in w.demand)]:
        lines.extend([(1, 0, x-a), (0, 1, y-b)])
    best = (inf, None)
    for (u,v,r), (j,k,s) in combinations(lines, 2):
        det = u*k-v*j
        if not det:
            continue
        x, y = (r*k-s*v)/det, (u*s-j*r)/det
        if min(x,y) < -1e-8 or any(l*x+m*y > cap+1e-8 for l,m,cap in w.resources):
            continue
        if any(z < low-1e-8 or z > high+1e-8
               for z, low, high in zip((a+x,b+y), lo, hi)):
            continue
        cost = sum(q*c for q,c in zip((x,y),problem.cost))
        for p, demand in w.demand:
            for i, qty in enumerate((a+x,b+y)):
                delta = qty-demand[i]
                cost += p*max(delta*problem.holding[i], -delta*problem.penalty[i])
        if cost < best[0]:
            best = cost, (x,y)
    return best
