"""Целочисленная линейная оптимизация. NumPy используется только для матриц."""
from math import floor, gcd
from time import monotonic

import numpy as np


EPS = 1e-9
STOP = "Оптимальность не подтверждена. Сократите горизонт или упростите ограничения."


class Linear:
    """Разреженная линейная форма со свободным членом."""
    def __init__(self, terms=None, constant=0):
        self.terms = terms or {}
        self.constant = constant

    def __add__(self, other):
        if not isinstance(other, Linear):
            return Linear(self.terms, self.constant + other)
        terms = self.terms.copy()
        for i, a in other.terms.items():
            terms[i] = terms.get(i, 0) + a
        return Linear({i:a for i,a in terms.items() if a}, self.constant + other.constant)

    __radd__ = __add__

    def __mul__(self, scale):
        return Linear({i:a*scale for i,a in self.terms.items() if a*scale}, self.constant*scale)

    __rmul__ = __mul__

    def __sub__(self, other):
        return self + other * -1

    def __rsub__(self, other):
        return self * -1 + other

    def value(self, x):
        return self.constant + sum(a*x[i] for i,a in self.terms.items())


class IntegerModel:
    def __init__(self):
        self.n = 0
        self.rows = []
        self.nodes = self.pivots = 0

    def variable(self, upper):
        var = Linear({self.n: 1})
        self.n += 1
        self.constrain(var, "<=", upper)
        return var

    def constrain(self, lhs, sign, rhs):
        expr = lhs - rhs
        for direction in ({"<=":[1], ">=":[-1], "=":[1,-1]}[sign]):
            row = expr * direction
            # При целых коэффициентах левая часть кратна их НОД.
            divisor = gcd(*(int(a) for a in row.terms.values())) if all(
                float(a).is_integer() for a in row.terms.values()) else 1
            if divisor > 1:
                row = Linear({i:a/divisor for i,a in row.terms.items()},
                             -floor(-row.constant/divisor))
            self.rows.append(row)

    def _pivot(self, d, basic, free, i, j):
        # Словарь x_B = b - A x_N, в последней строке значение цели.
        self.pivots += 1
        if monotonic() > self.deadline or self.pivots > 100000:
            raise ValueError(STOP)
        inv = 1.0 / d[i,j]
        col = d[:,j].copy()
        d[i] *= inv
        col[i] = 0
        d -= col[:,None] * d[i]
        d[:,j] = -col * inv
        d[i,j] = inv
        basic[i], free[j] = free[j], basic[i]

    def _dual(self, d, basic, free):
        # Восстанавливаем допустимость после добавления границы ветви.
        while True:
            i = int(d[:-1,-1].argmin())
            if d[i,-1] >= -EPS:
                return True
            cols = np.flatnonzero(d[i,:-1] < -EPS)
            if not cols.size:
                return False
            j = cols[np.argmin(d[-1,cols].clip(min=0) / -d[i,cols])]
            self._pivot(d, basic, free, i, j)

    def _root(self, objective):
        m = len(self.rows)
        if (m+1)*(self.n+1) > 4000000:
            raise ValueError(STOP)
        d = np.zeros((m+1,self.n+1))
        basic = list(range(self.n, self.n+m))
        free = list(range(self.n))
        for i,row in enumerate(self.rows):
            for j,a in row.terms.items():
                d[i,j] = a
            d[i,-1] = -row.constant
        # Фаза 1. При нулевой цели любой базис двойственно допустим.
        if not self._dual(d, basic, free):
            return None
        # Фаза 2. Подставляем базисные переменные в исходную цель.
        d[-1,-1] = objective.constant
        for j,k in enumerate(free):
            d[-1,j] = -objective.terms.get(k,0)
        for i,k in enumerate(basic):
            if k in objective.terms:
                d[-1] += objective.terms[k]*d[i]
        while True:
            j = int(d[-1,:-1].argmin())
            if d[-1,j] >= -EPS:
                return d,basic,free
            rows = np.flatnonzero(d[:-1,j] > EPS)
            if not rows.size:
                raise ValueError(STOP)
            i = rows[np.argmin(d[rows,-1].clip(min=0) / d[rows,j])]
            self._pivot(d,basic,free,i,j)

    def solve(self, objective, maximize):
        self.deadline = monotonic()+12
        goal = objective if maximize else objective * -1
        root = self._root(goal)
        if root is None:
            return None
        stack = [root]
        best, answer = -float("inf"), None
        while stack:
            d,basic,free = stack.pop()
            self.nodes += 1
            if monotonic() > self.deadline or self.nodes > 30000:
                raise ValueError(STOP)
            if not self._dual(d,basic,free):
                continue
            if not np.isfinite(d).all():
                raise ValueError(STOP)
            if d[-1,-1] <= best + EPS:
                continue
            x = [0]*self.n
            branch = None
            fraction = 1e-7
            for i,k in enumerate(basic):
                if k >= self.n:
                    continue
                value = d[i,-1]
                x[k] = round(value)
                if abs(value-x[k]) > fraction:
                    branch, fraction = i,abs(value-x[k])
            if branch is None:
                if min(x)<0 or any(r.value(x)>1e-6 for r in self.rows):
                    raise ValueError(STOP)
                score = goal.value(x)
                if score > best:
                    best, answer = score, x
                continue
            if (len(stack)+2)*d.nbytes > 96000000:
                raise ValueError(STOP)
            # Добавляем x_k <= floor(v) или x_k >= ceil(v) в текущем базисе.
            i = branch
            lo = floor(d[i,-1])
            bounds = [(1,lo),(-1,lo+1)]
            if d[i,-1]-lo < 0.5:
                bounds.reverse()
            for sign,bound in bounds:
                extra = -sign*d[i]
                extra[-1] += sign*bound
                child = np.vstack((d[:-1],extra,d[-1]))
                stack.append((child,basic+[self.n+len(basic)],free.copy()))
        return answer
