"""
Tests for EventStore Service

Tests the in-memory event storage, filtering, statistics calculation,
and thread safety.
"""

import pytest
import threading
import time
from datetime import datetime, timezone
from unittest.mock import patch

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from ui.swarm_council.services.event_store import EventStore, get_event_store


# ============================================================================
# Fixtures
# ============================================================================

@pytest.fixture
def event_store():
    """Create a fresh EventStore instance for each test."""
    return EventStore()


@pytest.fixture
def sample_intro_request():
    """Sample intro request event."""
    return {
        "type": "intro_request",
        "event_id": "req-123",
        "requester_phone": "+15551234567",
        "candidate_phone": "+15559876543",
        "message_id": "msg-456",
        "chat_id": "chat-789",
        "context": "Would like to connect about AI",
        "timestamp": "2024-01-15T10:30:00Z",
    }


@pytest.fixture
def sample_vote():
    """Sample vote event."""
    return {
        "type": "vote",
        "event_id": "vote-123",
        "intro_request_id": "req-123",
        "agent_name": "value",
        "score": 85.0,
        "approved": True,
        "reasoning": "Strong value alignment",
        "timestamp": "2024-01-15T10:31:00Z",
    }


@pytest.fixture
def sample_decision():
    """Sample decision event."""
    return {
        "type": "decision",
        "event_id": "dec-123",
        "intro_request_id": "req-123",
        "requester_phone": "+15551234567",
        "candidate_phone": "+15559876543",
        "approved": True,
        "agent_scores": {"value": 85.0, "vibes": 78.0, "safety": 95.0},
        "reasoning": {"value": "Good match", "vibes": "Compatible", "safety": "Clear"},
        "suggested_message": "Hey! You two should connect!",
        "timestamp": "2024-01-15T10:32:00Z",
    }


@pytest.fixture
def sample_audit():
    """Sample audit event."""
    return {
        "type": "audit",
        "event_id": "audit-123",
        "intro_request_id": "req-123",
        "action": "decision_made",
        "actor": "broker",
        "final_decision": True,
        "timestamp": "2024-01-15T10:33:00Z",
    }


# ============================================================================
# Basic Functionality Tests
# ============================================================================

class TestEventStoreBasics:
    """Test basic EventStore functionality."""
    
    def test_init_creates_empty_store(self, event_store):
        """Test that EventStore initializes empty."""
        assert event_store.count() == 0
        assert event_store.get_events() == []
    
    def test_add_event(self, event_store, sample_intro_request):
        """Test adding a single event."""
        event_store.add_event(sample_intro_request)
        assert event_store.count() == 1
    
    def test_add_multiple_events(self, event_store, sample_intro_request, sample_vote, sample_decision):
        """Test adding multiple events."""
        event_store.add_event(sample_intro_request)
        event_store.add_event(sample_vote)
        event_store.add_event(sample_decision)
        assert event_store.count() == 3
    
    def test_get_events_returns_all(self, event_store, sample_intro_request, sample_vote):
        """Test get_events returns all events."""
        event_store.add_event(sample_intro_request)
        event_store.add_event(sample_vote)
        
        events = event_store.get_events()
        assert len(events) == 2
    
    def test_clear_removes_all_events(self, event_store, sample_intro_request, sample_vote):
        """Test clear removes all events."""
        event_store.add_event(sample_intro_request)
        event_store.add_event(sample_vote)
        
        event_store.clear()
        assert event_store.count() == 0
        assert event_store.get_events() == []


# ============================================================================
# Filtering Tests
# ============================================================================

