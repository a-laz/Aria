"""
Tests for Component Logic

Tests the data processing and logic within UI components,
without testing Streamlit rendering.
"""

import pytest
from unittest.mock import Mock, patch, MagicMock

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from ui.swarm_council.services.event_store import EventStore


# ============================================================================
# Event Stream Component Tests
# ============================================================================

class TestEventStreamLogic:
    """Test event stream component logic."""
    
    @pytest.fixture
    def mock_event_store(self):
        """Create mock event store with sample events."""
        store = EventStore()
        
        # Add sample events
        store.add_event({
            "type": "intro_request",
            "event_id": "req-1",
            "requester_phone": "+15551234567",
            "candidate_phone": "+15559876543",
            "timestamp": "2024-01-15T10:00:00Z",
        })
        store.add_event({
            "type": "vote",
            "event_id": "vote-1",
            "intro_request_id": "req-1",
            "agent_name": "value",
            "score": 85.0,
            "approved": True,
            "timestamp": "2024-01-15T10:01:00Z",
        })
        store.add_event({
            "type": "decision",
            "event_id": "dec-1",
            "intro_request_id": "req-1",
            "approved": True,
            "agent_scores": {"value": 85.0, "vibes": 78.0, "safety": 95.0},
            "timestamp": "2024-01-15T10:02:00Z",
        })
        
        return store
    
    def test_filter_intro_requests(self, mock_event_store):
        """Test filtering for intro requests."""
        events = mock_event_store.get_events(event_type="intro_request")
        
        assert len(events) == 1
        assert all(e["type"] == "intro_request" for e in events)
    
    def test_filter_votes(self, mock_event_store):
        """Test filtering for votes."""
        events = mock_event_store.get_events(event_type="vote")
        
        assert len(events) == 1
        assert all(e["type"] == "vote" for e in events)
    
    def test_filter_decisions(self, mock_event_store):
        """Test filtering for decisions."""
        events = mock_event_store.get_events(event_type="decision")
        
        assert len(events) == 1
        assert all(e["type"] == "decision" for e in events)
    
    def test_event_ordering_newest_first(self, mock_event_store):
        """Test events are ordered newest first."""
        events = mock_event_store.get_events(newest_first=True)
        
        # Decision should be first (newest)
        assert events[0]["type"] == "decision"
        # Request should be last (oldest)
        assert events[-1]["type"] == "intro_request"
    
    def test_event_limit_applied(self, mock_event_store):
        """Test event limit is applied."""
        events = mock_event_store.get_events(limit=2)
        
        assert len(events) == 2
    
    def test_event_data_extraction(self, mock_event_store):
        """Test event data can be extracted for display."""
        events = mock_event_store.get_events()
        
        for event in events:
            # All events should have these fields
            assert "type" in event
            assert "event_id" in event
            assert "timestamp" in event


# ============================================================================
# Statistics Component Tests
# ============================================================================

