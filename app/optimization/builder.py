"""Конструктор многопериодной целочисленной модели с известным спросом."""
from math import gcd, isfinite

from .integer import IntegerModel, Linear


METRICS = ("made", "sold", "stock", "lost", "batches")
GOALS = {"cost": "Минимум затрат", "profit": "Максимум прибыли",
         "min": "Минимум своей функции", "max": "Максимум своей функции"}


def number(x, label, lower=0, integer=False):
    if (type(x) not in (int, float) or not lower <= x <= 10**9
            or not isfinite(x) or (integer and type(x) is not int)):
        raise ValueError(f"{label} — проверьте число и допустимые границы.")
    return x


def schedule(value, weeks, label, integer=False, lower=0):
    if not isinstance(value, str):
        raise ValueError(label)
    parts = value.split(";")
    if len(parts) not in (1, weeks):
        raise ValueError(f"{label} — нужно одно значение или {weeks} через точку с запятой.")
    try:
        values = [(int if integer else float)(s.strip().replace(",", ".")) for s in parts]
    except ValueError:
        raise ValueError(f"{label} — проверьте числа.")
    return [number(x, label, lower, integer) for x in values] * (weeks if len(parts) == 1 else 1)


def title(x):
    if not isinstance(x, str) or not 1 <= len(x.strip()) <= 120:
        raise ValueError("Укажите название длиной до 120 символов.")
    return x.strip()


def validate(data):
    weeks = number(data["weeks"], "Горизонт", 1, True)
    if weeks > 52 or data["goal"] not in GOALS:
        raise ValueError("Выберите цель и горизонт от 1 до 52 недель.")
    title(data["name"])
    items = data["items"]
    groups = [items, data["resources"], data["materials"], data["rules"]]
    if not all(isinstance(g, list) for g in groups) or not items:
        raise ValueError("Добавьте хотя бы одно изделие.")
    size = sum(map(len, groups))
    if size > 250 or weeks * len(items) * (size - len(items) + 5) > 60000:
        raise ValueError("Слишком большая модель для интерактивного расчёта. Сократите горизонт или число строк.")
    for group in groups:
        if len({title(r["name"]).casefold() for r in group}) != len(group):
            raise ValueError("Названия внутри одной таблицы должны различаться.")
    for p in items:
        n = p["name"]
        number(p["initial"], n, integer=True)
        for key, label in [("cost","выпуск"), ("price","цена"), ("holding","хранение"), ("penalty","потери"), ("fine","штраф")]:
            number(p[key], n + " · " + label)
        if len(p["weights"]) != len(METRICS) or not isinstance(p["weights"], list):
            raise ValueError("Проверьте коэффициенты цели.")
        for v in p["weights"]:
            number(v, n, -10**9)
        for key in ("demand", "contract", "limit", "batch"):
            schedule(p[key], weeks, n + " · " + {"demand":"спрос","contract":"договор",
                     "limit":"склад","batch":"партия"}[key], True, int(key == "batch"))
    for group in groups[1:]:
        for r in group:
            if not isinstance(r["rates"], list) or len(r["rates"]) != len(items):
                raise ValueError("Заполните все коэффициенты строки.")
            for v in r["rates"]:
                number(v, r["name"], -10**9 if group is data["rules"] else 0)
    for m in data["materials"]:
        number(m["initial"], m["name"])
        number(m["reserve"], m["name"])
    for r in data["rules"]:
        if (r["metric"] not in METRICS or r["sign"] not in ("<=", ">=", "=")
                or r["period"] not in ("week", "total", "last")):
            raise ValueError("Проверьте пользовательское ограничение.")


def solve(data):
    from time import perf_counter
    started = perf_counter()
    validate(data)
    weeks, items, goal = data["weeks"], data["items"], data["goal"]
    s = IntegerModel()
    periods = range(weeks)
    grid = [[] for _ in periods]
    objective = Linear()
    for p in items:
        name = p["name"]
        start = p["initial"]
        demand, minimum, limit, batch = [
            schedule(p[k], weeks, name, True) for k in ("demand", "contract", "limit", "batch")
        ]
        weights = p["weights"]
        if goal == "cost":
            weights = [p["cost"], 0, p["holding"], p["penalty"], 0]
        elif goal == "profit":
            weights = [-p["cost"], p["price"], -p["holding"], -p["fine"], 0]
        unit = p["initial"]
        for t in periods:
            if minimum[t] > demand[t]:
                raise ValueError(f"{name}, неделя {t+1} — договор превышает общий спрос.")
            # Запас и дефицит кратны НОД всех предыдущих партий и спроса.
            unit = gcd(unit, demand[t], batch[t])
            lots = s.variable((limit[t]+demand[t]) // batch[t])
            made = lots * batch[t]
            end = s.variable(limit[t] // unit) * unit
            lost = end - start - made + demand[t]
            sold = demand[t] - lost
            s.constrain(lost, ">=", 0)
            s.constrain(lost, "<=", demand[t] - minimum[t])
            if demand[t] > minimum[t] and limit[t]:
                shortage = s.variable(1)
                s.constrain(end, "<=", limit[t] * (1 - shortage))
                s.constrain(lost, "<=", (demand[t] - minimum[t]) * shortage)
            row = dict(zip(METRICS, (made, sold, end, lost, lots)))
            grid[t].append(row)
            for key, weight in zip(METRICS, weights):
                objective += weight * row[key]
            start = end

    checks = []
    for kind in ("resources", "materials", "rules"):
        for r in data[kind]:
            rule = kind == "rules"
            metric = r["metric"] if rule else "made"
            sign = r["sign"] if rule else "<="
            period = r["period"] if rule else "week"
            limits = schedule(r["values"], weeks if period == "week" else 1,
                              r["name"], lower=-10**9 if rule else 0)
            values = [sum((a * x[metric] for a, x in zip(r["rates"], row)), Linear())
                      for row in grid]
            if kind == "materials":
                balance = r["initial"]
                for t in periods:
                    balance = balance + limits[t] - values[t]
                    s.constrain(balance, ">=", r["reserve"])
                    checks.append((t+1, r["name"] + " · остаток", balance, ">=", r["reserve"]))
                continue
            indices = periods if period == "week" else [weeks-1]
            for t, rhs in zip(indices, limits):
                lhs = sum(values, Linear()) if period == "total" else values[t]
                s.constrain(lhs, sign, rhs)
                checks.append(("Всего" if period == "total" else t+1, r["name"], lhs, sign, rhs))
    solution = s.solve(objective, goal in ("max", "profit"))
    if solution is None:
        raise ValueError("Допустимого плана нет. Проверьте обязательные поставки, партии, остатки, ресурсы и ограничения.")
    rows = []
    for t, line in enumerate(grid, 1):
        for p, row in zip(items, line):
            amounts = {k: round(v.value(solution)) for k, v in row.items()}
            rows.append(dict(week=t, name=p["name"], **amounts))
    return dict(goal=GOALS[goal], value=objective.value(solution), solver="simplex-bnb",
                nodes=s.nodes, pivots=s.pivots, rows=rows,
                seconds=round(perf_counter() - started, 6),
                checks=[dict(week=t, name=n, actual=round(x.value(solution), 6), sign=sign, bound=b)
                        for t,n,x,sign,b in checks])
