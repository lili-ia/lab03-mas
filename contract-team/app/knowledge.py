"""Пошук у базі знань з ЛР 2. Без KB_AGENT_PATH команда працює без дослідника."""

import os
import sys
from collections.abc import Callable
from functools import cache

from google.adk.tools import ToolContext

MAX_SEARCHES = 3


@cache
def _tools():
    sys.path.append(os.environ["KB_AGENT_PATH"])  # append: наші модулі мають пріоритет
    from kb.tools import build_tools

    return build_tools()


def search_knowledge(query: str, tool_context: ToolContext) -> str:
    """Шукає в базі знань проєкту фрагменти нотаток, найближчі до запиту.

    Args:
        query: коротке питання українською про одну тему.
    """
    searches = tool_context.state.get("searches", 0)
    if searches >= MAX_SEARCHES:
        return "LIMIT: no more searches. Answer with the fragments you already have."
    tool_context.state["searches"] = searches + 1
    return _tools().search_knowledge(query)


def configured_search() -> Callable | None:
    return search_knowledge if os.getenv("KB_AGENT_PATH") else None
