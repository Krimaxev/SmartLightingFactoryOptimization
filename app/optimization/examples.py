"""Запуск из app: python3 -m optimization.examples"""
from dataclasses import replace
from time import perf_counter
from .bellman import InventoryDP, restore
from .model import PlanningProblem, SolveParams, Week
from .weekly import continuous_lp
if __package__.startswith("app."):
    from .. import economics as eco
else:
    import economics as eco


def small():
    normal = Week((0,0), ((1,(0,1)),), ((1,1,2),))
    peak = Week((0,0), ((.8,(0,1)), (.2,(0,3))), ((1,1,1),))
    return PlanningProblem((normal,normal,peak), (0,0), (0,2),
                           (10,10), (1,1), (20,20))


def factory(peak_only_at_end=False):
    resources = tuple(zip(eco.loads((1,0)), eco.loads((0,1)),
                          (4320,4320,4320,25920,12960,8640)))
    scenarios = tuple((p,(eco.contracts[0]+a,eco.contracts[1]+b))
                      for p,(a,b) in eco.scenarios)
    full = Week(eco.contracts, scenarios, resources)
    normal = replace(full, demand=((.2,scenarios[0][1]),(.8,scenarios[1][1])))
    weeks = (normal if peak_only_at_end else full,)*11 + (full,)
    return PlanningProblem(weeks, (0,0), (2000,1000), eco.direct,
                           tuple(c*eco.c.holding_rate for c in eco.direct), eco.net_b2c)


def show(problem, step, path):
    costs = []
    for mode in (False, True):
        start = perf_counter()
        r = InventoryDP().solve(problem, SolveParams(mode, step))
        print("Гарантия" if mode else "Базовый", r.expected_cost if r.feasible else "невыполнимо",
              "проверено вариантов", r.checks, "сек.", round(perf_counter()-start,3))
        if not r.feasible:
            return
        costs.append(r.expected_cost)
        if len(path)==3:
            print(r.values, r.policy)
        print("Вход | выпуск | спрос | остаток | дефицит")
        for t, row in enumerate(restore(problem, r, path), 1):
            print(t, *row)
    print("Доплата", costs[1]-costs[0], "руб.")


if __name__ == "__main__":
    print("Три недели, высокий спрос в конце")
    show(small(), (1,1), [0,0,1])
    for late in (False, True):
        print("Пик только в конце" if late else "Пик возможен всегда")
        show(factory(late), (100,50), [1]*11+[2])
    single = factory().weeks[-1]
    check = replace(factory(), weeks=(single,), initial=(0,535))
    for mode in (False,True):
        print("Непрерывное ЛП", continuous_lp(check,mode))
