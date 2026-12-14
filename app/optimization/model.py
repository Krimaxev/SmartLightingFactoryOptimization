"""Два изделия. Спрос включает договоры, нормы и фонды задаются в минутах."""

from dataclasses import dataclass
from math import isclose, isfinite

Pair = tuple[int, int]


@dataclass(frozen=True)
class Week:
    contracts: Pair
    demand: tuple[tuple[float, Pair], ...]
    resources: tuple[tuple[float, float, float], ...]  # A1, B1, фонд


@dataclass(frozen=True)
class PlanningProblem:
    weeks: tuple[Week, ...]
    initial: Pair
    limit: Pair  # максимальные остатки на конец недели
    cost: tuple[float, float]
    holding: tuple[float, float]
    penalty: tuple[float, float]


@dataclass(frozen=True)
class SolveParams:
    guaranteed: bool = False
    step: Pair = (1, 1)
    minimax: bool = False


def validate(problem, params):
    if (
        not problem.weeks
        or len(params.step) != 2
        or any(type(x) is not int or x <= 0 for x in params.step)
    ):
        raise ValueError("Нужны недели и два положительных целых шага")

    def check_grid(pair, label):
        if len(pair) != 2 or any(
            type(x) is not int or x < 0 or x % step
            for x, step in zip(pair, params.step)
        ):
            raise ValueError(f"{label}: неверная величина или несовпадение с шагом")

    check_grid(problem.initial, "Начальный остаток")
    check_grid(problem.limit, "Лимит склада")
    if any(x > m for x, m in zip(problem.initial, problem.limit)):
        raise ValueError("Начальный остаток превышает лимит")
    for rates in (problem.cost, problem.holding, problem.penalty):
        if len(rates) != 2 or any(not isfinite(x) or x < 0 for x in rates):
            raise ValueError("Проверьте тарифы")
    for t, w in enumerate(problem.weeks, 1):
        label = f"Неделя {t}"
        check_grid(w.contracts, label)
        if not isclose(sum(p for p, _ in w.demand), 1, rel_tol=1e-12):
            raise ValueError(f"{label}: сумма вероятностей должна равняться 1")
        for p, d in w.demand:
            check_grid(d, label)
            if not 0 < p <= 1 or any(x < b for x, b in zip(d, w.contracts)):
                raise ValueError(f"{label}: проверьте спрос и вероятности")
        for row in w.resources:
            if len(row) != 3 or any(not isfinite(x) or x < 0 for x in row):
                raise ValueError(f"{label}: проверьте нормы и фонд")
