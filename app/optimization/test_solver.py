from dataclasses import replace
from unittest import TestCase
from .examples import small, factory
from .model import Week, SolveParams
from .bellman import InventoryDP, restore
from .weekly import continuous_lp


class SolverTests(TestCase):
    def test_three_weeks(self):
        for mode, value, release, loss in [
            (False, 38, [1, 1, 1], 2),
            (True, 54.6, [2, 2, 1], 0),
        ]:
            result = InventoryDP().solve(small(), SolveParams(mode))
            self.assertAlmostEqual(result.expected_cost, value)
            rows = restore(small(), result, (0, 0, 1))
            self.assertEqual([row[1][1] for row in rows], release)
            self.assertEqual(rows[-1][-1][1], loss)

    def test_continuous_reference(self):
        for fund in (300, 290):
            week = Week((0, 0), ((0.8, (80, 24)), (0.2, (110, 24))), ((2, 5, fund),))
            p = replace(
                small(),
                weeks=(week,),
                initial=(10, 4),
                limit=(30, 4),
                cost=(100, 100),
                holding=(10, 10),
                penalty=(200, 200),
            )
            for mode in (False, True):
                expected = (
                    10200 if not mode else (12240 if fund == 300 else float("inf"))
                )
                self.assertEqual(continuous_lp(p, mode)[0], expected)
                self.assertEqual(
                    InventoryDP().solve(p, SolveParams(mode)).expected_cost, expected
                )

    def test_invalid_probability_and_grid(self):
        w = replace(small().weeks[0], demand=((0.8, (0, 1)), (0.3, (0, 1))))
        with self.assertRaisesRegex(ValueError, "вероятностей"):
            InventoryDP().solve(replace(small(), weeks=(w,)))
        with self.assertRaisesRegex(ValueError, "шагом"):
            InventoryDP().solve(small(), SolveParams(False, (1, 2)))

    def test_contract_cannot_be_lost(self):
        w = replace(small().weeks[-1], contracts=(0, 2), demand=((1, (0, 2)),))
        self.assertFalse(InventoryDP().solve(replace(small(), weeks=(w,))).feasible)

    def test_immediate_peak(self):
        self.assertFalse(
            InventoryDP().solve(factory(), SolveParams(True, (100, 50))).feasible
        )

    def test_forward_all_reachable_states(self):
        # Независимый прямой ход. Суммируем вероятности историй с одним остатком.
        problem = factory(True)
        for mode, expected in [(False, 48367991.44), (True, 48782290.95)]:
            result = InventoryDP().solve(problem, SolveParams(mode, (100, 50)))
            mass = {problem.initial: 1}
            total = 0
            for t, w in enumerate(problem.weeks):
                new = {}
                for state, weight in mass.items():
                    x, y = result.policy[t][state]
                    self.assertTrue(
                        all(a * x + b * y <= cap for a, b, cap in w.resources)
                    )
                    for prob, demand in w.demand:
                        end = []
                        for i, q in enumerate((x, y)):
                            available = state[i] + q
                            self.assertGreaterEqual(available, w.contracts[i])
                            sold = min(available, demand[i])
                            if mode:
                                self.assertEqual(sold, demand[i])
                            end.append(available - sold)
                            self.assertLessEqual(end[i], problem.limit[i])
                            total += (
                                weight
                                * prob
                                * (
                                    problem.cost[i] * q
                                    + end[i] * problem.holding[i]
                                    + (demand[i] - sold) * problem.penalty[i]
                                )
                            )
                        key = tuple(end)
                        new[key] = new.get(key, 0) + weight * prob
                mass = new
                self.assertAlmostEqual(sum(mass.values()), 1)
            self.assertAlmostEqual(total, expected, places=4)
            self.assertAlmostEqual(total, result.expected_cost, places=4)

    def test_minimax(self):
        # Выпуск 2, 2, 1 даёт максимум 55 при низком спросе.
        r = InventoryDP().solve(small(), SolveParams(minimax=True))
        self.assertEqual(r.expected_cost, 55)
        self.assertEqual(restore(small(), r, (0, 0, 1))[-1][-1], (0, 0))