class TestEventStoreFiltering:
    """Test event filtering functionality."""
    
    def test_filter_by_type_intro_request(self, event_store, sample_intro_request, sample_vote, sample_decision):
        """Test filtering by intro_request type."""
        event_store.add_event(sample_intro_request)
        event_store.add_event(sample_vote)
        event_store.add_event(sample_decision)
        
        events = event_store.get_events(event_type="intro_request")
        assert len(events) == 1
        assert events[0]["type"] == "intro_request"
    
    def test_filter_by_type_vote(self, event_store, sample_intro_request, sample_vote, sample_decision):
        """Test filtering by vote type."""
        event_store.add_event(sample_intro_request)
        event_store.add_event(sample_vote)
        event_store.add_event(sample_decision)
        
        events = event_store.get_events(event_type="vote")
        assert len(events) == 1
        assert events[0]["type"] == "vote"
    
    def test_filter_by_type_decision(self, event_store, sample_intro_request, sample_vote, sample_decision):
        """Test filtering by decision type."""
        event_store.add_event(sample_intro_request)
        event_store.add_event(sample_vote)
        event_store.add_event(sample_decision)
        
        events = event_store.get_events(event_type="decision")
        assert len(events) == 1
        assert events[0]["type"] == "decision"
    
    def test_filter_all_returns_everything(self, event_store, sample_intro_request, sample_vote, sample_decision):
        """Test 'All' filter returns all events."""
        event_store.add_event(sample_intro_request)
        event_store.add_event(sample_vote)
        event_store.add_event(sample_decision)
        
        events = event_store.get_events(event_type="All")
        assert len(events) == 3
    
    def test_filter_nonexistent_type(self, event_store, sample_intro_request):
        """Test filtering by non-existent type returns empty."""
        event_store.add_event(sample_intro_request)
        
        events = event_store.get_events(event_type="nonexistent")
        assert len(events) == 0
    
    def test_limit_events(self, event_store):
        """Test limiting number of returned events."""
        for i in range(10):
            event_store.add_event({
                "type": "intro_request",
                "event_id": f"req-{i}",
                "timestamp": f"2024-01-15T10:{i:02d}:00Z",
            })
        
        events = event_store.get_events(limit=5)
        assert len(events) == 5
    
    def test_newest_first_ordering(self, event_store):
        """Test events are returned newest first by default."""
        event_store.add_event({
            "type": "intro_request",
            "event_id": "req-1",
            "timestamp": "2024-01-15T10:00:00Z",
        })
        event_store.add_event({
            "type": "intro_request",
            "event_id": "req-2",
            "timestamp": "2024-01-15T11:00:00Z",
        })
        
        events = event_store.get_events(newest_first=True)
        assert events[0]["event_id"] == "req-2"
        assert events[1]["event_id"] == "req-1"
    
    def test_oldest_first_ordering(self, event_store):
        """Test events can be returned oldest first."""
        event_store.add_event({
            "type": "intro_request",
            "event_id": "req-1",
            "timestamp": "2024-01-15T10:00:00Z",
        })
        event_store.add_event({
            "type": "intro_request",
            "event_id": "req-2",
            "timestamp": "2024-01-15T11:00:00Z",
        })
        
        events = event_store.get_events(newest_first=False)
        assert events[0]["event_id"] == "req-1"
        assert events[1]["event_id"] == "req-2"


# ============================================================================
# Decision and Vote Queries
# ============================================================================

