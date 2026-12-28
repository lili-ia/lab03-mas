"""Експеримент: команда, один агент і команда з базою знань на тих самих запитах.

uv run python -m eval.run_experiment    -> eval/results.csv, eval/outputs/
Готові запуски повторно не виконуються; щоб повторити, видаліть файл з eval/outputs/.
"""

import asyncio
import csv
import json
from pathlib import Path

from app.agent import MODEL
from app.nodes import contract_issues
from run_cli import run_once

HERE = Path(__file__).parent
OUTPUTS = HERE / "outputs"


def metrics(result: dict) -> dict:
    """Детерміновані ознаки результату і вартість запуску."""
    state = result["state"]
    state = state.get("solo") or state
    risks = state["reliability_review"]["risks"]
    return {
        "format_issues": len(contract_issues(state["contract"])),
        "fields": len(state["contract"]["fields"]),
        "personal_fields": sum(f["personal_data"] for f in state["contract"]["fields"]),
        "queue_type": state["contract"]["queue_type"],
        "usability": state["consumer_review"]["usability"],
        "missing_data": len(state["consumer_review"]["missing_data"]),
        "risks": len(risks),
        "risk_categories": len({r["category"] for r in risks}),
        "drafts": state.get("drafts", 1),
        "stop_reason": state.get("stop_reason", "single_call"),
        "llm_calls": sum(result["llm_calls"].values()),
        "tokens": sum(result["tokens"].values()),
        "seconds": result["seconds"],
    }


async def experiment(
    systems: dict, requests: list[dict], pause: float = 2.0
) -> list[dict]:
    OUTPUTS.mkdir(exist_ok=True)
    rows = []
    for item in requests:
        for system, agent in systems.items():
            file = OUTPUTS / f"{item['id']}_{system}.json"
            if not file.exists():
                result = {"model": MODEL, **await run_once(agent, item["request"])}
                file.write_text(
                    json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8"
                )
                await asyncio.sleep(pause)  # ліміти безкоштовного рівня
            result = json.loads(file.read_text(encoding="utf-8"))
            rows.append({"id": item["id"], "system": system, **metrics(result)})
            print(rows[-1], flush=True)
    return rows


def main() -> None:
    from app.agent import build_model, build_workflow
    from app.baseline import build_solo_agent
    from app.knowledge import configured_search

    model = build_model()
    systems = {"team": build_workflow(model), "solo": build_solo_agent(model)}
    if search := configured_search():
        systems["team_kb"] = build_workflow(model, search)
    requests = json.loads((HERE / "requests.json").read_text(encoding="utf-8"))
    rows = asyncio.run(experiment(systems, requests))
    with open(HERE / "results.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    main()
