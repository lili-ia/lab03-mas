"""Альтернатива графу: LLM-координатор сам вирішує, кого з експертів залучити."""

from google.adk import Agent
from google.adk.models.base_llm import BaseLlm

from .agents import CONTRACT_RULES, LANGUAGE


def build_coordinator(model: BaseLlm | str) -> Agent:
    def expert(name: str, description: str, focus: str, rules: str = "") -> Agent:
        return Agent(
            name=name,
            model=model,
            description=description,
            mode="single_turn",
            # Інакше ADK дає експертові transfer_to_agent, і він повертає
            # керування без відповіді, а координатор викликає його знову.
            disallow_transfer_to_parent=True,
            disallow_transfer_to_peers=True,
            instruction=f"You are a {focus}. Answer the delegated request briefly and "
            f"concretely, max 12 bullet points.\n{rules}\n{LANGUAGE}",
        )

    experts = [
        expert(
            "design_expert",
            "Designs an event contract: payload fields, queue type, ordering key, retention.",
            "event contract designer for RabbitMQ",
            CONTRACT_RULES,
        ),
        expert(
            "consumer_expert",
            "Checks whether consumers have enough data and whether a schema change is compatible.",
            "consumer advocate and schema evolution expert",
        ),
        expert(
            "reliability_expert",
            "Finds loss, duplicates, ordering, late events, storage and personal data risks.",
            "messaging reliability engineer for RabbitMQ",
        ),
    ]
    return Agent(
        name="coordinator",
        model=model,
        instruction=f"""
You coordinate a team of experts: design_expert, consumer_expert, reliability_expert.
For the user's request call only the experts whose competence is needed. Experts do not
see the conversation: pass each of them a focused request with all the facts it needs.
Then merge their answers into one consistent reply. Do not answer expert questions
yourself. Call each expert at most once.
{LANGUAGE}
""",
        sub_agents=experts,
    )