class TestStatisticsLogic:
    """Test statistics component logic."""
    
    @pytest.fixture
    def store_with_decisions(self):
        """Create store with multiple decisions."""
        store = EventStore()
        
        # Add approved decisions
        for i in range(3):
            store.add_event({
                "type": "decision",
                "event_id": f"dec-approved-{i}",
                "approved": True,
                "agent_scores": {"value": 80.0, "vibes": 75.0, "safety": 90.0},
                "timestamp": f"2024-01-15T{10 + i}:00:00Z",
            })
        
        # Add denied decisions
        for i in range(2):
            store.add_event({
                "type": "decision",
                "event_id": f"dec-denied-{i}",
                "approved": False,
                "agent_scores": {"value": 50.0, "vibes": 45.0, "safety": 60.0},
                "timestamp": f"2024-01-15T{13 + i}:00:00Z",
            })
        
        return store
    
    def test_total_decisions_count(self, store_with_decisions):
        """Test total decisions count."""
        stats = store_with_decisions.get_statistics()
        assert stats["total_decisions"] == 5
    
    def test_approved_count(self, store_with_decisions):
        """Test approved count."""
        stats = store_with_decisions.get_statistics()
        assert stats["approved_count"] == 3
    
    def test_denied_count(self, store_with_decisions):
        """Test denied count."""
        stats = store_with_decisions.get_statistics()
        assert stats["denied_count"] == 2
    
    def test_approval_rate_calculation(self, store_with_decisions):
        """Test approval rate calculation."""
        stats = store_with_decisions.get_statistics()
        # 3 out of 5 = 60%
        assert stats["approval_rate"] == 60.0
    
    def test_average_agent_scores(self, store_with_decisions):
        """Test average agent scores calculation."""
        stats = store_with_decisions.get_statistics()
        avg_scores = stats["avg_scores"]
        
        # Approved: value=80, vibes=75, safety=90 (3 times)
        # Denied: value=50, vibes=45, safety=60 (2 times)
        # Average value: (80*3 + 50*2) / 5 = 340/5 = 68
        # Average vibes: (75*3 + 45*2) / 5 = 315/5 = 63
        # Average safety: (90*3 + 60*2) / 5 = 390/5 = 78
        
        assert avg_scores["value"] == 68.0
        assert avg_scores["vibes"] == 63.0
        assert avg_scores["safety"] == 78.0
    
    def test_statistics_with_no_decisions(self):
        """Test statistics with no decisions."""
        store = EventStore()
        stats = store.get_statistics()
        
        assert stats["total_decisions"] == 0
        assert stats["approval_rate"] == 0
    
    def test_decisions_over_time_buckets(self, store_with_decisions):
        """Test decisions over time bucketing."""
        buckets = store_with_decisions.get_decisions_over_time(bucket_count=5)
        
        # Should have bucket data
        assert len(buckets) > 0
        
        # Total across buckets should match total decisions
        total = sum(b["total"] for b in buckets)
        assert total == 5


# ============================================================================
# Agent Reasoning Component Tests
# ============================================================================

class TestAgentReasoningLogic:
    """Test agent reasoning component logic."""
    
    @pytest.fixture
    def store_with_full_flow(self):
        """Create store with complete intro flow."""
        store = EventStore()
        
        # Add intro request
        store.add_event({
            "type": "intro_request",
            "event_id": "req-1",
            "requester_phone": "+15551234567",
            "candidate_phone": "+15559876543",
            "timestamp": "2024-01-15T10:00:00Z",
        })
        
        # Add votes
        for agent, score in [("value", 85.0), ("vibes", 78.0), ("safety", 95.0)]:
            store.add_event({
                "type": "vote",
                "event_id": f"vote-{agent}",
                "intro_request_id": "req-1",
                "agent_name": agent,
                "score": score,
                "approved": score >= 60,
                "reasoning": f"{agent.title()} reasoning text",
                "timestamp": f"2024-01-15T10:01:00Z",
            })
        
        # Add decision
        store.add_event({
            "type": "decision",
            "event_id": "dec-1",
            "intro_request_id": "req-1",
            "requester_phone": "+15551234567",
            "candidate_phone": "+15559876543",
            "approved": True,
            "agent_scores": {"value": 85.0, "vibes": 78.0, "safety": 95.0},
            "reasoning": {
                "value": "Strong alignment",
                "vibes": "Good compatibility",
                "safety": "All clear",
            },
            "suggested_message": "Hey! You two should connect!",
            "timestamp": "2024-01-15T10:02:00Z",
        })
        
        return store
    
    def test_get_latest_decision(self, store_with_full_flow):
        """Test getting latest decision."""
        decision = store_with_full_flow.get_latest_decision()
        
        assert decision is not None
        assert decision["type"] == "decision"
        assert decision["approved"] is True
    
    def test_decision_contains_agent_scores(self, store_with_full_flow):
        """Test decision contains agent scores."""
        decision = store_with_full_flow.get_latest_decision()
        
        assert "agent_scores" in decision
        assert decision["agent_scores"]["value"] == 85.0
        assert decision["agent_scores"]["vibes"] == 78.0
        assert decision["agent_scores"]["safety"] == 95.0
    
    def test_decision_contains_reasoning(self, store_with_full_flow):
        """Test decision contains reasoning."""
        decision = store_with_full_flow.get_latest_decision()
        
        assert "reasoning" in decision
        assert "value" in decision["reasoning"]
        assert "vibes" in decision["reasoning"]
        assert "safety" in decision["reasoning"]
    
    def test_decision_contains_suggested_message(self, store_with_full_flow):
        """Test decision contains suggested message when approved."""
        decision = store_with_full_flow.get_latest_decision()
        
        assert decision["suggested_message"] is not None
        assert len(decision["suggested_message"]) > 0
    
    def test_get_related_votes(self, store_with_full_flow):
        """Test getting votes related to a decision."""
        decision = store_with_full_flow.get_latest_decision()
        intro_request_id = decision["intro_request_id"]
        
        votes = store_with_full_flow.get_votes(intro_request_id)
        
        assert len(votes) == 3
        
        agent_names = {v["agent_name"] for v in votes}
        assert agent_names == {"value", "vibes", "safety"}
    
    def test_vote_scores_match_decision(self, store_with_full_flow):
        """Test vote scores match decision agent_scores."""
        decision = store_with_full_flow.get_latest_decision()
        votes = store_with_full_flow.get_votes(decision["intro_request_id"])
        
        for vote in votes:
            agent = vote["agent_name"]
            expected_score = decision["agent_scores"][agent]
            assert vote["score"] == expected_score
    
    def test_no_decision_returns_none(self):
        """Test no decision returns None."""
        store = EventStore()
        decision = store.get_latest_decision()
        
        assert decision is None


