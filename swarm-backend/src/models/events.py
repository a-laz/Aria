"""
Event Models for Kafka Event Layer

Defines Pydantic models for all event types in the Swarm system:
- IntroRequestEvent: Incoming intro request from webhook
- DecisionEvent: Final decision from SwarmEngine
- OptInReplyEvent: Candidate's opt-in/opt-out response
- AuditEvent: Full audit trail for demo UI
"""

from datetime import datetime, timezone
from enum import Enum
from typing import Any
from pydantic import BaseModel, Field
import uuid


class EventType(str, Enum):
    """Types of events in the Swarm system."""
    INTRO_REQUEST = "intro_request"
    OPT_IN_REPLY = "opt_in_reply"
    PROPOSAL = "proposal"
    VOTE = "vote"
    DECISION = "decision"
    AUDIT = "audit"
    MATCH_REQUEST = "match_request"
    MATCH_FOUND = "match_found"


class BaseEvent(BaseModel):
    """Base class for all events."""
    event_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    
    def to_kafka_dict(self) -> dict[str, Any]:
        """Convert to dictionary for Kafka serialization."""
        data = self.model_dump(mode="json")
        # Ensure timestamp is ISO format string
        if isinstance(data.get("timestamp"), datetime):
            data["timestamp"] = data["timestamp"].isoformat()
        return data


class IntroRequestEvent(BaseEvent):
    """
    Event for an incoming intro request.
    
    Published when the webhook server detects an intro request pattern
    in an inbound message.
    """
    type: EventType = EventType.INTRO_REQUEST
    requester_phone: str = Field(..., description="Phone number of person requesting intro (E.164)")
    candidate_phone: str = Field(..., description="Phone number of person to be introduced (E.164)")
    message_id: str = Field(..., description="Original message ID from Series")
    chat_id: str = Field(..., description="Chat ID from Series")
    context: str | None = Field(None, description="Context about the intro request")
    candidate_name: str | None = Field(None, description="Candidate's name if detected")
    detection_confidence: float = Field(0.0, ge=0.0, le=1.0, description="Confidence score of intro detection")


class OptInReplyEvent(BaseEvent):
    """
    Event for a candidate's opt-in/opt-out response.
    
    Published when a candidate responds to an intro proposal,
    either via message or reaction.
    """
    type: EventType = EventType.OPT_IN_REPLY
    intro_request_id: str = Field(..., description="ID of the original intro request")
    candidate_phone: str = Field(..., description="Phone number of the candidate")
    opted_in: bool = Field(..., description="Whether the candidate opted in")
    response_method: str = Field("message", description="How they responded: 'message' or 'reaction'")
    response_content: str | None = Field(None, description="The actual response text or reaction type")


class AgentVote(BaseModel):
    """A single agent's vote on an intro request."""
    agent_name: str = Field(..., description="Name of the agent (e.g., 'value', 'vibes', 'safety')")
    score: float = Field(..., ge=0.0, le=100.0, description="Score from 0-100")
    reasoning: str = Field(..., description="Agent's reasoning for the score")
    approved: bool = Field(..., description="Whether this agent approves")


class ProposalEvent(BaseEvent):
    """
    Event for an intro proposal being generated.
    
    Published when all agents have voted and a proposal is ready.
    """
    type: EventType = EventType.PROPOSAL
    intro_request_id: str = Field(..., description="ID of the original intro request")
    requester_phone: str = Field(..., description="Phone number of requester")
    candidate_phone: str = Field(..., description="Phone number of candidate")
    agent_votes: list[AgentVote] = Field(default_factory=list, description="Votes from each agent")
    proposed_message: str | None = Field(None, description="Proposed intro message if approved")


class VoteEvent(BaseEvent):
    """
    Event for a single agent's vote.
    
    Published by each agent after evaluating an intro request.
    """
    type: EventType = EventType.VOTE
    intro_request_id: str = Field(..., description="ID of the intro request being evaluated")
    agent_name: str = Field(..., description="Name of the voting agent")
    score: float = Field(..., ge=0.0, le=100.0, description="Score from 0-100")
    reasoning: str = Field(..., description="Reasoning for the vote")
    approved: bool = Field(..., description="Whether the agent approves")


