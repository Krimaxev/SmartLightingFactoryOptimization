"""Общий вызов решателей с разными типами задач и результатов."""
from typing import Protocol, TypeVar
from .bellman import InventoryDP
from . import builder

P = TypeVar("P", contravariant=True)
S = TypeVar("S", contravariant=True)
R = TypeVar("R", covariant=True)


class Optimizer(Protocol[P, S, R]):
    def solve(self, problem: P, params: S) -> R: ...


class ProductionMILP:
    """Направление оптимизации и ограничения входят в JSON модели."""
    def solve(self, problem: dict, params: None = None) -> dict:
        if params is not None:
            raise ValueError("Параметры конструктора задаются внутри модели.")
        return builder.solve(problem)


def run(optimizer: Optimizer, problem, params=None):
    """Решатель можно заменить без изменения форм и хранения результата."""
    return optimizer.solve(problem, params)


def solve_model(data):
    return run(ProductionMILP(), data)


def solve_scenarios(problem, params):
    return run(InventoryDP(), problem, params)
