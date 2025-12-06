"""
Tests for Demo Controls Component

Tests the event generation functions used for demo mode
and test event injection.
"""

import pytest
from unittest.mock import Mock, patch
from datetime import datetime

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from ui.swarm_council.components.demo_controls import (
    TEST_PROFILES,
    SAMPLE_CONTEXTS,
    generate_event_id,
    generate_timestamp,
    create_intro_request_event,
    create_vote_event,
    create_decision_event,
    create_audit_event,
    inject_event,
    simulate_full_flow,
)
from ui.swarm_council.services.event_store import EventStore


# ============================================================================
# Test Profile Fixtures
# ============================================================================

class TestTestProfiles:
    """Test the pre-defined test profiles."""
    
    def test_profiles_exist(self):
        """Test that test profiles are defined."""
        assert len(TEST_PROFILES) >= 3
    
    def test_profiles_have_required_fields(self):
        """Test all profiles have required fields."""
        required_fields = {"name", "phone", "interests", "values"}
        
        for profile in TEST_PROFILES:
            assert required_fields.issubset(profile.keys())
    
    def test_profiles_have_valid_phones(self):
        """Test profiles have valid E.164 phone numbers."""
        for profile in TEST_PROFILES:
            phone = profile["phone"]
            assert phone.startswith("+")
            assert len(phone) >= 10
    
    def test_profiles_have_interests(self):
        """Test all profiles have at least one interest."""
        for profile in TEST_PROFILES:
            assert len(profile["interests"]) >= 1
    
    def test_profiles_have_values(self):
        """Test all profiles have at least one value."""
        for profile in TEST_PROFILES:
            assert len(profile["values"]) >= 1


class TestSampleContexts:
    """Test sample context strings."""
    
    def test_contexts_exist(self):
        """Test sample contexts are defined."""
        assert len(SAMPLE_CONTEXTS) >= 3
    
    def test_contexts_are_strings(self):
        """Test all contexts are non-empty strings."""
        for context in SAMPLE_CONTEXTS:
            assert isinstance(context, str)
            assert len(context) > 0


# ============================================================================
# Event ID and Timestamp Generation
# ============================================================================

class TestEventIdGeneration:
    """Test event ID generation."""
    
    def test_generate_event_id_returns_string(self):
        """Test event ID is a string."""
        result = generate_event_id()
        assert isinstance(result, str)
    
    def test_generate_event_id_is_uuid_format(self):
        """Test event ID looks like a UUID."""
        result = generate_event_id()
        # UUID format: 8-4-4-4-12 characters
        parts = result.split("-")
        assert len(parts) == 5
        assert len(parts[0]) == 8
        assert len(parts[1]) == 4
        assert len(parts[2]) == 4
        assert len(parts[3]) == 4
        assert len(parts[4]) == 12
    
    def test_generate_event_id_unique(self):
        """Test event IDs are unique."""
        ids = {generate_event_id() for _ in range(100)}
        assert len(ids) == 100


class TestTimestampGeneration:
    """Test timestamp generation."""
    
    def test_generate_timestamp_returns_string(self):
        """Test timestamp is a string."""
        result = generate_timestamp()
        assert isinstance(result, str)
    
    def test_generate_timestamp_is_iso_format(self):
        """Test timestamp is ISO format."""
        result = generate_timestamp()
        # Should be parseable as ISO format
        from datetime import datetime
        # Remove the +00:00 timezone for parsing
        datetime.fromisoformat(result.replace("Z", "+00:00"))
    
    def test_generate_timestamp_is_recent(self):
        """Test timestamp is close to current time."""
        from datetime import timezone
        before = datetime.now(timezone.utc).replace(tzinfo=None)
        result = generate_timestamp()
        after = datetime.now(timezone.utc).replace(tzinfo=None)
        
        # Parse and compare (strip timezone for comparison)
        ts = datetime.fromisoformat(result.replace("Z", "+00:00")).replace(tzinfo=None)
        
        # Should be between before and after (roughly)
        assert ts.year == before.year
        assert ts.month == before.month
        assert ts.day == before.day


# ============================================================================
# Intro Request Event Tests
# ============================================================================

