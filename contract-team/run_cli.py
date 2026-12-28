"""Запуск системи з термінала зі збереженням звіту і трасування.

uv run python run_cli.py "опис події" [--mode team|solo|coordinator] [--no-kb]
"""

import argparse
import asyncio
import json
import time
from collections import defaultdict
from pathlib import Path

from google.adk import Workflow
from google.adk.agents.run_config import RunConfig
from google.adk.runners import InMemoryRunner
from google.genai import types

APP_NAME = "contract_team"
MAX_LLM_CALLS = 30  # граф робить до 16; межа потрібна координаторові


async def run_once(agent, request: str) -> dict:
    """Виконує агента або граф один раз і повертає стан, трасування і метрики."""
    runner = InMemoryRunner(agent=agent, app_name=APP_NAME)
    session = await runner.session_service.create_session(
        app_name=APP_NAME, user_id="student"
    )
    trace, calls, tokens = [], defaultdict(int), defaultdict(int)
    started = time.perf_counter()
    message = types.Content(role="user", parts=[types.Part(text=request)])
    async for event in runner.run_async(
        user_id="student",
        session_id=session.id,
        new_message=message,
        run_config=RunConfig(max_llm_calls=MAX_LLM_CALLS),
    ):
        parts = (event.content.parts if event.content else None) or []
        text = "".join(p.text or "" for p in parts)
        tool_calls = [
            f"{p.function_call.name}({json.dumps(p.function_call.args, ensure_ascii=False)})"
            for p in parts
            if p.function_call
        ]
        # Події вузлів-функцій мають автором сам граф, це не виклики LLM.
        from_model = (text or tool_calls) and not (
            isinstance(agent, Workflow) and event.author == agent.name
        )
        if event.usage_metadata or from_model:
            calls[event.author] += 1
        if event.usage_metadata:
            tokens[event.author] += event.usage_metadata.total_token_count or 0
        node = (event.node_info.path or "") if event.node_info else ""
        trace.append(
            {
                "t": round(time.perf_counter() - started, 2),
                "author": event.author,
                "node": node.split("/")[-1],
                "route": event.actions.route if event.actions else None,
                "tool_calls": tool_calls,
                "text": text,
            }
        )
    session = await runner.session_service.get_session(
        app_name=APP_NAME, user_id="student", session_id=session.id
    )
    assert session  # щойно створена в цьому ж процесі
    return {
        "request": request,
        "state": dict(session.state),
        "trace": trace,
        "llm_calls": dict(calls),
        "tokens": dict(tokens),
        "seconds": round(time.perf_counter() - started, 2),
    }


def final_text(result: dict) -> str:
    """Звіт команди, той самий звіт для одного агента або текст координатора."""
    from app.nodes import contract_issues, render_report

    state = result["state"]
    if "report" in state:
        return state["report"]
    if solo := state.get("solo"):
        return render_report(
            {
                **solo,
                "drafts": 1,
                "stop_reason": "single_call",
                "format_issues": contract_issues(solo["contract"]),
            }
        )
    return result["trace"][-1]["text"]


def main() -> None:
    from app.agent import build_model, build_workflow
    from app.baseline import build_solo_agent
    from app.coordinator import build_coordinator
    from app.knowledge import configured_search

    parser = argparse.ArgumentParser()
    parser.add_argument("request")
    parser.add_argument(
        "--mode", choices=["team", "solo", "coordinator"], default="team"
    )
    parser.add_argument("--no-kb", action="store_true", help="команда без бази знань")
    args = parser.parse_args()

    model = build_model()
    if args.mode == "team":
        agent = build_workflow(model, None if args.no_kb else configured_search())
    else:
        build = {"solo": build_solo_agent, "coordinator": build_coordinator}[args.mode]
        agent = build(model)
    result = asyncio.run(run_once(agent, args.request))
    report = final_text(result)
    print(report, "\n")
    for step in result["trace"]:
        detail = step["route"] or "; ".join(step["tool_calls"]) or "-"
        print(f"{step['t']:>6}s  {step['author']:<21} {step['node']:<24} {detail}")
    print(
        f"\n[{args.mode}] LLM calls: {result['llm_calls']}, "
        f"tokens: {sum(result['tokens'].values())}, time: {result['seconds']} s"
    )
    out = Path("runs") / time.strftime("%Y%m%d_%H%M%S")
    out.mkdir(parents=True)
    (out / f"{args.mode}_report.md").write_text(report, encoding="utf-8")
    (out / f"{args.mode}_trace.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2, default=str), encoding="utf-8"
    )
    print(f"saved: {out}")


if __name__ == "__main__":
    main()
