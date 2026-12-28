"""Мультиагентна система «Команда проєктування контракту події» на графі ADK 2.x."""

import os
from collections.abc import Callable

from dotenv import load_dotenv
from google.adk import Workflow
from google.adk.apps import App
from google.adk.models import Gemini
from google.adk.models.base_llm import BaseLlm
from google.adk.workflow import JoinNode
from google.genai import types

from .agents import build_agents, build_researcher
from .knowledge import configured_search
from .nodes import contract_check, gate, intake, publish, reject

load_dotenv()

MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")


def build_model() -> Gemini:
    return Gemini(
        model=MODEL,
        # Без тайм-ауту перевантажений API тримає запит хвилинами, а граф стоїть.
        client_kwargs={"http_options": types.HttpOptions(timeout=60_000)},
        retry_options=types.HttpRetryOptions(attempts=5, initial_delay=5),
    )


def build_workflow(model: BaseLlm | str, search: Callable | None = None) -> Workflow:
    """Граф команди; якщо передано search, перед проєктувальником працює дослідник."""
    a = build_agents(model)
    designer = a["designer"]
    first = designer
    research_edges = []
    if search:
        first = build_researcher(model, search)
        research_edges = [(first, designer)]
    reviews = JoinNode(name="reviews")  # чекає на обидві паралельні гілки
    return Workflow(
        name="contract_team",
        max_concurrency=2,  # не більше двох агентів одночасно: ліміти API
        edges=[
            ("START", intake),
            (intake, {"ok": first, "reject": reject}),
            *research_edges,
            (designer, contract_check),
            (
                contract_check,
                {"ok": (a["consumer"], a["reliability"]), "fix": designer},
            ),
            (a["consumer"], reviews),
            (a["reliability"], reviews),
            (reviews, a["architect"], gate),
            (gate, {"revise": designer, "publish": publish}),
        ],
    )


root_agent = build_workflow(build_model(), configured_search())

app = App(root_agent=root_agent, name="app")