class TestEventStoreQueries:
    """Test specialized query methods."""
    
    def test_get_decisions(self, event_store, sample_intro_request, sample_vote, sample_decision):
        """Test get_decisions returns only decisions."""
        event_store.add_event(sample_intro_request)
        event_store.add_event(sample_vote)
        event_store.add_event(sample_decision)
        
        decisions = event_store.get_decisions()
        assert len(decisions) == 1
        assert decisions[0]["type"] == "decision"
    
    def test_get_votes(self, event_store, sample_intro_request, sample_vote, sample_decision):
        """Test get_votes returns only votes."""
        event_store.add_event(sample_intro_request)
        event_store.add_event(sample_vote)
        event_store.add_event(sample_decision)
        
        votes = event_store.get_votes()
        assert len(votes) == 1
        assert votes[0]["type"] == "vote"
    
    def test_get_votes_by_intro_request(self, event_store):
        """Test filtering votes by intro_request_id."""
        event_store.add_event({
            "type": "vote",
            "event_id": "vote-1",
            "intro_request_id": "req-123",
            "agent_name": "value",
            "score": 80.0,
            "timestamp": "2024-01-15T10:00:00Z",
        })
        event_store.add_event({
            "type": "vote",
            "event_id": "vote-2",
            "intro_request_id": "req-456",
            "agent_name": "value",
            "score": 70.0,
            "timestamp": "2024-01-15T10:01:00Z",
        })
        
        votes = event_store.get_votes(intro_request_id="req-123")
        assert len(votes) == 1
        assert votes[0]["intro_request_id"] == "req-123"
    
    def test_get_latest_decision(self, event_store):
        """Test get_latest_decision returns most recent."""
        event_store.add_event({
            "type": "decision",
            "event_id": "dec-1",
            "approved": True,
            "timestamp": "2024-01-15T10:00:00Z",
        })
        event_store.add_event({
            "type": "decision",
            "event_id": "dec-2",
            "approved": False,
            "timestamp": "2024-01-15T11:00:00Z",
        })
        
        latest = event_store.get_latest_decision()
        assert latest["event_id"] == "dec-2"
    
    def test_get_latest_decision_empty(self, event_store):
        """Test get_latest_decision returns None when no decisions."""
        assert event_store.get_latest_decision() is None
    
    def test_get_latest_audit(self, event_store, sample_audit):
        """Test get_latest_audit."""
        event_store.add_event(sample_audit)
        
        latest = event_store.get_latest_audit()
        assert latest["type"] == "audit"
        assert latest["action"] == "decision_made"
    
    def test_get_latest_audit_empty(self, event_store):
        """Test get_latest_audit returns None when no audits."""
        assert event_store.get_latest_audit() is None


# ============================================================================
# Statistics Tests
# ============================================================================