class DecisionEvent(BaseEvent):
    """
    Event for the final decision on an intro request.
    
    Published by the broker/orchestrator after aggregating all agent votes.
    """
    type: EventType = EventType.DECISION
    intro_request_id: str = Field(..., description="ID of the original intro request")
    requester_phone: str = Field(..., description="Phone number of requester")
    candidate_phone: str = Field(..., description="Phone number of candidate")
    approved: bool = Field(..., description="Final decision: approved or denied")
    reasoning: dict[str, Any] = Field(default_factory=dict, description="Aggregated reasoning from all agents")
    suggested_message: str | None = Field(None, description="Intro message to send if approved")
    agent_scores: dict[str, float] = Field(default_factory=dict, description="Scores from each agent")


class AuditEvent(BaseEvent):
    """
    Event for audit trail and demo UI.
    
    Published for each significant action to provide visibility
    into the swarm's decision-making process.
    """
    type: EventType = EventType.AUDIT
    intro_request_id: str = Field(..., description="ID of the related intro request")
    action: str = Field(..., description="Action being audited (e.g., 'request_received', 'agent_voted', 'decision_made')")
    actor: str = Field(..., description="Who performed the action (e.g., 'webhook', 'value_agent', 'broker')")
    details: dict[str, Any] = Field(default_factory=dict, description="Additional details about the action")
    intro_request: dict[str, Any] | None = Field(None, description="Full intro request data if relevant")
    agent_results: dict[str, Any] | None = Field(None, description="Agent results if relevant")
    final_decision: bool | None = Field(None, description="Final decision if this is a decision audit")


class MatchRequestEvent(BaseEvent):
    """
    Event for a match request from a user.
    
    Published when the webhook server detects a match request pattern
    in an inbound message (e.g., "I need to match with a product lead").
    """
    type: EventType = EventType.MATCH_REQUEST
    requester_phone: str = Field(..., description="Phone number of person requesting match (E.164)")
    match_criteria: str = Field(..., description="What they're looking for (e.g., 'product lead', 'engineer')")
    message_id: str = Field(..., description="Original message ID from Series")
    chat_id: str = Field(..., description="Chat ID from Series")
    context: str | None = Field(None, description="Full context of the match request")
    detection_confidence: float = Field(0.0, ge=0.0, le=1.0, description="Confidence score of match request detection")


class MatchFoundEvent(BaseEvent):
    """
    Event for when a match is found for a match request.
    
    Published by the match consumer after finding a matching profile
    from ProfileStore.
    """
    type: EventType = EventType.MATCH_FOUND
    match_request_id: str = Field(..., description="ID of the original match request event")
    requester_phone: str = Field(..., description="Phone number of original requester")
    matched_profile: dict[str, Any] = Field(..., description="Profile data of the matched user")
    match_score: float = Field(..., ge=0.0, le=100.0, description="Relevance score of the match (0-100)")
    challenge_ready: bool = Field(True, description="Whether challenge can be generated for this match")


# Type alias for any event
SwarmEvent = IntroRequestEvent | OptInReplyEvent | ProposalEvent | VoteEvent | DecisionEvent | AuditEvent | MatchRequestEvent | MatchFoundEvent


def parse_event(data: dict[str, Any]) -> SwarmEvent:
    """
    Parse a dictionary into the appropriate event type.
    
    Args:
        data: Dictionary with event data, must include 'type' field
        
    Returns:
        Parsed event model
        
    Raises:
        ValueError: If event type is unknown or missing
    """
    event_type = data.get("type")
    
    if not event_type:
        raise ValueError("Event data must include 'type' field")
    
    event_classes = {
        EventType.INTRO_REQUEST: IntroRequestEvent,
        EventType.OPT_IN_REPLY: OptInReplyEvent,
        EventType.PROPOSAL: ProposalEvent,
        EventType.VOTE: VoteEvent,
        EventType.DECISION: DecisionEvent,
        EventType.AUDIT: AuditEvent,
        EventType.MATCH_REQUEST: MatchRequestEvent,
        EventType.MATCH_FOUND: MatchFoundEvent,
    }
    
    # Handle both string and EventType enum
    if isinstance(event_type, str):
        try:
            event_type = EventType(event_type)
        except ValueError:
            raise ValueError(f"Unknown event type: {event_type}")
    
    event_class = event_classes.get(event_type)
    if not event_class:
        raise ValueError(f"No event class for type: {event_type}")
    
    return event_class(**data)