class TestCreateIntroRequestEvent:
    """Test intro request event creation."""
    
    def test_creates_intro_request_type(self):
        """Test event has correct type."""
        event = create_intro_request_event(
            requester_phone="+15551234567",
            candidate_phone="+15559876543"
        )
        assert event["type"] == "intro_request"
    
    def test_includes_phones(self):
        """Test event includes phone numbers."""
        event = create_intro_request_event(
            requester_phone="+15551234567",
            candidate_phone="+15559876543"
        )
        assert event["requester_phone"] == "+15551234567"
        assert event["candidate_phone"] == "+15559876543"
    
    def test_includes_event_id(self):
        """Test event has an event_id."""
        event = create_intro_request_event(
            requester_phone="+15551234567",
            candidate_phone="+15559876543"
        )
        assert "event_id" in event
        assert len(event["event_id"]) > 0
    
    def test_includes_message_and_chat_ids(self):
        """Test event has message and chat IDs."""
        event = create_intro_request_event(
            requester_phone="+15551234567",
            candidate_phone="+15559876543"
        )
        assert "message_id" in event
        assert "chat_id" in event
        assert event["message_id"].startswith("msg-")
        assert event["chat_id"].startswith("chat-")
    
    def test_includes_timestamp(self):
        """Test event has timestamp."""
        event = create_intro_request_event(
            requester_phone="+15551234567",
            candidate_phone="+15559876543"
        )
        assert "timestamp" in event
    
    def test_uses_custom_context(self):
        """Test custom context is used."""
        event = create_intro_request_event(
            requester_phone="+15551234567",
            candidate_phone="+15559876543",
            context="Custom context"
        )
        assert event["context"] == "Custom context"
    
    def test_uses_random_context_when_not_provided(self):
        """Test random context is used when not provided."""
        event = create_intro_request_event(
            requester_phone="+15551234567",
            candidate_phone="+15559876543"
        )
        assert event["context"] in SAMPLE_CONTEXTS


# ============================================================================
# Vote Event Tests
# ============================================================================

class TestCreateVoteEvent:
    """Test vote event creation."""
    
    def test_creates_vote_type(self):
        """Test event has correct type."""
        event = create_vote_event(
            intro_request_id="req-123",
            agent_name="value"
        )
        assert event["type"] == "vote"
    
    def test_includes_intro_request_id(self):
        """Test event includes intro request ID."""
        event = create_vote_event(
            intro_request_id="req-123",
            agent_name="value"
        )
        assert event["intro_request_id"] == "req-123"
    
    def test_includes_agent_name(self):
        """Test event includes agent name."""
        event = create_vote_event(
            intro_request_id="req-123",
            agent_name="vibes"
        )
        assert event["agent_name"] == "vibes"
    
    def test_uses_provided_score(self):
        """Test provided score is used."""
        event = create_vote_event(
            intro_request_id="req-123",
            agent_name="value",
            score=85.5
        )
        assert event["score"] == 85.5
    
    def test_generates_random_score_when_not_provided(self):
        """Test random score is generated."""
        event = create_vote_event(
            intro_request_id="req-123",
            agent_name="value"
        )
        assert 40 <= event["score"] <= 95
    
    def test_uses_provided_approved(self):
        """Test provided approved flag is used."""
        event = create_vote_event(
            intro_request_id="req-123",
            agent_name="value",
            score=50.0,
            approved=True
        )
        assert event["approved"] is True
    
    def test_derives_approved_from_score(self):
        """Test approved is derived from score when not provided."""
        high_score_event = create_vote_event(
            intro_request_id="req-123",
            agent_name="value",
            score=80.0
        )
        assert high_score_event["approved"] is True
        
        low_score_event = create_vote_event(
            intro_request_id="req-123",
            agent_name="value",
            score=40.0
        )
        assert low_score_event["approved"] is False
    
    def test_uses_provided_reasoning(self):
        """Test provided reasoning is used."""
        event = create_vote_event(
            intro_request_id="req-123",
            agent_name="value",
            reasoning="Custom reasoning"
        )
        assert event["reasoning"] == "Custom reasoning"
    
    def test_generates_reasoning_when_not_provided(self):
        """Test reasoning is generated for known agents."""
        for agent in ["value", "vibes", "safety"]:
            event = create_vote_event(
                intro_request_id="req-123",
                agent_name=agent
            )
            assert len(event["reasoning"]) > 0


# ============================================================================
# Decision Event Tests
# ============================================================================

