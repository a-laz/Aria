"""
Swarm Engine - CrewAI Orchestration

The SwarmEngine coordinates all AI agents to evaluate introduction requests:
- Value Agent: Evaluates value alignment
- Vibes Agent: Assesses social compatibility  
- Safety Agent: Ensures safety and timing
- Broker Agent: Makes final decisions

Usage:
    from src.engine import SwarmEngine, process_intro
    
    # Option 1: Create engine instance
    engine = SwarmEngine()
    result = await engine.process_intro_request(event)
    
    # Option 2: Use convenience function
    result = await process_intro(event)
"""

from src.engine.swarm_engine import (
    SwarmEngine,
    SwarmEngineResult,
    process_intro,
)
from src.engine.tasks import (
    create_value_task,
    create_vibes_task,
    create_safety_task,
    create_broker_task,
    parse_agent_output,
)

__all__ = [
    # Main engine
    "SwarmEngine",
    "SwarmEngineResult",
    "process_intro",
    # Task factories
    "create_value_task",
    "create_vibes_task",
    "create_safety_task",
    "create_broker_task",
    # Utilities
    "parse_agent_output",
]
