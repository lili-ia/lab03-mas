"""Тести оркестрації графа на підмінній моделі."""

import asyncio

import pytest
from google.genai import types

from app import knowledge
from app.agent import build_workflow
from app.nodes import MAX_DRAFTS, MAX_REQUEST_CHARS
from run_cli import run_once
from tests.fixtures import (
    ARCHITECT,
    CONSUMER,
    DESIGNER,
    GOOD,
    RELIABILITY,
    REQUEST,
    RESEARCHER,
    REVISE,
    script,
)
from tests.scripted import ScriptedLlm


def run(replies, request=REQUEST, search=None):
    model = ScriptedLlm(model="scripted", script=replies)
    return asyncio.run(run_once(build_workflow(model, search), request)), model


def routes(result):
    return [step["route"] for step in result["trace"] if step["route"]]


def test_approved_on_first_round():
    result, model = run(script())
    state = result["state"]
    assert state["stop_reason"] == "approved" and state["drafts"] == 1
    assert "## Ризики" in state["report"]
    assert sorted(model.calls) == sorted([DESIGNER, CONSUMER, RELIABILITY, ARCHITECT])
    assert routes(result) == ["ok", "ok", "publish"]


def test_revise_loop_then_approve():
    result, model = run(
        script(architect=[REVISE, {"decision": "APPROVE", "comments": []}])
    )
    assert result["state"]["drafts"] == 2
    assert routes(result) == ["ok", "ok", "revise", "ok", "publish"]
    second_draft = [i for i in model.instructions if DESIGNER in i][1]
    # На другій спробі проєктувальник бачить запит, свою чернетку і зауваження.
    assert REQUEST in second_draft and "pageUrl" in second_draft
    assert REVISE["comments"][0] in second_draft


def test_loop_is_bounded():
    result, model = run(script(architect=[REVISE]))
    assert result["state"]["stop_reason"] == "max_drafts"
    assert model.calls.count(DESIGNER) == model.calls.count(ARCHITECT) == MAX_DRAFTS
    assert "Невиконані зауваження" in result["state"]["report"]


def test_invalid_contract_goes_back_without_reviewers():
    bad = {**GOOD, "event_name": "page.view"}
    result, model = run(script(designer=[bad, GOOD]))
    assert model.calls[:2] == [DESIGNER, DESIGNER]
    assert model.calls.count(CONSUMER) == 1
    assert routes(result) == ["ok", "fix", "ok", "publish"]
    assert result["state"]["format_issues"] == []


def test_format_loop_is_bounded_and_reported():
    bad = {**GOOD, "event_name": "page.view"}
    result, model = run(script(designer=[bad]))
    assert model.calls.count(DESIGNER) == MAX_DRAFTS
    assert "Формальні помилки" in result["state"]["report"]


@pytest.mark.parametrize("request_text", ["клік", "а" * (MAX_REQUEST_CHARS + 1)])
def test_bad_request_is_rejected_without_llm(request_text):
    result, model = run({}, request_text)
    assert model.calls == []
    assert any("Запит відхилено" in step["text"] for step in result["trace"])


def test_researcher_passes_facts_through_state(monkeypatch):
    queries = []

    class Notes:
        def search_knowledge(self, query):
            queries.append(query)
            return "факт про брокер"

    monkeypatch.setattr(knowledge, "_tools", lambda: Notes())
    call = types.Part(
        function_call=types.FunctionCall(
            name="search_knowledge", args={"query": "брокер"}
        )
    )
    # Модель просить пошук 5 разів, код виконує лише MAX_SEARCHES.
    answers = [call] * 5 + ["- RabbitMQ [[Вибір брокера#Що обрано і чому?]]"]
    result, model = run(script(researcher=answers), search=knowledge.search_knowledge)
    assert len(queries) == knowledge.MAX_SEARCHES
    assert model.calls[:6] == [RESEARCHER] * 6
    designer = next(i for i in model.instructions if DESIGNER in i)
    assert "[[Вибір брокера" in designer
    assert "## Факти з бази знань" in result["state"]["report"]