class TestCreateDecisionEvent:
    """Test decision event creation."""
    
    def test_creates_decision_type(self):
        """Test event has correct type."""
        event = create_decision_event(
            intro_request_id="req-123",
            requester_phone="+15551234567",
            candidate_phone="+15559876543"
        )
        assert event["type"] == "decision"
    
    def test_includes_phones(self):
        """Test event includes phone numbers."""
        event = create_decision_event(
            intro_request_id="req-123",
            requester_phone="+15551234567",
            candidate_phone="+15559876543"
        )
        assert event["requester_phone"] == "+15551234567"
        assert event["candidate_phone"] == "+15559876543"
    
    def test_includes_intro_request_id(self):
        """Test event includes intro request ID."""
        event = create_decision_event(
            intro_request_id="req-123",
            requester_phone="+15551234567",
            candidate_phone="+15559876543"
        )
        assert event["intro_request_id"] == "req-123"
    
    def test_uses_provided_approved(self):
        """Test provided approved flag is used."""
        approved_event = create_decision_event(
            intro_request_id="req-123",
            requester_phone="+15551234567",
            candidate_phone="+15559876543",
            approved=True
        )
        assert approved_event["approved"] is True
        
        denied_event = create_decision_event(
            intro_request_id="req-123",
            requester_phone="+15551234567",
            candidate_phone="+15559876543",
            approved=False
        )
        assert denied_event["approved"] is False
    
    def test_uses_provided_agent_scores(self):
        """Test provided agent scores are used."""
        scores = {"value": 90.0, "vibes": 85.0, "safety": 100.0}
        event = create_decision_event(
            intro_request_id="req-123",
            requester_phone="+15551234567",
            candidate_phone="+15559876543",
            agent_scores=scores
        )
        assert event["agent_scores"] == scores
    
    def test_generates_agent_scores_when_not_provided(self):
        """Test agent scores are generated."""
        event = create_decision_event(
            intro_request_id="req-123",
            requester_phone="+15551234567",
            candidate_phone="+15559876543"
        )
        assert "agent_scores" in event
        assert "value" in event["agent_scores"]
        assert "vibes" in event["agent_scores"]
        assert "safety" in event["agent_scores"]
    
    def test_derives_approved_from_scores(self):
        """Test approved is derived from agent scores."""
        # High scores should approve
        high_scores = {"value": 90.0, "vibes": 85.0, "safety": 95.0}
        approved_event = create_decision_event(
            intro_request_id="req-123",
            requester_phone="+15551234567",
            candidate_phone="+15559876543",
            agent_scores=high_scores
        )
        assert approved_event["approved"] is True
        
        # Low safety should deny
        low_safety = {"value": 90.0, "vibes": 85.0, "safety": 50.0}
        denied_event = create_decision_event(
            intro_request_id="req-123",
            requester_phone="+15551234567",
            candidate_phone="+15559876543",
            agent_scores=low_safety
        )
        assert denied_event["approved"] is False
    
    def test_includes_suggested_message_when_approved(self):
        """Test suggested message is included when approved."""
        event = create_decision_event(
            intro_request_id="req-123",
            requester_phone="+15551234567",
            candidate_phone="+15559876543",
            approved=True
        )
        assert event["suggested_message"] is not None
        assert len(event["suggested_message"]) > 0
    
    def test_includes_reasoning(self):
        """Test reasoning is included."""
        event = create_decision_event(
            intro_request_id="req-123",
            requester_phone="+15551234567",
            candidate_phone="+15559876543"
        )
        assert "reasoning" in event
        assert isinstance(event["reasoning"], dict)


# ============================================================================
# Audit Event Tests
# ============================================================================

class TestCreateAuditEvent:
    """Test audit event creation."""
    
    def test_creates_audit_type(self):
        """Test event has correct type."""
        event = create_audit_event(
            intro_request_id="req-123",
            action="decision_made",
            actor="broker"
        )
        assert event["type"] == "audit"
    
    def test_includes_intro_request_id(self):
        """Test event includes intro request ID."""
        event = create_audit_event(
            intro_request_id="req-123",
            action="decision_made",
            actor="broker"
        )
        assert event["intro_request_id"] == "req-123"
    
    def test_includes_action(self):
        """Test event includes action."""
        event = create_audit_event(
            intro_request_id="req-123",
            action="agent_voted",
            actor="value_agent"
        )
        assert event["action"] == "agent_voted"
    
    def test_includes_actor(self):
        """Test event includes actor."""
        event = create_audit_event(
            intro_request_id="req-123",
            action="decision_made",
            actor="broker"
        )
        assert event["actor"] == "broker"
    
    def test_includes_final_decision(self):
        """Test event includes final decision when provided."""
        event = create_audit_event(
            intro_request_id="req-123",
            action="decision_made",
            actor="broker",
            final_decision=True
        )
        assert event["final_decision"] is True
    
    def test_includes_timestamp(self):
        """Test event has timestamp."""
        event = create_audit_event(
            intro_request_id="req-123",
            action="decision_made",
            actor="broker"
        )
        assert "timestamp" in event


# ============================================================================
# Event Injection Tests
# ============================================================================

class TestInjectEvent:
    """Test event injection function."""
    
    def test_inject_adds_to_store(self):
        """Test inject_event adds event to store."""
        mock_store = Mock(spec=EventStore)
        
        with patch('ui.swarm_council.components.demo_controls.get_event_store') as mock_get:
            mock_get.return_value = mock_store
            
            event = {"type": "test", "event_id": "test-123"}
            inject_event(event)
            
            mock_store.add_event.assert_called_once_with(event)


# ============================================================================
# Simulate Full Flow Tests
# ============================================================================

