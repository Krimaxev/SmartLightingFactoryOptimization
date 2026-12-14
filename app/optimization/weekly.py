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


def frontier(week, step, upper):
    """Для каждого выпуска A1 решаем max x_B при ограничениях участков."""
    da, db = step
    rows = [tuple(Fraction(str(v)) for v in row) for row in week.resources]
    for a in range(0, upper[0]+1, da):
        b = upper[1]
        for u, v, capacity in rows:
            free = capacity - u*a
            if free < 0:
                return  # для всех больших a тот же участок также перегружен
            if v:
                b = min(b, free // (v*db) * db)
        yield a, b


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
