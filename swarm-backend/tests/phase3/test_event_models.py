"""
Tests for Phase 3: Event Models

Tests the Pydantic event models for serialization, deserialization,
and validation.
"""

import sys
import pytest
from datetime import datetime, timezone

sys.path.insert(0, '/Users/user/series_hackathon/swarm-backend')


class TestEventType:
    """Test the EventType enum."""
    
    def test_event_type_values(self):
        """Test all event types have correct string values."""
        from src.models.events import EventType
        
        assert EventType.INTRO_REQUEST.value == "intro_request"
        assert EventType.OPT_IN_REPLY.value == "opt_in_reply"
        assert EventType.PROPOSAL.value == "proposal"
        assert EventType.VOTE.value == "vote"
        assert EventType.DECISION.value == "decision"
        assert EventType.AUDIT.value == "audit"
    
    def test_event_type_from_string(self):
        """Test creating EventType from string."""
        from src.models.events import EventType
        
        assert EventType("intro_request") == EventType.INTRO_REQUEST
        assert EventType("decision") == EventType.DECISION
    
    def test_invalid_event_type_raises(self):
        """Test invalid event type raises ValueError."""
        from src.models.events import EventType
        
        with pytest.raises(ValueError):
            EventType("invalid_type")


class TestIntroRequestEvent:
    """Test the IntroRequestEvent model."""
    
    def test_create_minimal(self):
        """Test creating event with minimal required fields."""
        from src.models.events import IntroRequestEvent, EventType
        
        event = IntroRequestEvent(
            requester_phone="+15551234567",
            candidate_phone="+15559876543",
            message_id="msg-123",
            chat_id="chat-456"
        )
        
        assert event.type == EventType.INTRO_REQUEST
        assert event.requester_phone == "+15551234567"
        assert event.candidate_phone == "+15559876543"
        assert event.message_id == "msg-123"
        assert event.chat_id == "chat-456"
        assert event.context is None
        assert event.event_id is not None
        assert event.timestamp is not None
    
    def test_create_with_all_fields(self):
        """Test creating event with all fields."""
        from src.models.events import IntroRequestEvent
        
        event = IntroRequestEvent(
            requester_phone="+15551234567",
            candidate_phone="+15559876543",
            message_id="msg-123",
            chat_id="chat-456",
            context="Want to connect about AI",
            candidate_name="Bob Smith",
            detection_confidence=0.95
        )
        
        assert event.context == "Want to connect about AI"
        assert event.candidate_name == "Bob Smith"
        assert event.detection_confidence == 0.95
    
    def test_to_kafka_dict(self):
        """Test serialization to Kafka-compatible dict."""
        from src.models.events import IntroRequestEvent
        
        event = IntroRequestEvent(
            requester_phone="+15551234567",
            candidate_phone="+15559876543",
            message_id="msg-123",
            chat_id="chat-456"
        )
        
        data = event.to_kafka_dict()
        
        assert isinstance(data, dict)
        assert data["type"] == "intro_request"
        assert data["requester_phone"] == "+15551234567"
        assert "timestamp" in data
        assert "event_id" in data
    
    def test_confidence_validation(self):
        """Test detection_confidence must be between 0 and 1."""
        from src.models.events import IntroRequestEvent
        from pydantic import ValidationError
        
        # Valid confidence
        event = IntroRequestEvent(
            requester_phone="+15551234567",
            candidate_phone="+15559876543",
            message_id="msg-123",
            chat_id="chat-456",
            detection_confidence=0.5
        )
        assert event.detection_confidence == 0.5
        
        # Invalid confidence (too high)
        with pytest.raises(ValidationError):
            IntroRequestEvent(
                requester_phone="+15551234567",
                candidate_phone="+15559876543",
                message_id="msg-123",
                chat_id="chat-456",
                detection_confidence=1.5
            )


class TestDecisionEvent:
    """Test the DecisionEvent model."""
    
    def test_create_approved_decision(self):
        """Test creating an approved decision."""
        from src.models.events import DecisionEvent, EventType
        
        event = DecisionEvent(
            intro_request_id="req-123",
            requester_phone="+15551234567",
            candidate_phone="+15559876543",
            approved=True,
            reasoning={"value": "High alignment", "vibes": "Good match"},
            suggested_message="Alice, meet Bob! You both love AI.",
            agent_scores={"value": 85.0, "vibes": 90.0, "safety": 100.0}
        )
        
        assert event.type == EventType.DECISION
        assert event.approved is True
        assert event.suggested_message == "Alice, meet Bob! You both love AI."
        assert event.agent_scores["value"] == 85.0
    
    def test_create_denied_decision(self):
        """Test creating a denied decision."""
        from src.models.events import DecisionEvent
        
        event = DecisionEvent(
            intro_request_id="req-123",
            requester_phone="+15551234567",
            candidate_phone="+15559876543",
            approved=False,
            reasoning={"safety": "Candidate has opted out"}
        )
        
        assert event.approved is False
        assert event.suggested_message is None
    
    def test_to_kafka_dict(self):
        """Test serialization to Kafka-compatible dict."""
        from src.models.events import DecisionEvent
        
        event = DecisionEvent(
            intro_request_id="req-123",
            requester_phone="+15551234567",
            candidate_phone="+15559876543",
            approved=True,
            reasoning={}
        )
        
        data = event.to_kafka_dict()
        
        assert data["type"] == "decision"
        assert data["approved"] is True