class TestSimulateFullFlow:
    """Test full flow simulation."""
    
    def test_simulate_creates_multiple_events(self):
        """Test simulation creates multiple event types."""
        mock_store = Mock(spec=EventStore)
        
        with patch('ui.swarm_council.components.demo_controls.get_event_store') as mock_get:
            mock_get.return_value = mock_store
            
            simulate_full_flow(0, 1)
            
            # Should add multiple events
            assert mock_store.add_event.call_count >= 5
    
    def test_simulate_creates_intro_request(self):
        """Test simulation creates intro request."""
        mock_store = Mock(spec=EventStore)
        events = []
        mock_store.add_event.side_effect = lambda e: events.append(e)
        
        with patch('ui.swarm_council.components.demo_controls.get_event_store') as mock_get:
            mock_get.return_value = mock_store
            
            simulate_full_flow(0, 1)
            
            intro_requests = [e for e in events if e["type"] == "intro_request"]
            assert len(intro_requests) == 1
    
    def test_simulate_creates_votes(self):
        """Test simulation creates votes for all agents."""
        mock_store = Mock(spec=EventStore)
        events = []
        mock_store.add_event.side_effect = lambda e: events.append(e)
        
        with patch('ui.swarm_council.components.demo_controls.get_event_store') as mock_get:
            mock_get.return_value = mock_store
            
            simulate_full_flow(0, 1)
            
            votes = [e for e in events if e["type"] == "vote"]
            assert len(votes) == 3  # value, vibes, safety
            
            agent_names = {v["agent_name"] for v in votes}
            assert agent_names == {"value", "vibes", "safety"}
    
    def test_simulate_creates_decision(self):
        """Test simulation creates decision."""
        mock_store = Mock(spec=EventStore)
        events = []
        mock_store.add_event.side_effect = lambda e: events.append(e)
        
        with patch('ui.swarm_council.components.demo_controls.get_event_store') as mock_get:
            mock_get.return_value = mock_store
            
            simulate_full_flow(0, 1)
            
            decisions = [e for e in events if e["type"] == "decision"]
            assert len(decisions) == 1
    
    def test_simulate_creates_audit(self):
        """Test simulation creates audit event."""
        mock_store = Mock(spec=EventStore)
        events = []
        mock_store.add_event.side_effect = lambda e: events.append(e)
        
        with patch('ui.swarm_council.components.demo_controls.get_event_store') as mock_get:
            mock_get.return_value = mock_store
            
            simulate_full_flow(0, 1)
            
            audits = [e for e in events if e["type"] == "audit"]
            assert len(audits) == 1
    
    def test_simulate_force_approve(self):
        """Test simulation can force approval."""
        mock_store = Mock(spec=EventStore)
        events = []
        mock_store.add_event.side_effect = lambda e: events.append(e)
        
        with patch('ui.swarm_council.components.demo_controls.get_event_store') as mock_get:
            mock_get.return_value = mock_store
            
            simulate_full_flow(0, 1, force_approve=True)
            
            decisions = [e for e in events if e["type"] == "decision"]
            assert decisions[0]["approved"] is True
    
    def test_simulate_force_deny(self):
        """Test simulation can force denial."""
        mock_store = Mock(spec=EventStore)
        events = []
        mock_store.add_event.side_effect = lambda e: events.append(e)
        
        with patch('ui.swarm_council.components.demo_controls.get_event_store') as mock_get:
            mock_get.return_value = mock_store
            
            simulate_full_flow(0, 1, force_approve=False)
            
            decisions = [e for e in events if e["type"] == "decision"]
            assert decisions[0]["approved"] is False
    
    def test_simulate_uses_correct_profiles(self):
        """Test simulation uses correct profile phone numbers."""
        mock_store = Mock(spec=EventStore)
        events = []
        mock_store.add_event.side_effect = lambda e: events.append(e)
        
        with patch('ui.swarm_council.components.demo_controls.get_event_store') as mock_get:
            mock_get.return_value = mock_store
            
            simulate_full_flow(0, 1)
            
            intro_request = [e for e in events if e["type"] == "intro_request"][0]
            
            assert intro_request["requester_phone"] == TEST_PROFILES[0]["phone"]
            assert intro_request["candidate_phone"] == TEST_PROFILES[1]["phone"]
    
    def test_simulate_events_have_consistent_ids(self):
        """Test all events reference the same intro request ID."""
        mock_store = Mock(spec=EventStore)
        events = []
        mock_store.add_event.side_effect = lambda e: events.append(e)
        
        with patch('ui.swarm_council.components.demo_controls.get_event_store') as mock_get:
            mock_get.return_value = mock_store
            
            simulate_full_flow(0, 1)
            
            intro_request = [e for e in events if e["type"] == "intro_request"][0]
            intro_id = intro_request["event_id"]
            
            # All other events should reference this ID
            for event in events:
                if event["type"] != "intro_request":
                    assert event["intro_request_id"] == intro_id

