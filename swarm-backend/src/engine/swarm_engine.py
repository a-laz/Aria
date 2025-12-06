"""
Swarm Engine - CrewAI Orchestration

Main orchestration engine that coordinates all AI agents to evaluate
introduction requests and produce decisions.
"""

import asyncio
import logging
from datetime import datetime, timezone
from typing import Any

from crewai import Crew, Process

from src.agents import (
    create_value_agent,
    create_vibes_agent,
    create_safety_timing_agent,
    create_broker_agent,
    VALUE_AGENT_NAME,
    VIBES_AGENT_NAME,
    SAFETY_AGENT_NAME,
    BROKER_AGENT_NAME,
    VALUE_APPROVAL_THRESHOLD,
    VIBES_APPROVAL_THRESHOLD,
    DEFAULT_APPROVAL_THRESHOLD,
    SAFETY_VETO_ENABLED,
)
from src.engine.tasks import (
    create_value_task,
    create_vibes_task,
    create_safety_task,
    create_broker_task,
    parse_agent_output,
)
from src.store.profile_store import ProfileStore
from src.events.kafka_producer import publish_decision, publish_audit, publish_vote
from config.settings import Settings

logger = logging.getLogger(__name__)


class SwarmEngineResult:
    """Result from SwarmEngine processing."""
    
    def __init__(
        self,
        approved: bool,
        reasoning: dict[str, Any],
        intro_message: str | None = None,
        agent_scores: dict[str, float] | None = None,
        raw_results: dict[str, Any] | None = None
    ):
        self.approved = approved
        self.reasoning = reasoning
        self.intro_message = intro_message
        self.agent_scores = agent_scores or {}
        self.raw_results = raw_results or {}
    
    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary."""
        return {
            "approved": self.approved,
            "reasoning": self.reasoning,
            "intro_message": self.intro_message,
            "agent_scores": self.agent_scores,
        }


class SwarmEngine:
    """
    Main orchestration engine for the Swarm introduction system.
    
    Coordinates Value, Vibes, Safety, and Broker agents to evaluate
    introduction requests and produce final decisions.
    """
    
    def __init__(
        self, 
        settings: Settings | None = None,
        profile_store: ProfileStore | None = None,
        llm=None,
        publish_events: bool = True
    ):
        """
        Initialize the SwarmEngine.
        
        Args:
            settings: Settings instance. If None, creates default.
            profile_store: ProfileStore instance. If None, creates default.
            llm: Optional LLM instance for agents. If None, uses CrewAI default.
            publish_events: Whether to publish events to Kafka (disable for testing).
        """
        self.settings = settings or Settings()
        self.profile_store = profile_store or ProfileStore(self.settings)
        self.llm = llm
        self.publish_events = publish_events
        
        # Initialize agents
        self._init_agents()
        
        logger.info("SwarmEngine initialized")
    
    def _init_agents(self):
        """Initialize all agents."""
        self.value_agent = create_value_agent(self.llm)
        self.vibes_agent = create_vibes_agent(self.llm)
        self.safety_agent = create_safety_timing_agent(self.llm)
        self.broker_agent = create_broker_agent(self.llm)
    
    async def process_intro_request(self, event: dict[str, Any]) -> SwarmEngineResult:
        """
        Process an introduction request through all agents.
        
        This is the main entry point for processing intro requests.
        
        Args:
            event: Dictionary containing:
                - requester_phone: Phone of person requesting intro
                - candidate_phone: Phone of person to be introduced
                - message_id: Original message ID
                - chat_id: Chat ID from Series
                - context: Optional context string
                - timestamp: ISO timestamp
                
        Returns:
            SwarmEngineResult with decision and reasoning
        """
        request_id = event.get("message_id", "unknown")
        logger.info(f"Processing intro request: {request_id}")
        
        try:
            # 1. Build context from Profile Store
            context = await self._build_context(event)
            
            # 2. Publish audit for request received
            if self.publish_events:
                publish_audit(
                    intro_request_id=request_id,
                    action="request_received",
                    actor="swarm_engine",
                    intro_request=event,
                    details={"context_built": True}
                )
            
            # 3. Run agents sequentially (can be parallelized in future)
            value_result = await self._run_value_agent(context)
            vibes_result = await self._run_vibes_agent(context)
            safety_result = await self._run_safety_agent(context)
            
            # 4. Publish individual votes
            if self.publish_events:
                self._publish_agent_votes(request_id, value_result, vibes_result, safety_result)
            
            # 5. Run broker for final decision
            broker_result = await self._run_broker_agent(
                context, value_result, vibes_result, safety_result
            )
            
            # 6. Build final result
            result = self._build_result(
                value_result, vibes_result, safety_result, broker_result
            )
            
            # 7. Publish decision event
            if self.publish_events:
                publish_decision(
                    intro_request_id=request_id,
                    requester_phone=event.get("requester_phone", ""),
                    candidate_phone=event.get("candidate_phone", ""),
                    approved=result.approved,
                    reasoning=result.reasoning,
                    suggested_message=result.intro_message,
                    agent_scores=result.agent_scores
                )
                
                # Publish final audit
                publish_audit(
                    intro_request_id=request_id,
                    action="decision_made",
                    actor="broker",
                    intro_request=event,
                    agent_results=result.raw_results,
                    final_decision=result.approved
                )
            
            logger.info(
                f"Intro request {request_id} processed: "
                f"approved={result.approved}, scores={result.agent_scores}"
            )
            
            return result
            
        except Exception as e:
            logger.exception(f"Error processing intro request {request_id}: {e}")
            
            # Publish error audit
            if self.publish_events:
                publish_audit(
                    intro_request_id=request_id,
                    action="processing_error",
                    actor="swarm_engine",
                    intro_request=event,
                    details={"error": str(e)}
                )
            
            # Return denied result on error
            return SwarmEngineResult(
                approved=False,
                reasoning={
                    "summary": "Processing error occurred",
                    "error": str(e)
                }
            )
    
    async def _build_context(self, event: dict[str, Any]) -> dict[str, Any]:
        """Build context dictionary for agents."""
        requester_phone = event.get("requester_phone", "")
        candidate_phone = event.get("candidate_phone", "")
        candidate_name = event.get("candidate_name", "")
        
        requester = self.profile_store.get(requester_phone)
        
        # Try to find candidate by phone first, then by name
        candidate = None
        if candidate_phone:
            candidate = self.profile_store.get(candidate_phone)
        
        # If no phone or not found by phone, try name lookup
        if candidate is None and candidate_name:
            candidate = self.profile_store.find_by_name(candidate_name)
            # If found by name, update the candidate_phone for later use
            if candidate:
                candidate_phone = candidate.phone
                event["candidate_phone"] = candidate_phone  # Update event for downstream use
                logger.info(f"Found candidate by name '{candidate_name}': {candidate_phone}")
        
        relationship = self.profile_store.get_relationship(requester_phone, candidate_phone)
        
        # Get metrics for safety checks
        recent_intros = self.profile_store.count_recent_intros(candidate_phone) if candidate_phone else 0
        requester_frequency = self.profile_store.get_request_frequency(requester_phone) if requester_phone else 0.0
        
        context = {
            "requester_profile": requester.to_store_dict() if requester else {},
            "candidate_profile": candidate.to_store_dict() if candidate else {},
            "relationship": relationship.model_dump() if relationship else {},
            "request_context": event.get("context", ""),
            "candidate_opt_in": self.profile_store.is_opted_in(candidate_phone),
            "recent_intros": recent_intros,
            "requester_frequency": requester_frequency,
            "flags": self._detect_flags(event, requester, candidate),
        }
        
        return context
    
    def _detect_flags(self, event: dict, requester, candidate) -> list[str]:
        """Detect any red flags in the request."""
        flags = []
        
        # Check for missing profiles
        if requester is None:
            flags.append("requester_no_profile")
        if candidate is None:
            flags.append("candidate_no_profile")
        
        # Check for very high request frequency
        if requester:
            freq = self.profile_store.get_request_frequency(requester.phone)
            if freq > 2.0:  # More than 2 requests per day
                flags.append("high_request_frequency")
        
        # Add more flag detection as needed
        
        return flags
    
    async def _run_value_agent(self, context: dict[str, Any]) -> dict[str, Any]:
        """Run the value agent and return parsed results."""
        task = create_value_task(self.value_agent, context)
        
        crew = Crew(
            agents=[self.value_agent],
            tasks=[task],
            process=Process.sequential,
            verbose=True
        )
        
        raw_output = await asyncio.to_thread(crew.kickoff)
        
        try:
            result = parse_agent_output(str(raw_output))
            result["agent"] = VALUE_AGENT_NAME
            return result
        except ValueError as e:
            logger.warning(f"Failed to parse value agent output: {e}")
            return {
                "agent": VALUE_AGENT_NAME,
                "score": 50,
                "reasoning": str(raw_output),
                "parse_error": str(e)
            }
    
    async def _run_vibes_agent(self, context: dict[str, Any]) -> dict[str, Any]:
        """Run the vibes agent and return parsed results."""
        task = create_vibes_task(self.vibes_agent, context)
        
        crew = Crew(
            agents=[self.vibes_agent],
            tasks=[task],
            process=Process.sequential,
            verbose=True
        )
        
        raw_output = await asyncio.to_thread(crew.kickoff)
        
        try:
            result = parse_agent_output(str(raw_output))
            result["agent"] = VIBES_AGENT_NAME
            return result
        except ValueError as e:
            logger.warning(f"Failed to parse vibes agent output: {e}")
            return {
                "agent": VIBES_AGENT_NAME,
                "score": 50,
                "reasoning": str(raw_output),
                "parse_error": str(e)
            }
    
    async def _run_safety_agent(self, context: dict[str, Any]) -> dict[str, Any]:
        """Run the safety agent and return parsed results."""
        task = create_safety_task(self.safety_agent, context)
        
        crew = Crew(
            agents=[self.safety_agent],
            tasks=[task],
            process=Process.sequential,
            verbose=True
        )
        
        raw_output = await asyncio.to_thread(crew.kickoff)
        
        try:
            result = parse_agent_output(str(raw_output))
            result["agent"] = SAFETY_AGENT_NAME
            # Convert decision to boolean for consistency
            result["approved"] = result.get("decision", "").upper() == "APPROVE"
            return result
        except ValueError as e:
            logger.warning(f"Failed to parse safety agent output: {e}")
            # Default to BLOCK on parse error for safety
            return {
                "agent": SAFETY_AGENT_NAME,
                "decision": "BLOCK",
                "approved": False,
                "reasoning": str(raw_output),
                "parse_error": str(e)
            }
    
    async def _run_broker_agent(
        self, 
        context: dict[str, Any],
        value_result: dict[str, Any],
        vibes_result: dict[str, Any],
        safety_result: dict[str, Any]
    ) -> dict[str, Any]:
        """Run the broker agent for final decision."""
        import json
        
        task = create_broker_task(
            self.broker_agent,
            context,
            value_result=json.dumps(value_result, indent=2),
            vibes_result=json.dumps(vibes_result, indent=2),
            safety_result=json.dumps(safety_result, indent=2)
        )
        
        crew = Crew(
            agents=[self.broker_agent],
            tasks=[task],
            process=Process.sequential,
            verbose=True
        )
        
        raw_output = await asyncio.to_thread(crew.kickoff)
        
        try:
            result = parse_agent_output(str(raw_output))
            result["agent"] = BROKER_AGENT_NAME
            return result
        except ValueError as e:
            logger.warning(f"Failed to parse broker agent output: {e}")
            
            # Make decision based on other agents
            return self._fallback_broker_decision(value_result, vibes_result, safety_result)
    
    def _fallback_broker_decision(
        self,
        value_result: dict[str, Any],
        vibes_result: dict[str, Any],
        safety_result: dict[str, Any]
    ) -> dict[str, Any]:
        """Fallback decision logic if broker agent fails to parse."""
        # Safety veto always applies
        if SAFETY_VETO_ENABLED and not safety_result.get("approved", False):
            return {
                "agent": BROKER_AGENT_NAME,
                "approved": False,
                "reasoning": {
                    "summary": "Safety check failed",
                    "safety_weight": "Safety veto applied"
                },
                "intro_message": None,
                "denial_reason": safety_result.get("reasoning", "Safety concerns"),
                "fallback": True
            }
        
        # Calculate average score
        value_score = value_result.get("score", 50)
        vibes_score = vibes_result.get("score", 50)
        avg_score = (value_score + vibes_score) / 2
        
        approved = avg_score >= DEFAULT_APPROVAL_THRESHOLD
        
        return {
            "agent": BROKER_AGENT_NAME,
            "approved": approved,
            "reasoning": {
                "summary": f"Average score: {avg_score:.1f}",
                "value_weight": f"Score: {value_score}",
                "vibes_weight": f"Score: {vibes_score}",
                "safety_weight": "Approved"
            },
            "intro_message": None if not approved else "Would you like to meet?",
            "denial_reason": None if approved else f"Score below threshold ({avg_score:.1f} < {DEFAULT_APPROVAL_THRESHOLD})",
            "fallback": True
        }
    
    def _publish_agent_votes(
        self,
        request_id: str,
        value_result: dict[str, Any],
        vibes_result: dict[str, Any],
        safety_result: dict[str, Any]
    ):
        """Publish individual agent votes to Kafka."""
        # Value vote
        publish_vote(
            intro_request_id=request_id,
            agent_name=VALUE_AGENT_NAME,
            score=value_result.get("score", 50),
            reasoning=value_result.get("reasoning", ""),
            approved=value_result.get("score", 50) >= VALUE_APPROVAL_THRESHOLD
        )
        
        # Vibes vote
        publish_vote(
            intro_request_id=request_id,
            agent_name=VIBES_AGENT_NAME,
            score=vibes_result.get("score", 50),
            reasoning=vibes_result.get("reasoning", ""),
            approved=vibes_result.get("score", 50) >= VIBES_APPROVAL_THRESHOLD
        )
        
        # Safety vote (uses 100/0 for approve/block)
        safety_approved = safety_result.get("approved", False)
        publish_vote(
            intro_request_id=request_id,
            agent_name=SAFETY_AGENT_NAME,
            score=100.0 if safety_approved else 0.0,
            reasoning=safety_result.get("reasoning", ""),
            approved=safety_approved
        )
    
    def _build_result(
        self,
        value_result: dict[str, Any],
        vibes_result: dict[str, Any],
        safety_result: dict[str, Any],
        broker_result: dict[str, Any]
    ) -> SwarmEngineResult:
        """Build the final SwarmEngineResult from all agent outputs."""
        return SwarmEngineResult(
            approved=broker_result.get("approved", False),
            reasoning=broker_result.get("reasoning", {}),
            intro_message=broker_result.get("intro_message"),
            agent_scores={
                VALUE_AGENT_NAME: value_result.get("score", 50),
                VIBES_AGENT_NAME: vibes_result.get("score", 50),
                SAFETY_AGENT_NAME: 100.0 if safety_result.get("approved", False) else 0.0,
            },
            raw_results={
                VALUE_AGENT_NAME: value_result,
                VIBES_AGENT_NAME: vibes_result,
                SAFETY_AGENT_NAME: safety_result,
                BROKER_AGENT_NAME: broker_result,
            }
        )


# Convenience function to create and run engine
async def process_intro(event: dict[str, Any], settings: Settings | None = None) -> SwarmEngineResult:
    """
    Convenience function to process an intro request.
    
    Args:
        event: Intro request event dictionary
        settings: Optional settings instance
        
    Returns:
        SwarmEngineResult with decision
    """
    engine = SwarmEngine(settings=settings)
    return await engine.process_intro_request(event)