class TestEventStoreStatistics:
    """Test statistics calculation."""
    
    def test_statistics_empty_store(self, event_store):
        """Test statistics with empty store."""
        stats = event_store.get_statistics()
        
        assert stats["total_events"] == 0
        assert stats["total_requests"] == 0
        assert stats["total_decisions"] == 0
        assert stats["approval_rate"] == 0
    
    def test_statistics_counts(self, event_store, sample_intro_request, sample_vote, sample_decision):
        """Test event type counts in statistics."""
        event_store.add_event(sample_intro_request)
        event_store.add_event(sample_vote)
        event_store.add_event(sample_decision)
        
        stats = event_store.get_statistics()
        
        assert stats["total_events"] == 3
        assert stats["total_requests"] == 1
        assert stats["total_decisions"] == 1
        assert stats["total_votes"] == 1
    
    def test_statistics_approval_rate_all_approved(self, event_store):
        """Test approval rate calculation with all approved."""
        for i in range(5):
            event_store.add_event({
                "type": "decision",
                "event_id": f"dec-{i}",
                "approved": True,
                "agent_scores": {},
                "timestamp": f"2024-01-15T10:{i:02d}:00Z",
            })
        
        stats = event_store.get_statistics()
        assert stats["approval_rate"] == 100.0
        assert stats["approved_count"] == 5
        assert stats["denied_count"] == 0
    
    def test_statistics_approval_rate_all_denied(self, event_store):
        """Test approval rate calculation with all denied."""
        for i in range(5):
            event_store.add_event({
                "type": "decision",
                "event_id": f"dec-{i}",
                "approved": False,
                "agent_scores": {},
                "timestamp": f"2024-01-15T10:{i:02d}:00Z",
            })
        
        stats = event_store.get_statistics()
        assert stats["approval_rate"] == 0.0
        assert stats["approved_count"] == 0
        assert stats["denied_count"] == 5
    
    def test_statistics_approval_rate_mixed(self, event_store):
        """Test approval rate with mixed decisions."""
        # 3 approved, 2 denied = 60% approval rate
        for i in range(3):
            event_store.add_event({
                "type": "decision",
                "event_id": f"dec-approved-{i}",
                "approved": True,
                "agent_scores": {},
                "timestamp": f"2024-01-15T10:{i:02d}:00Z",
            })
        for i in range(2):
            event_store.add_event({
                "type": "decision",
                "event_id": f"dec-denied-{i}",
                "approved": False,
                "agent_scores": {},
                "timestamp": f"2024-01-15T11:{i:02d}:00Z",
            })
        
        stats = event_store.get_statistics()
        assert stats["approval_rate"] == 60.0
        assert stats["approved_count"] == 3
        assert stats["denied_count"] == 2
    
    def test_statistics_agent_scores_average(self, event_store):
        """Test average agent scores calculation."""
        event_store.add_event({
            "type": "decision",
            "event_id": "dec-1",
            "approved": True,
            "agent_scores": {"value": 80.0, "vibes": 70.0, "safety": 90.0},
            "timestamp": "2024-01-15T10:00:00Z",
        })
        event_store.add_event({
            "type": "decision",
            "event_id": "dec-2",
            "approved": True,
            "agent_scores": {"value": 60.0, "vibes": 80.0, "safety": 100.0},
            "timestamp": "2024-01-15T11:00:00Z",
        })
        
        stats = event_store.get_statistics()
        avg_scores = stats["avg_scores"]
        
        assert avg_scores["value"] == 70.0  # (80 + 60) / 2
        assert avg_scores["vibes"] == 75.0  # (70 + 80) / 2
        assert avg_scores["safety"] == 95.0  # (90 + 100) / 2
    
    def test_statistics_caching(self, event_store, sample_decision):
        """Test that statistics are cached."""
        event_store.add_event(sample_decision)
        
        # First call calculates
        stats1 = event_store.get_statistics()
        
        # Second call should use cache
        stats2 = event_store.get_statistics()
        
        # Both should have same data
        assert stats1["total_events"] == stats2["total_events"]
    
    def test_statistics_cache_invalidation(self, event_store, sample_decision):
        """Test that cache is invalidated on new event."""
        event_store.add_event(sample_decision)
        stats1 = event_store.get_statistics()
        
        # Add another event
        event_store.add_event({
            "type": "decision",
            "event_id": "dec-new",
            "approved": False,
            "agent_scores": {},
            "timestamp": "2024-01-15T12:00:00Z",
        })
        
        stats2 = event_store.get_statistics()
        
        # Stats should be updated
        assert stats2["total_events"] == stats1["total_events"] + 1


# ============================================================================
# Decisions Over Time Tests
# ============================================================================

class TestEventStoreTimeline:
    """Test decisions over time functionality."""
    
    def test_decisions_over_time_empty(self, event_store):
        """Test with no decisions."""
        buckets = event_store.get_decisions_over_time()
        assert buckets == []
    
    def test_decisions_over_time_single(self, event_store, sample_decision):
        """Test with single decision."""
        event_store.add_event(sample_decision)
        
        buckets = event_store.get_decisions_over_time(bucket_count=5)
        assert len(buckets) >= 1
        assert buckets[0]["total"] == 1
    
    def test_decisions_over_time_multiple(self, event_store):
        """Test bucketing multiple decisions."""
        for i in range(10):
            event_store.add_event({
                "type": "decision",
                "event_id": f"dec-{i}",
                "approved": i % 2 == 0,  # Alternating
                "timestamp": f"2024-01-15T{10 + i}:00:00Z",
            })
        
        buckets = event_store.get_decisions_over_time(bucket_count=5)
        
        # Should have bucketed data
        assert len(buckets) > 0
        
        # Check structure
        for bucket in buckets:
            assert "index" in bucket
            assert "approved" in bucket
            assert "denied" in bucket
            assert "total" in bucket


# ============================================================================
# Max Events and Overflow Tests
# ============================================================================

