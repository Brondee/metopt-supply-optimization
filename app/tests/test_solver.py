import json
import subprocess
import sys
import unittest
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory

APP = Path(__file__).resolve().parents[1]
EXAMPLE = APP / "data" / "hoodies.json"
sys.path.insert(0, str(APP / "src"))

from main import calculate, parse
from model import check_plan


def exhaustive(problem):
    """Перебор полных заказов без функций цены и переходов решателя."""
    options = [list(product(range(w.factory_limit + 1), range(w.dealer_limit + 1)))
               for w in problem.weeks]
    expected = worst = float("inf")
    for orders in product(*options):
        stock = base = extra = maximum = 0
        for w, (x, y) in zip(problem.weeks, orders):
            stock += x + y - w.demand
            if not 0 <= stock <= problem.capacity:
                break
            base += x * w.factory + stock * problem.holding
            if x + y:
                base += problem.delivery
            extra += y * ((100 - w.probability) * w.low + w.probability * w.high)
            maximum += y * w.high
        else:
            if stock == 0:
                expected = min(expected, 100 * base + extra)
                worst = min(worst, 100 * (base + maximum))
    return {"expected": expected, "worst": worst}


class SolverTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads(EXAMPLE.read_text(encoding="utf-8"))

    def test_small(self):
        self.data.update(capacity=1, delivery=30, holding=5, weeks=[
            dict(demand=3, factory_limit=2, dealer_limit=2, factory=100,
                 low=80, high=160, probability=50)])
        result = calculate(self.data)
        self.assertEqual(result["totals_kop"], {"expected": 35000, "worst": 39000})
        self.assertEqual(result["plan"][0]["factory"], 2)

    def test_exhaustive(self):
        exact = exhaustive(parse(self.data))
        self.assertEqual(exact, {"expected": 14000000, "worst": 15180000})
        for risk, optimum in exact.items():
            result = calculate(self.data, risk)
            self.assertEqual(result["minimum_kop"], optimum)
            self.assertEqual(result["plan"], calculate(self.data, risk, "scan")["plan"])
            self.assertEqual(result["iterations"], 60)
            self.assertEqual(result["plan"][-1]["stock"], 0)

    def test_invalid(self):
        for key, value in [("weeks", []), ("capacity", True), ("holding", -1),
                           ("method", "random"), ("risk", "high"), ("extra", 1)]:
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, key):
                parse(dict(self.data, **{key: value}))
        for key, value in [("probability", 100), ("high", 50), ("demand", 0.5)]:
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "Неделя 1"):
                parse(dict(self.data, weeks=[dict(self.data["weeks"][0], **{key: value})]))

    def test_shortage(self):
        self.data["weeks"][1]["demand"] = 11
        with self.assertRaisesRegex(ValueError, "Неделя 2"):
            calculate(self.data)

    def test_checks(self):
        problem = parse(self.data)
        for first in [(7, 0), (0, 0), (6, 3)]:
            with self.assertRaisesRegex(ValueError, "Неделя 1"):
                check_plan(problem, [first], "expected", 0)
        with self.assertRaisesRegex(ValueError, "суммы"):
            check_plan(problem, [(4, 3), (0, 0), (4, 4), (0, 0)], "expected", 1)

    def test_tie(self):
        self.data["weeks"] = [dict(self.data["weeks"][0], factory=8600)]
        for method in ("simplex", "scan"):
            result = calculate(self.data, method=method)
            self.assertEqual(result["plan"][0]["dealer"], 0)

    def test_cli(self):
        with TemporaryDirectory() as folder:
            source, out = Path(folder) / "in.json", Path(folder) / "out.json"
            source.write_bytes(EXAMPLE.read_bytes())
            cmd = [sys.executable, APP / "src" / "main.py", source]
            run = subprocess.run(cmd + [out, "--risk", "worst"], capture_output=True)
            self.assertEqual(run.returncode, 0, run.stderr)
            before = out.read_bytes()
            self.assertEqual(json.loads(before)["minimum_kop"], 15180000)
            self.assertEqual(subprocess.run(cmd + [source], capture_output=True).returncode, 1)
            self.assertEqual(source.read_bytes(), EXAMPLE.read_bytes())
            source.write_text("{", encoding="utf-8")
            error = subprocess.run(cmd + [out], capture_output=True, text=True)
            self.assertIn("строка 1", error.stderr)
            source.write_text('{"risk": 1, "risk": 2}', encoding="utf-8")
            error = subprocess.run(cmd + [out], capture_output=True, text=True)
            self.assertIn("Повтор поля risk", error.stderr)
            self.assertEqual(out.read_bytes(), before)