# ============================================================================
# Integration Tests
# ============================================================================

class TestComponentIntegration:
    """Test component integration scenarios."""
    
    def test_full_flow_event_sequence(self):
        """Test complete event flow is captured correctly."""
        store = EventStore()
        
        # Simulate a complete flow
        store.add_event({
            "type": "intro_request",
            "event_id": "req-int-1",
            "requester_phone": "+15551111111",
            "candidate_phone": "+15552222222",
            "timestamp": "2024-01-15T10:00:00Z",
        })
        
        for i, (agent, score) in enumerate([
            ("value", 90.0),
            ("vibes", 85.0),
            ("safety", 100.0)
        ]):
            store.add_event({
                "type": "vote",
                "event_id": f"vote-int-{i}",
                "intro_request_id": "req-int-1",
                "agent_name": agent,
                "score": score,
                "approved": True,
                "timestamp": f"2024-01-15T10:0{i+1}:00Z",
            })
        
        store.add_event({
            "type": "decision",
            "event_id": "dec-int-1",
            "intro_request_id": "req-int-1",
            "approved": True,
            "agent_scores": {"value": 90.0, "vibes": 85.0, "safety": 100.0},
            "timestamp": "2024-01-15T10:04:00Z",
        })
        
        store.add_event({
            "type": "audit",
            "event_id": "audit-int-1",
            "intro_request_id": "req-int-1",
            "action": "decision_made",
            "actor": "broker",
            "final_decision": True,
            "timestamp": "2024-01-15T10:05:00Z",
        })
        
        # Verify counts
        assert store.count() == 6
        
        # Verify filtering
        assert len(store.get_events(event_type="intro_request")) == 1
        assert len(store.get_events(event_type="vote")) == 3
        assert len(store.get_events(event_type="decision")) == 1
        assert len(store.get_events(event_type="audit")) == 1
        
        # Verify statistics
        stats = store.get_statistics()
        assert stats["total_decisions"] == 1
        assert stats["approval_rate"] == 100.0
        
        # Verify latest decision
        decision = store.get_latest_decision()
        assert decision["approved"] is True
    
    def test_multiple_flows_statistics(self):
        """Test statistics across multiple intro flows."""
        store = EventStore()
        
        # Add multiple decision events
        decisions_data = [
            (True, {"value": 90, "vibes": 85, "safety": 100}),
            (True, {"value": 80, "vibes": 75, "safety": 95}),
            (False, {"value": 50, "vibes": 45, "safety": 60}),
            (True, {"value": 70, "vibes": 70, "safety": 90}),
            (False, {"value": 40, "vibes": 35, "safety": 50}),
        ]
        
        for i, (approved, scores) in enumerate(decisions_data):
            store.add_event({
                "type": "decision",
                "event_id": f"dec-multi-{i}",
                "approved": approved,
                "agent_scores": scores,
                "timestamp": f"2024-01-15T{10 + i}:00:00Z",
            })
        
        stats = store.get_statistics()
        
        # 3 approved, 2 denied = 60% approval
        assert stats["total_decisions"] == 5
        assert stats["approved_count"] == 3
        assert stats["denied_count"] == 2
        assert stats["approval_rate"] == 60.0
        
        # Check average scores
        avg_scores = stats["avg_scores"]
        expected_value_avg = (90 + 80 + 50 + 70 + 40) / 5  # 66
        assert avg_scores["value"] == expected_value_avg
    
    def test_event_store_clear_resets_all(self):
        """Test clearing event store resets everything."""
        store = EventStore()
        
        # Add some events
        for i in range(10):
            store.add_event({
                "type": "decision",
                "event_id": f"dec-clear-{i}",
                "approved": i % 2 == 0,
                "agent_scores": {},
                "timestamp": f"2024-01-15T{10 + i}:00:00Z",
            })
        
        # Verify events exist
        assert store.count() == 10
        
        # Clear
        store.clear()
        
        # Verify all cleared
        assert store.count() == 0
        assert store.get_events() == []
        assert store.get_latest_decision() is None
        
        # Statistics should reset
        stats = store.get_statistics()
        assert stats["total_events"] == 0
        assert stats["total_decisions"] == 0


