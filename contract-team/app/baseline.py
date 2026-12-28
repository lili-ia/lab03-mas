"""Базова лінія: один агент виконує роботу всієї команди за один виклик."""

from google.adk import Agent
from google.adk.models.base_llm import BaseLlm
from pydantic import BaseModel

from .agents import CONTRACT_RULES, LANGUAGE
from .schemas import ConsumerReview, EventContract, ReliabilityReview


class SoloResult(BaseModel):
    contract: EventContract
    consumer_review: ConsumerReview
    reliability_review: ReliabilityReview


def build_solo_agent(model: BaseLlm | str) -> Agent:
    return Agent(
        name="solo",
        model=model,
        instruction=f"""
You are a whole event design team in one person. For the request:
1) design ONE event contract by these rules:
{CONTRACT_RULES}
2) as a consumer advocate rate usability from 1 to 5, list 0-4 missing data items and
   2-4 likely schema changes, each marked compatible or breaking;
3) as a messaging reliability engineer list 2-5 risks that follow from this contract:
   loss, duplicates, ordering, late events, poison messages, storage, personal data.
   Each has a severity and a concrete mitigation. RabbitMQ streams do not support dead
   letter exchanges.
{LANGUAGE}
""",
        output_schema=SoloResult,
        output_key="solo",
    )
