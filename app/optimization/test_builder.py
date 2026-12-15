from copy import deepcopy
from unittest import TestCase

from .builder import solve


def model(n=1):
    product = dict(name="Изделие", initial=0, batch="2", demand="9", contract="0",
                   limit="0", cost=2, price=5, holding=1, penalty=0, fine=0, weights=[0,1,0,0,0])
    return dict(name="Тест", weeks=1, goal="cost", resources=[], materials=[], rules=[],
                items=[dict(product, name=f"Изделие {i}") for i in range(n)])


class SolverTests(TestCase):
    def test_directions_and_custom_objective(self):
        m = model()
        for goal, made, value in [("cost",0,0), ("profit",8,24), ("max",8,8), ("min",0,0)]:
            r = solve(dict(m, goal=goal))
            self.assertEqual(r["rows"][0]["made"], made)
            self.assertAlmostEqual(r["value"], value)
        m["items"][0]["weights"] = [0,0,0,3,1]
        r = solve(dict(m, goal="min"))
        self.assertEqual(r["value"], 7)

    def test_three_products_and_rules(self):
        m = model(3)
        m["goal"] = "profit"
        m["resources"] = [dict(name="Сборка", values="10", rates=[1,1,1])]
        m["rules"] = [dict(name="Связь", period="week", metric="made", sign="=",
                           values="0", rates=[1,-1,0]),
                      dict(name="Минимум", period="total", metric="sold", sign=">=",
                           values="4", rates=[0,0,1])]
        r = solve(m)
        a,b,c = [x["made"] for x in r["rows"]]
        self.assertEqual(a,b)
        self.assertGreaterEqual(c,4)
        self.assertEqual(a+b+c,10)
        self.assertEqual([x["actual"] for x in r["checks"]], [10,0,c])

    def test_inventory_transfer(self):
        m = model()
        m["weeks"] = 2
        m["items"][0].update(batch="4;3", demand="2;5", contract="2;5", limit="2;0")
        m["materials"] = [dict(name="Сырьё", initial=9, reserve=1, values="0;6", rates=[2])]
        m["rules"] = [dict(name="Итого", period="total", metric="made", sign="=", values="7", rates=[1])]
        r = solve(m)
        self.assertEqual([x["made"] for x in r["rows"]], [4,3])
        self.assertEqual([x["actual"] for x in r["checks"]], [1,1,7])
        self.assertEqual(r["value"], 16)
        for key, val in [("limit","1;0"),("batch","5;3")]:
            invalid = deepcopy(m)
            invalid["items"][0][key] = val
            with self.assertRaisesRegex(ValueError, "Допустимого"):
                solve(invalid)
        m["materials"][0]["rates"] = [3]
        with self.assertRaisesRegex(ValueError, "Допустимого"):
            solve(m)

    def test_no_stock_and_lost_sales_together(self):
        m = model()
        m["items"][0].update(initial=7, limit="10", weights=[0,0,0,1,0])
        r = solve(dict(m, goal="max"))
        self.assertEqual(r["value"], 2)

    def test_invalid_data(self):
        for key, val in [("batch","0"),("limit","-1"),("contract","10"),("demand","1;5")]:
            m = model()
            m["items"][0][key] = val
            with self.assertRaises(ValueError):
                solve(m)


class IndependentCheck(TestCase):
    def test_against_enumeration(self):
        """Сравнение с полным перебором партий без симплекс-метода."""
        from random import Random
        from itertools import product

        rng = Random(42)
        for case in range(120):
            m = model()
            m.update(weeks=2, goal=rng.choice(["min", "max"]))
            p = m["items"][0]
            batch = [rng.randint(1,4) for _ in range(2)]
            demand = [rng.randint(0,8) for _ in range(2)]
            limits = [rng.randint(0,6) for _ in range(2)]
            contracts = [rng.randint(0,d) for d in demand]
            weights = [rng.randint(-5,5) for _ in range(5)]
            p.update(initial=rng.randint(0,5), weights=weights)
            for key, values in zip(("batch","demand","limit","contract"),
                                   (batch,demand,limits,contracts)):
                p[key] = ";".join(map(str,values))
            scores = []
            for lots in product(range(15), repeat=2):
                start, score = p["initial"], 0
                for t in range(2):
                    made = batch[t]*lots[t]
                    sold = min(start+made,demand[t])
                    start += made-sold
                    if sold<contracts[t] or start>limits[t]:
                        break
                    metrics = (made,sold,start,demand[t]-sold,lots[t])
                    score += sum(a*b for a,b in zip(weights,metrics))
                else:
                    scores.append(score)
            with self.subTest(case=case):
                if scores:
                    optimum = min(scores) if m["goal"]=="min" else max(scores)
                    self.assertEqual(solve(m)["value"],optimum)
                else:
                    with self.assertRaisesRegex(ValueError, "Допустимого"):
                        solve(m)

    def test_fractional_relaxation(self):
        m = model()
        m.update(goal="profit", resources=[dict(name="Фонд",values="7",rates=[1.5])])
        answer = solve(m)
        self.assertEqual(answer["rows"][0]["made"],4)
        self.assertEqual(answer["solver"], "simplex-bnb")
