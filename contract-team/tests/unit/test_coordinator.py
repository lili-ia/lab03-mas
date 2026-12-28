"""Координатор: делегування, яке обирає модель (тут за сценарієм)."""

import asyncio

from google.genai import types

from app.coordinator import build_coordinator
from run_cli import run_once
from tests.scripted import ScriptedLlm


def test_coordinator_delegates_to_one_expert():
    call = types.Part(
        function_call=types.FunctionCall(
            name="reliability_expert", args={"request": "Які ризики втрати події?"}
        )
    )
    model = ScriptedLlm(
        model="scripted",
        script={
            "You are a messaging reliability engineer": ["- втрата без підтверджень"],
            "You coordinate a team": [call, "Підсумок: потрібні підтвердження."],
        },
    )
    result = asyncio.run(run_once(build_coordinator(model), "Чи можна втратити подію?"))
    authors = {step["author"] for step in result["trace"]}
    assert "reliability_expert" in authors
    assert not authors & {"design_expert", "consumer_expert"}
    # Експерт не може повернути керування без відповіді.
    assert model.tools["You are a messaging reliability engineer"] == set()
    assert result["trace"][-1]["text"].startswith("Підсумок")
