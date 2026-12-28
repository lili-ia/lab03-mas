"""Готує сліпу оцінку: звіти команди й одного агента перемішано і без назв систем.

uv run python -m eval.blind    -> eval/blind/reports.md, scores.csv, key.json
key.json не відкривати, доки в scores.csv не виставлено всі оцінки.
"""

import json
import random

from run_cli import final_text

from .run_experiment import HERE, OUTPUTS

RUBRIC = """# Сліпа оцінка контрактів

Постав у файлі `scores.csv` бал кожному контракту. Файл `key.json` до цього не відкривай.

- 2: споживачі отримують усі потрібні дані, черга й зберігання відповідають запиту,
  вигаданих фактів немає, ризики конкретні й корисні;
- 1: контракт придатний, але має один-два помітні недоліки;
- 0: контракт не можна брати в роботу без переробки.

У стовпці `note` коротко поясни кожен бал, нижчий за 2.
"""


def main() -> None:
    blind = HERE / "blind"
    if blind.exists():
        raise SystemExit("eval/blind уже є: повторне перемішування зіпсувало б оцінки")
    blind.mkdir()
    requests = json.loads((HERE / "requests.json").read_text(encoding="utf-8"))
    text, key = [RUBRIC], {}
    for item in requests:
        text.append(f"\n---\n\n# Запит {item['id']}\n\n> {item['request']}\n")
        systems = ["team", "solo"]
        random.shuffle(systems)
        for letter, system in zip("AB", systems, strict=True):
            code = f"{item['id']}-{letter}"
            key[code] = system
            result = json.loads(
                (OUTPUTS / f"{item['id']}_{system}.json").read_text("utf-8")
            )
            # Розділ «Рішення» видає систему кількістю чернеток.
            report = final_text(result).split("\n## Рішення")[0]
            report = report.replace("\n## ", "\n### ")
            text.append("\n" + report.replace("# ", f"## {code}. ", 1) + "\n")
    (blind / "reports.md").write_text("\n".join(text), encoding="utf-8")
    (blind / "key.json").write_text(json.dumps(key, indent=1), encoding="utf-8")
    (blind / "scores.csv").write_text(
        "id,score,note\n" + "".join(f"{code},,\n" for code in key), encoding="utf-8"
    )


if __name__ == "__main__":
    main()