class TestOptInReplyEvent:
    """Test the OptInReplyEvent model."""
    
    def test_create_opt_in(self):
        """Test creating an opt-in reply."""
        from src.models.events import OptInReplyEvent, EventType
        
        event = OptInReplyEvent(
            intro_request_id="req-123",
            candidate_phone="+15559876543",
            opted_in=True,
            response_method="reaction",
            response_content="love"
        )
        
        assert event.type == EventType.OPT_IN_REPLY
        assert event.opted_in is True
        assert event.response_method == "reaction"
        assert event.response_content == "love"
    
    def test_create_opt_out(self):
        """Test creating an opt-out reply."""
        from src.models.events import OptInReplyEvent
        
        event = OptInReplyEvent(
            intro_request_id="req-123",
            candidate_phone="+15559876543",
            opted_in=False,
            response_method="message",
            response_content="No thanks"
        )
        
        assert event.opted_in is False


class TestVoteEvent:
    """Test the VoteEvent model."""
    
    def test_create_vote(self):
        """Test creating a vote event."""
        from src.models.events import VoteEvent, EventType
        
        event = VoteEvent(
            intro_request_id="req-123",
            agent_name="value_agent",
            score=85.0,
            reasoning="Strong value alignment on innovation and collaboration",
            approved=True
        )
        
        assert event.type == EventType.VOTE
        assert event.agent_name == "value_agent"
        assert event.score == 85.0
        assert event.approved is True
    
    def test_score_validation(self):
        """Test score must be between 0 and 100."""
        from src.models.events import VoteEvent
        from pydantic import ValidationError
        
        # Valid score
        event = VoteEvent(
            intro_request_id="req-123",
            agent_name="test",
            score=50.0,
            reasoning="test",
            approved=True
        )
        assert event.score == 50.0
        
        # Invalid score (too high)
        with pytest.raises(ValidationError):
            VoteEvent(
                intro_request_id="req-123",
                agent_name="test",
                score=150.0,
                reasoning="test",
                approved=True
            )


class TestAuditEvent:
    """Test the AuditEvent model."""
    
    def test_create_audit_event(self):
        """Test creating an audit event."""
        from src.models.events import AuditEvent, EventType
        
        event = AuditEvent(
            intro_request_id="req-123",
            action="request_received",
            actor="webhook_server",
            details={"message_id": "msg-456"}
        )
        
        assert event.type == EventType.AUDIT
        assert event.action == "request_received"
        assert event.actor == "webhook_server"
        assert event.details["message_id"] == "msg-456"
    
    def test_create_decision_audit(self):
        """Test creating a decision audit event."""
        from src.models.events import AuditEvent
        
        event = AuditEvent(
            intro_request_id="req-123",
            action="decision_made",
            actor="broker_orchestrator",
            agent_results={"value": 85, "vibes": 90},
            final_decision=True
        )
        
        assert event.final_decision is True
        assert event.agent_results["value"] == 85


class TestParseEvent:
    """Test the parse_event utility function."""
    
    def test_parse_intro_request(self):
        """Test parsing intro request from dict."""
        from src.models.events import parse_event, IntroRequestEvent
        
        data = {
            "type": "intro_request",
            "requester_phone": "+15551234567",
            "candidate_phone": "+15559876543",
            "message_id": "msg-123",
            "chat_id": "chat-456"
        }
        
        event = parse_event(data)
        
        assert isinstance(event, IntroRequestEvent)
        assert event.requester_phone == "+15551234567"
    
    def test_parse_decision(self):
        """Test parsing decision from dict."""
        from src.models.events import parse_event, DecisionEvent
        
        data = {
            "type": "decision",
            "intro_request_id": "req-123",
            "requester_phone": "+15551234567",
            "candidate_phone": "+15559876543",
            "approved": True,
            "reasoning": {}
        }
        
        event = parse_event(data)
        
        assert isinstance(event, DecisionEvent)
        assert event.approved is True
    
    def test_parse_missing_type_raises(self):
        """Test parsing without type field raises error."""
        from src.models.events import parse_event
        
        data = {"requester_phone": "+15551234567"}
        
        with pytest.raises(ValueError, match="must include 'type' field"):
            parse_event(data)
    
    def test_parse_unknown_type_raises(self):
        """Test parsing unknown type raises error."""
        from src.models.events import parse_event
        
        data = {"type": "unknown_event"}
        
        with pytest.raises(ValueError, match="Unknown event type"):
            parse_event(data)


class TestAgentVote:
    """Test the AgentVote model."""
    
    def test_create_agent_vote(self):
        """Test creating an agent vote."""
        from src.models.events import AgentVote
        
        vote = AgentVote(
            agent_name="value_agent",
            score=85.0,
            reasoning="Good alignment",
            approved=True
        )
        
        assert vote.agent_name == "value_agent"
        assert vote.score == 85.0
        assert vote.approved is True


class TestProposalEvent:
    """Test the ProposalEvent model."""
    
    def test_create_proposal(self):
        """Test creating a proposal event."""
        from src.models.events import ProposalEvent, AgentVote, EventType
        
        event = ProposalEvent(
            intro_request_id="req-123",
            requester_phone="+15551234567",
            candidate_phone="+15559876543",
            agent_votes=[
                AgentVote(agent_name="value", score=85, reasoning="Good", approved=True),
                AgentVote(agent_name="vibes", score=90, reasoning="Great", approved=True),
            ],
            proposed_message="Alice, meet Bob!"
        )
        
        assert event.type == EventType.PROPOSAL
        assert len(event.agent_votes) == 2
        assert event.proposed_message == "Alice, meet Bob!"

