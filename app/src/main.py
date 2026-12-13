"""Файловый интерфейс. Запуск из корня: python3 app/src/main.py --help."""
import argparse
import json
from pathlib import Path
from tempfile import NamedTemporaryFile
from time import perf_counter

from methods import METHODS, bellman
from model import RISKS, Problem, Week, check_plan


def unique_fields(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError(f"Повтор поля {key}")
        obj[key] = value
    return obj


def fields(obj, names, where):
    if not isinstance(obj, dict):
        raise ValueError(f"{where} — нужен объект JSON")
    diff = set(names) ^ obj.keys()
    if diff:
        raise ValueError(f"{where} — отсутствующие или лишние поля {sorted(diff)}")


def number(obj, name, low=0, high=100, where="Задача"):
    value = obj[name]
    if type(value) is not int or not low <= value <= high:
        raise ValueError(f"{where} — {name} должно быть целым от {low} до {high}")
    return value


def parse(data):
    fields(data, ["risk", "method", "capacity", "delivery", "holding", "weeks"], "Задача")
    if data["risk"] not in RISKS:
        raise ValueError(f"risk — выберите из {RISKS}")
    if data["method"] not in tuple(METHODS):
        raise ValueError(f"method — выберите из {tuple(METHODS)}")
    if not isinstance(data["weeks"], list) or not 1 <= len(data["weeks"]) <= 52:
        raise ValueError("weeks — нужен массив от 1 до 52 недель")
    weeks = []
    for t, row in enumerate(data["weeks"], 1):
        where = f"Неделя {t}"
        fields(row, Week.__annotations__, where)
        for key in ("demand", "factory_limit", "dealer_limit"):
            number(row, key, where=where)
        for key in ("factory", "low", "high"):
            number(row, key, 1, 1_000_000, where)
        number(row, "probability", 1, 99, where)
        if row["low"] > row["high"]:
            raise ValueError(f"{where} — low больше high")
        weeks.append(Week(**row))
    return Problem(number(data, "capacity"), number(data, "delivery", high=1_000_000),
                   number(data, "holding", high=1_000_000), weeks)


def calculate(data, risk=None, method=None):
    problem = parse(data)
    risk = risk or data["risk"]
    method = method or data["method"]
    start = perf_counter()
    orders, minimum, log = bellman(problem, risk, METHODS[method])
    result = check_plan(problem, orders, risk, minimum)
    result.update(risk=risk, method=method, log=log,
                  iterations=sum(row["iterations"] for row in log),
                  elapsed_ms=round((perf_counter() - start) * 1000, 3))
    return result


def export(path, result):
    with NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        temp = Path(tmp.name)
    try:
        temp.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description="План закупок трикотажа")
    parser.add_argument("input", type=Path, help="исходный JSON")
    parser.add_argument("output", type=Path, help="результат в JSON")
    parser.add_argument("--risk", choices=RISKS, help="критерий затрат")
    parser.add_argument("--method", choices=METHODS, help="метод разделения заказа")
    args = parser.parse_args()
    try:
        if args.input.resolve() == args.output.resolve():
            raise ValueError("Вход и выход должны быть разными файлами")
        data = json.loads(args.input.read_text(encoding="utf-8"), object_pairs_hook=unique_fields)
        result = calculate(data, args.risk, args.method)
        export(args.output, result)
    except json.JSONDecodeError as error:
        parser.exit(1, f"Ошибка JSON — строка {error.lineno}, столбец {error.colno}\n")
    except UnicodeDecodeError:
        parser.exit(1, "Ошибка — нужен текст UTF-8\n")
    except (ValueError, OSError, RecursionError) as error:
        parser.exit(1, f"Ошибка — {error}\n")
    print(f"Минимум {result['minimum_kop'] / 100:.2f} ₽ · {args.output}")


if __name__ == "__main__":
    main()
