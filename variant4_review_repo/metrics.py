"""Считает метрики «до» и «после» и пишет их в metrics.csv.

Использование: python metrics.py <файл_до> <файл_после>
Метрики: максимальная цикломатическая сложность функции (McCabe),
длина самой длинной функции в строках, число нарушений линтера ruff.
"""

import ast
import csv
import subprocess
import sys

try:
    from radon.complexity import cc_visit
except ImportError:  # radon не установлен - считаем через mccabe (из flake8)
    cc_visit = None


def max_complexity(path):
    with open(path, encoding="utf-8") as f:
        source = f.read()
    if cc_visit is not None:
        worst = max(cc_visit(source), key=lambda b: b.complexity)
        return worst.complexity, f"{worst.name} (radon)"
    import mccabe  # noqa: PLC0415 - запасной вариант, если нет radon

    tree = compile(source, path, "exec", ast.PyCF_ONLY_AST)
    visitor = mccabe.PathGraphingAstVisitor()
    visitor.preorder(tree, visitor)
    graphs = [g for g in visitor.graphs.values() if not g.entity.startswith("If ")]
    worst = max(graphs, key=lambda g: g.complexity())
    return worst.complexity(), f"{worst.entity} (mccabe)"


def longest_function(path):
    with open(path, encoding="utf-8") as f:
        tree = ast.parse(f.read())
    funcs = [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)]
    worst = max(funcs, key=lambda n: n.end_lineno - n.lineno + 1)
    return worst.end_lineno - worst.lineno + 1, worst.name


def lint_violations(path):
    command = ["ruff", "check", "--output-format", "concise", "--quiet", path]
    # S603/S607: команду собираем сами, ruff ставится из requirements.txt
    out = subprocess.run(  # noqa: S603
        command,
        capture_output=True,
        text=True,
        check=False,
    ).stdout
    return len([line for line in out.splitlines() if line.strip()])


def main():
    before, after = sys.argv[1], sys.argv[2]
    rows = [
        ("Макс. цикломатическая сложность функции", max_complexity),
        ("Длина самой длинной функции, строк", longest_function),
        ("Нарушений линтера ruff", lambda p: (lint_violations(p), "")),
    ]
    with open("metrics.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["Метрика", "До", "После", "Дельта", "Где (до -> после)"])
        for title, func in rows:
            b, b_where = func(before)
            a, a_where = func(after)
            where = f"{b_where} -> {a_where}" if b_where else ""
            writer.writerow([title, b, a, a - b, where])
            print(f"{title}: до={b} после={a} дельта={a - b} {where}")


if __name__ == "__main__":
    main()
