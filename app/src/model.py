"""Рубли на входе, целые копейки в расчётах."""
from dataclasses import dataclass

RISKS = ("expected", "worst")


@dataclass(frozen=True)
class Week:
    demand: int
    factory_limit: int
    dealer_limit: int
    factory: int
    low: int
    high: int
    probability: int

    def price(self, risk):
        if risk == "worst":
            return 100 * self.high
        return 100 * self.low + self.probability * (self.high - self.low)


@dataclass(frozen=True)
class Problem:
    capacity: int
    delivery: int
    holding: int
    weeks: list[Week]


def check_plan(problem, orders, risk, minimum):
    """Заново провести заказы по складу и сверить платежи с минимумом."""
    totals = dict.fromkeys(RISKS, 0)
    stock = 0
    plan = []
    for t, (week, (x, y)) in enumerate(zip(problem.weeks, orders, strict=True), 1):
        before = stock
        stock += x + y - week.demand
        trip = int(x + y > 0)
        if not (type(x) is type(y) is int and 0 <= x <= week.factory_limit
                and 0 <= y <= week.dealer_limit and 0 <= stock <= problem.capacity):
            raise ValueError(f"Неделя {t} — нарушены квоты или баланс склада")
        fixed = 100 * (problem.delivery * trip + problem.holding * stock)
        costs = {r: 100 * week.factory * x + week.price(r) * y + fixed for r in RISKS}
        for r in RISKS:
            totals[r] += costs[r]
        plan.append(dict(week=t, before=before, factory=x, dealer=y, trip=trip,
                         demand=week.demand, stock=stock, cost_kop=costs[risk]))
    if stock or totals[risk] != minimum:
        raise ValueError("Ненулевой остаток или расхождение суммы с минимумом")
    return dict(plan=plan, totals_kop=totals, minimum_kop=minimum, feasible=True)