# ============================================================================
# Edge Cases
# ============================================================================

class TestComponentEdgeCases:
    """Test edge cases in component logic."""
    
    def test_empty_agent_scores(self):
        """Test handling of empty agent scores."""
        store = EventStore()
        store.add_event({
            "type": "decision",
            "event_id": "dec-empty",
            "approved": True,
            "agent_scores": {},
            "timestamp": "2024-01-15T10:00:00Z",
        })
        
        stats = store.get_statistics()
        # Should not crash, averages should be 0
        assert stats["avg_scores"]["value"] == 0
        assert stats["avg_scores"]["vibes"] == 0
        assert stats["avg_scores"]["safety"] == 0
    
    def test_missing_timestamp(self):
        """Test handling of missing timestamp."""
        store = EventStore()
        store.add_event({
            "type": "intro_request",
            "event_id": "req-no-ts",
        })
        
        events = store.get_events()
        assert len(events) == 1
    
    def test_null_agent_score(self):
        """Test handling of null agent score."""
        store = EventStore()
        store.add_event({
            "type": "decision",
            "event_id": "dec-null",
            "approved": True,
            "agent_scores": {"value": None, "vibes": 80.0, "safety": 90.0},
            "timestamp": "2024-01-15T10:00:00Z",
        })
        
        # Should not crash
        stats = store.get_statistics()
        # Only vibes and safety should contribute
        assert stats["avg_scores"]["vibes"] == 80.0
        assert stats["avg_scores"]["safety"] == 90.0
    
    def test_partial_agent_scores(self):
        """Test handling of partial agent scores."""
        store = EventStore()
        store.add_event({
            "type": "decision",
            "event_id": "dec-partial",
            "approved": True,
            "agent_scores": {"value": 85.0},  # Only value, missing vibes and safety
            "timestamp": "2024-01-15T10:00:00Z",
        })
        
        stats = store.get_statistics()
        assert stats["avg_scores"]["value"] == 85.0
        assert stats["avg_scores"]["vibes"] == 0
        assert stats["avg_scores"]["safety"] == 0

