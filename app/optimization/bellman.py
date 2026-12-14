"""Обратный ход по неделям и восстановление решений по наблюдаемому спросу."""

from dataclasses import dataclass
from itertools import product
from math import inf
from .model import Pair, SolveParams, validate
from .weekly import bounds, frontier


@dataclass
class Result:
    expected_cost: float
    policy: list[dict[Pair, Pair]]
    values: list[dict[Pair, float]]
    checks: int

    @property
    def feasible(self):
        return self.expected_cost < inf


class InventoryDP:
    def solve(self, problem, params=SolveParams()):
        validate(problem, params)
        da, db = params.step
        ca, cb = problem.cost
        ha, hb = problem.holding
        qa, qb = problem.penalty
        states = list(
            product(
                *(range(0, m + 1, step) for m, step in zip(problem.limit, params.step))
            )
        )
        n = len(problem.weeks)
        values = [{} for _ in range(n + 1)]
        values[n] = dict.fromkeys(states, 0.0)
        policy = [{} for _ in range(n)]
        checks = 0
        for t in reversed(range(n)):
            w = problem.weeks[t]
            (la, lb), upper = bounds(w, problem.limit, params.guaranteed)
            ua, ub = upper
            capacity = list(frontier(w, params.step, upper))
            # Для одинакового запаса до отгрузки последствия спроса совпадают.
            # Вычисляем их один раз, независимо от начального остатка.
            future = {}
            for a in range(la, ua + 1, da):
                for b in range(lb, ub + 1, db):
                    cost = 0.0
                    for p, (d, e) in w.demand:
                        stock = max(a - d, 0), max(b - e, 0)
                        branch = (
                            ha * stock[0]
                            + hb * stock[1]
                            + qa * max(d - a, 0)
                            + qb * max(e - b, 0)
                            + values[t + 1].get(stock, inf)
                        )
                        cost = (
                            max(cost, branch) if params.minimax else cost + p * branch
                        )
                    future[a, b] = cost
            for i, j in states:
                best = inf
                for x, ceiling in capacity:
                    if i + x > ua:
                        break
                    if i + x < la:
                        continue
                    for y in range(max(0, lb - j), min(ub - j, ceiling) + 1, db):
                        checks += 1
                        c = ca * x + cb * y + future[i + x, j + y]
                        if c < best:
                            best = c
                            policy[t][i, j] = x, y
                if best < inf:
                    values[t][i, j] = best
        return Result(values[0].get(problem.initial, inf), policy, values, checks)


def restore(problem, result, path):
    """Номер сценария каждой недели задаётся с нуля, после выбора выпуска."""
    if not result.feasible or len(path) != len(problem.weeks):
        raise ValueError("Нужны допустимая стратегия и сценарий каждой недели")
    stock = problem.initial
    rows = []
    for t, (week, index) in enumerate(zip(problem.weeks, path)):
        plan = result.policy[t][stock]
        if not 0 <= index < len(week.demand):
            raise ValueError(f"Неделя {t + 1}: неизвестный сценарий")
        demand = week.demand[index][1]
        delta = tuple(i + x - d for i, x, d in zip(stock, plan, demand))
        end = tuple(max(0, z) for z in delta)
        lost = tuple(max(0, -z) for z in delta)
        rows.append((stock, plan, demand, end, lost))
        stock = end
    return rows
