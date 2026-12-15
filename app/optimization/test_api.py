from fractions import Fraction as F
from unittest import TestCase
from .api import run, solve_scenarios
from .examples import small
from .model import SolveParams
from .weekly import simplex_column, frontier


class MethodTests(TestCase):
    def test_exact_pivot(self):
        self.assertEqual(simplex_column([(F(8), F(13620)), (F(1), F(2000))]), F(3405, 2))
        self.assertIsNone(simplex_column([(F(0), F(-1)), (F(1), F(2000))]))

    def test_grid_frontier_against_enumeration(self):
        from .model import Week
        week = Week((0, 0), (), ((3, 8, 41), (4, 0, 32), (0, 2, 9)))
        expected = {}
        for a in range(0, 13, 2):
            for b in range(0, 13, 3):
                if all(u*a + v*b <= cap for u, v, cap in week.resources):
                    expected[a] = b
        self.assertEqual(dict(frontier(week, (2, 3), (12, 12))), expected)

    def test_replaceable_solver(self):
        class Echo:
            def solve(self, problem, params):
                return problem, params
        self.assertEqual(run(Echo(), 1, 2), (1, 2))
        self.assertEqual(solve_scenarios(small(), SolveParams()).expected_cost, 38)

    def test_quality(self):
        from .quality import accepted
        model = {"name": "B1", "materials": [{"initial": 30000}]}
        self.assertEqual(accepted(model, 5)["materials"][0]["initial"], 28500)
        self.assertEqual(model["materials"][0]["initial"], 30000)
        with self.assertRaises(ValueError):
            accepted(model, 101)