class TestEventStoreCapacity:
    """Test capacity limits and overflow behavior."""
    
    def test_max_events_limit(self):
        """Test that events are limited by MAX_EVENTS."""
        store = EventStore()
        max_events = store.MAX_EVENTS
        
        # Add more than max
        for i in range(max_events + 100):
            store.add_event({
                "type": "intro_request",
                "event_id": f"req-{i}",
                "timestamp": f"2024-01-15T{i % 24:02d}:{i % 60:02d}:00Z",
            })
        
        # Should be capped at max
        assert store.count() == max_events
    
    def test_oldest_events_removed_on_overflow(self):
        """Test that oldest events are removed when max is exceeded."""
        store = EventStore()
        max_events = store.MAX_EVENTS
        
        # Add max events
        for i in range(max_events):
            store.add_event({
                "type": "intro_request",
                "event_id": f"req-{i}",
                "timestamp": f"2024-01-{i % 28 + 1:02d}T10:00:00Z",
            })
        
        # Add one more
        store.add_event({
            "type": "intro_request",
            "event_id": "req-new",
            "timestamp": "2024-02-01T10:00:00Z",
        })
        
        # Count should still be at max
        assert store.count() == max_events
        
        # Oldest event (req-0) should be gone
        events = store.get_events(limit=max_events)
        event_ids = [e["event_id"] for e in events]
        assert "req-0" not in event_ids
        assert "req-new" in event_ids


# ============================================================================
# Thread Safety Tests
# ============================================================================

class TestEventStoreThreadSafety:
    """Test thread safety of EventStore."""
    
    def test_concurrent_adds(self, event_store):
        """Test concurrent event additions."""
        num_threads = 10
        events_per_thread = 50
        
        def add_events(thread_id):
            for i in range(events_per_thread):
                event_store.add_event({
                    "type": "intro_request",
                    "event_id": f"req-{thread_id}-{i}",
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                })
        
        threads = [
            threading.Thread(target=add_events, args=(i,))
            for i in range(num_threads)
        ]
        
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        
        # All events should be added
        assert event_store.count() == num_threads * events_per_thread
    
    def test_concurrent_reads_and_writes(self, event_store):
        """Test concurrent reading and writing."""
        results = {"reads": 0, "writes": 0}
        lock = threading.Lock()
        
        def writer():
            for i in range(20):
                event_store.add_event({
                    "type": "intro_request",
                    "event_id": f"req-write-{i}",
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                })
                with lock:
                    results["writes"] += 1
                time.sleep(0.001)
        
        def reader():
            for _ in range(20):
                events = event_store.get_events()
                _ = event_store.get_statistics()
                with lock:
                    results["reads"] += 1
                time.sleep(0.001)
        
        threads = [
            threading.Thread(target=writer),
            threading.Thread(target=reader),
            threading.Thread(target=reader),
        ]
        
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        
        # All operations should complete
        assert results["writes"] == 20
        assert results["reads"] == 40


# ============================================================================
# Singleton Tests
# ============================================================================

class TestEventStoreSingleton:
    """Test singleton behavior of get_event_store."""
    
    def test_get_event_store_returns_same_instance(self):
        """Test that get_event_store returns the same instance."""
        # Reset the global store first
        import ui.swarm_council.services.event_store as module
        module._event_store = None
        
        store1 = get_event_store()
        store2 = get_event_store()
        
        assert store1 is store2
    
    def test_singleton_persists_data(self):
        """Test that singleton persists data between calls."""
        import ui.swarm_council.services.event_store as module
        module._event_store = None
        
        store1 = get_event_store()
        store1.add_event({
            "type": "intro_request",
            "event_id": "req-singleton-test",
            "timestamp": "2024-01-15T10:00:00Z",
        })
        
        store2 = get_event_store()
        events = store2.get_events()
        
        event_ids = [e["event_id"] for e in events]
        assert "req-singleton-test" in event_ids

