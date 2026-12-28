"""Граф проти координатора: 3 запити по 3 повтори, стабільність вибору експертів.

uv run python -m eval.run_coordinator    -> eval/results_coordinator.csv
"""

import asyncio
import csv
import json

from app.agent import MODEL
from run_cli import run_once

from .run_experiment import HERE, OUTPUTS

REPEATS = 3


async def compare(systems: dict, requests: list[dict]) -> list[dict]:
    rows = []
    for item in requests:
        for system, agent in systems.items():
            for repeat in range(1, REPEATS + 1):
                file = OUTPUTS / f"{item['id']}_{system}_{repeat}.json"
                if not file.exists():
                    result = {"model": MODEL, **await run_once(agent, item["request"])}
                    file.write_text(
                        json.dumps(result, ensure_ascii=False, indent=1),
                        encoding="utf-8",
                    )
                    await asyncio.sleep(2)
                result = json.loads(file.read_text(encoding="utf-8"))
                rows.append(
                    {
                        "id": item["id"],
                        "system": system,
                        "repeat": repeat,
                        "model": result["model"],
                        "agents": " ".join(
                            sorted(a for a in result["llm_calls"] if a != "coordinator")
                        ),
                        "drafts": result["state"].get("drafts", ""),
                        "llm_calls": sum(result["llm_calls"].values()),
                        "tokens": sum(result["tokens"].values()),
                        "seconds": result["seconds"],
                    }
                )
                print(rows[-1], flush=True)
    return rows


def main() -> None:
    from app.agent import build_model, build_workflow
    from app.coordinator import build_coordinator

    model = build_model()
    systems = {"graph": build_workflow(model), "coordinator": build_coordinator(model)}
    requests = json.loads(
        (HERE / "requests_coordinator.json").read_text(encoding="utf-8")
    )
    rows = asyncio.run(compare(systems, requests))
    with open(HERE / "results_coordinator.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    main()
