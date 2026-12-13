"""Оптимальный заказ недели и минимальные расходы за весь горизонт."""
from typing import Protocol

from model import Problem, Week


def bounds(week, q):
    return max(0, q - week.dealer_limit), min(q, week.factory_limit)


class Splitter(Protocol):
    def solve(self, week: Week, q: int, price: int) -> tuple[int, int]: ...


class Simplex:
    def solve(self, week, q, price):
        # После исключения y остаётся одно ребро с наклоном 100*c - price.
        lower, upper = bounds(week, q)
        x = upper if 100 * week.factory <= price else lower
        return x, q - x


class Scan:
    def solve(self, week, q, price):
        lower, upper = bounds(week, q)
        x = min(range(upper, lower - 1, -1),
                key=lambda n: 100 * week.factory * n + price * (q - n))
        return x, q - x


METHODS = {"simplex": Simplex(), "scan": Scan()}


def bellman(problem: Problem, risk: str, method: Splitter):
    costs = {0: 0}
    history, log = [], []
    for t, week in enumerate(problem.weeks, 1):
        price = week.price(risk)
        targets = [0] if t == len(problem.weeks) else range(problem.capacity + 1)
        best, parents = {}, {}
        iterations = 0
        for before in sorted(costs):
            for stock in targets:
                iterations += 1
                q = week.demand + stock - before
                if not 0 <= q <= week.factory_limit + week.dealer_limit:
                    continue
                x, y = method.solve(week, q, price)
                trip = problem.delivery if q else 0
                total = costs[before] + price * y + 100 * (
                    week.factory * x + trip + problem.holding * stock)
                if stock not in best or total < best[stock]:
                    best[stock] = total
                    parents[stock] = before, (x, y)
        if not best:
            raise ValueError(f"Неделя {t} — нет допустимого плана поставок")
        log.append(dict(week=t, price_kop=price, iterations=iterations, states=len(best)))
        costs = best
        history.append(parents)

    stock = 0
    orders = []
    for parents in reversed(history):
        stock, order = parents[stock]
        orders.append(order)
    return orders[::-1], costs[0], log
