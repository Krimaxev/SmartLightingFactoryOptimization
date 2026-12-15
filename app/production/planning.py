"""Адаптер между справочниками Django и независимой моделью."""

from dataclasses import asdict
from time import perf_counter

from optimization.bellman import restore
from optimization.api import solve_scenarios
from optimization.model import PlanningProblem, SolveParams, Week
from .models import WorkCenter


def prepare(data):
    names, resources = [], []
    for center in WorkCenter.objects.order_by("pk").prefetch_related(
        "operations__product"
    ):
        rates = {op.product.code: float(op.minutes) for op in center.operations.all()}
        names.append(center.name)
        resources.append((rates.get("A1", 0), rates.get("B1", 0), center.capacity))
    if not resources or not all(any(row[i] for row in resources) for i in (0, 1)):
        raise ValueError("Заполните участки и нормы времени для обоих изделий.")
    weeks, path = [], []
    contracts = data["contract_a"], data["contract_b"]
    for t in range(1, data["horizon"] + 1):
        last = t == data["horizon"]
        high = data["high_pct"] if last or data["peak"] == "always" else 0
        low = data["low_pct"]
        demand = []
        for label, prob in zip(("low", "mid", "high"), (low, 100 - low - high, high)):
            if prob:
                pair = tuple(
                    contracts[i] + data[label + "_" + k]
                    for i, k in enumerate(("a", "b"))
                )
                demand.append((prob / 100, pair))
        weeks.append(Week(contracts, tuple(demand), tuple(resources)))
        path.append(
            {"low": 0, "middle": 1, "late": 2 if last else 1, "max": len(demand) - 1}[
                data["path"]
            ]
        )
    problem = PlanningProblem(
        tuple(weeks),
        (data["stock_a"], data["stock_b"]),
        (2000, 1000),
        cost=(data["cost_a"], data["cost_b"]),
        holding=(data["holding_a"], data["holding_b"]),
        penalty=(data["penalty_a"], data["penalty_b"]),
    )
    return problem, names, path


def shortage(problem, names, guaranteed):
    # Необходимое условие на префиксе при максимальном спросе или одних договорах.
    required = [-s for s in problem.initial]
    funds = [0] * len(names)
    for t, w in enumerate(problem.weeks, 1):
        for i in (0, 1):
            required[i] += (
                max(d[i] for _, d in w.demand) if guaranteed else w.contracts[i]
            )
        errors = []
        for j, (a, b, cap) in enumerate(w.resources):
            funds[j] += cap
            gap = a * max(0, required[0]) + b * max(0, required[1]) - funds[j]
            if gap > 1e-8:
                errors.append(f"{names[j]} — {gap:g} мин")
        if errors:
            return f"К концу недели {t} не хватает времени. " + ", ".join(errors)
    return "На заданной сетке нет допустимого продолжения. Проверьте лимиты склада, партии и мощности."


def modules(data, rows):
    # Считаем потребность вдоль одной ветви. Просроченная заявка не даёт прихода.
    balance = data["modules"]
    for t, row in enumerate(rows, 1):
        incoming = data["arrivals"][t - 1] if t <= len(data["arrivals"]) else 0
        used = 4 * row["plan"][1]
        balance += incoming - used
        need = max(0, data["reserve"] - balance)
        order = t - data["lead"]
        if order > 0:
            balance += need
        row.update(
            used=used,
            incoming=incoming,
            order=order,
            need=need,
            balance=balance,
            late=need > 0 and order <= 0,
            missing=max(0, -balance),
        )
        # Отрицательный баланс показывает накопленную нехватку к данной неделе.


def supply_envelope(problem, policy, data):
    """Максимальный накопленный расход по всем достижимым историям.

    При равных остатках политика выбирает одинаковый выпуск. Для проверки
    худшего баланса достаточно сохранить наибольший расход до этого состояния.
    Новые, ещё не подтверждённые заказы в доступный запас не включаются.
    """
    used = {problem.initial: 0}
    available = data["modules"] - data["reserve"]
    report = []
    for t, week in enumerate(problem.weeks):
        if t < len(data["arrivals"]):
            available += data["arrivals"][t]
        following = {}
        for (a, b), previous in used.items():
            x, y = policy[t][a, b]
            total = previous + 4*y
            for _, (da, db) in week.demand:
                end = max(0, a+x-da), max(0, b+y-db)
                following[end] = max(following.get(end, 0), total)
        used = following
        peak = max(used.values())
        report.append(dict(week=t+1, used=peak, margin=available-peak))
    return report


def compare(data):
    problem, names, path = prepare(data)
    modes = [("Базовый", False, False), ("Без дефицита", True, False)]
    if data["mode"] == "all":
        modes.append(("Минимакс", False, True))
    runs = []
    step = (100, 50)
    for label, guaranteed, minimax in modes:
        start = perf_counter()
        r = solve_scenarios(problem, SolveParams(guaranteed, step, minimax))
        run = dict(
            label=label,
            seconds=round(perf_counter() - start, 4),
            checks=r.checks,
            feasible=r.feasible,
            minimax=minimax,
            rows=[],
        )
        runs.append(run)
        if not r.feasible:
            run["reason"] = shortage(problem, names, guaranteed)
            continue
        run["cost"] = r.expected_cost
        for t, (stock, plan, demand, end, lost) in enumerate(
            restore(problem, r, path), 1
        ):
            loads = []
            for name, (a, b, cap) in zip(names, problem.weeks[t - 1].resources):
                used = a * plan[0] + b * plan[1]
                if used > cap + 1e-6:
                    raise ArithmeticError("Превышен фонд участка")
                loads.append(
                    dict(
                        name=name,
                        minutes=round(used, 3),
                        capacity=cap,
                        pct=round(100 * used / cap, 2) if cap else 0,
                    )
                )
            run["rows"].append(
                dict(
                    week=t,
                    stock=stock,
                    plan=plan,
                    demand=demand,
                    end=end,
                    lost=lost,
                    loads=loads,
                    peak=max(loads, key=lambda x: x["pct"]),
                )
            )
        modules(data, run["rows"])
        envelope = supply_envelope(problem, r.policy, data)
        run["module_limits"] = envelope
        run["first_gap"] = next((row["week"] for row in envelope if row["margin"] < 0), None)
        run["supply_risk"] = any(row["late"] for row in run["rows"])
        run["policy"] = [
            {f"{a},{b}": x for (a, b), x in week.items()} for week in r.policy
        ]
    result = {"runs": runs}
    if all(r["feasible"] for r in runs[:2]):
        delta = runs[1]["cost"] - runs[0]["cost"]
        result["delta"] = delta
        if runs[0]["cost"]:
            result["percent"] = 100 * delta / runs[0]["cost"]
    return dict(
        form=data, problem=asdict(problem), centers=names, path=path, step=step
    ), result
