"""
CrewAI Agents for the Swarm Introduction System

Each agent specializes in a different aspect of evaluating introductions:
- Value Agent: Evaluates alignment of values and professional goals
- Vibes Agent: Assesses social and interpersonal compatibility
- Safety & Timing Agent: Ensures safety, consent, and appropriate timing
- Broker/Orchestrator: Makes final decisions and crafts intro messages
"""

from src.agents.value_agent import (
    create_value_agent,
    VALUE_AGENT_NAME,
    VALUE_APPROVAL_THRESHOLD,
)
from src.agents.vibes_agent import (
    create_vibes_agent,
    VIBES_AGENT_NAME,
    VIBES_APPROVAL_THRESHOLD,
)
from src.agents.safety_timing_agent import (
    create_safety_timing_agent,
    SAFETY_AGENT_NAME,
    MAX_INTROS_PER_WEEK,
    MAX_REQUEST_FREQUENCY,
)
from src.agents.broker_orchestrator import (
    create_broker_agent,
    BROKER_AGENT_NAME,
    DEFAULT_APPROVAL_THRESHOLD,
    SAFETY_VETO_ENABLED,
)

__all__ = [
    # Agent factories
    "create_value_agent",
    "create_vibes_agent",
    "create_safety_timing_agent",
    "create_broker_agent",
    # Agent names
    "VALUE_AGENT_NAME",
    "VIBES_AGENT_NAME",
    "SAFETY_AGENT_NAME",
    "BROKER_AGENT_NAME",
    # Thresholds and settings
    "VALUE_APPROVAL_THRESHOLD",
    "VIBES_APPROVAL_THRESHOLD",
    "DEFAULT_APPROVAL_THRESHOLD",
    "MAX_INTROS_PER_WEEK",
    "MAX_REQUEST_FREQUENCY",
    "SAFETY_VETO_ENABLED",
]
