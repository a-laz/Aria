"""
Event Store Service

Thread-safe in-memory storage for events with statistics calculation.
"""

import threading
from collections import deque
from datetime import datetime, timezone
from typing import Any


class EventStore:
    """
    Thread-safe in-memory event storage.
    
    Stores events from Kafka and provides access for the Streamlit UI.
    Events are stored in a deque with a maximum size to prevent memory issues.
    """
    
    MAX_EVENTS = 500  # Maximum events to store
    
    def __init__(self):
        self._events: deque[dict[str, Any]] = deque(maxlen=self.MAX_EVENTS)
        self._lock = threading.Lock()
        self._stats_cache: dict[str, Any] | None = None
        self._stats_dirty = True
    
    def add_event(self, event: dict[str, Any]) -> None:
        """
        Add an event to the store.
        
        Args:
            event: Event dictionary to store
        """
        with self._lock:
            self._events.append(event)
            self._stats_dirty = True
    
    def get_events(
        self,
        event_type: str | None = None,
        limit: int = 100,
        newest_first: bool = True
    ) -> list[dict[str, Any]]:
        """
        Get events from the store.
        
        Args:
            event_type: Optional filter by event type
            limit: Maximum number of events to return
            newest_first: If True, return newest events first
            
        Returns:
            List of events
        """
        with self._lock:
            events = list(self._events)
        
        # Filter by type if specified
        if event_type and event_type != "All":
            events = [e for e in events if e.get("type") == event_type]
        
        # Sort by timestamp
        try:
            events.sort(
                key=lambda e: e.get("timestamp", ""),
                reverse=newest_first
            )
        except Exception:
            pass  # Keep original order if sorting fails
        
        return events[:limit]
    
    def get_decisions(self) -> list[dict[str, Any]]:
        """Get all decision events."""
        return self.get_events(event_type="decision", limit=self.MAX_EVENTS)
    
    def get_votes(self, intro_request_id: str | None = None) -> list[dict[str, Any]]:
        """
        Get vote events, optionally filtered by intro request.
        
        Args:
            intro_request_id: Optional filter by intro request ID
        """
        votes = self.get_events(event_type="vote", limit=self.MAX_EVENTS)
        if intro_request_id:
            votes = [v for v in votes if v.get("intro_request_id") == intro_request_id]
        return votes
    
    def get_latest_decision(self) -> dict[str, Any] | None:
        """Get the most recent decision event."""
        decisions = self.get_decisions()
        return decisions[0] if decisions else None
    
    def get_latest_audit(self) -> dict[str, Any] | None:
        """Get the most recent audit event."""
        audits = self.get_events(event_type="audit", limit=1)
        return audits[0] if audits else None
    
    def get_statistics(self) -> dict[str, Any]:
        """
        Calculate and return statistics about the events.
        
        Returns:
            Dictionary with statistics
        """
        with self._lock:
            if not self._stats_dirty and self._stats_cache:
                return self._stats_cache
            
            events = list(self._events)
        
        # Calculate stats
        total_events = len(events)
        intro_requests = [e for e in events if e.get("type") == "intro_request"]
        decisions = [e for e in events if e.get("type") == "decision"]
        votes = [e for e in events if e.get("type") == "vote"]
        
        # Decision stats
        approved_count = sum(1 for d in decisions if d.get("approved"))
        denied_count = len(decisions) - approved_count
        approval_rate = (approved_count / len(decisions) * 100) if decisions else 0
        
        # Agent score averages
        agent_scores: dict[str, list[float]] = {
            "value": [],
            "vibes": [],
            "safety": [],
        }
        
        for decision in decisions:
            scores = decision.get("agent_scores", {})
            for agent, score_list in agent_scores.items():
                if agent in scores and scores[agent] is not None:
                    score_list.append(scores[agent])
        
        avg_scores = {
            agent: sum(scores) / len(scores) if scores else 0
            for agent, scores in agent_scores.items()
        }
        
        # Recent decisions for trend
        recent_decisions = decisions[:20]  # Last 20 decisions
        recent_approval_rate = (
            sum(1 for d in recent_decisions if d.get("approved")) / len(recent_decisions) * 100
            if recent_decisions else 0
        )
        
        stats = {
            "total_events": total_events,
            "total_requests": len(intro_requests),
            "total_decisions": len(decisions),
            "total_votes": len(votes),
            "approved_count": approved_count,
            "denied_count": denied_count,
            "approval_rate": approval_rate,
            "recent_approval_rate": recent_approval_rate,
            "avg_scores": avg_scores,
            "last_updated": datetime.now(timezone.utc).isoformat(),
        }
        
        with self._lock:
            self._stats_cache = stats
            self._stats_dirty = False
        
        return stats
    
    def clear(self) -> None:
        """Clear all events from the store."""
        with self._lock:
            self._events.clear()
            self._stats_cache = None
            self._stats_dirty = True
    
    def count(self) -> int:
        """Get the number of stored events."""
        with self._lock:
            return len(self._events)
    
    def get_decisions_over_time(self, bucket_count: int = 10) -> list[dict[str, Any]]:
        """
        Get decisions bucketed over time for charting.
        
        Args:
            bucket_count: Number of time buckets
            
        Returns:
            List of dicts with timestamp, approved, denied counts
        """
        decisions = self.get_decisions()
        if not decisions:
            return []
        
        # Sort by timestamp ascending
        decisions.sort(key=lambda d: d.get("timestamp", ""))
        
        # Bucket the decisions
        bucket_size = max(1, len(decisions) // bucket_count)
        buckets = []
        
        for i in range(0, len(decisions), bucket_size):
            bucket = decisions[i:i + bucket_size]
            if bucket:
                approved = sum(1 for d in bucket if d.get("approved"))
                denied = len(bucket) - approved
                buckets.append({
                    "index": len(buckets) + 1,
                    "approved": approved,
                    "denied": denied,
                    "total": len(bucket),
                })
        
        return buckets


# Global event store instance
_event_store: EventStore | None = None
_store_lock = threading.Lock()


def get_event_store() -> EventStore:
    """
    Get the global event store instance.
    
    Returns:
        EventStore singleton instance
    """
    global _event_store
    
    if _event_store is None:
        with _store_lock:
            if _event_store is None:
                _event_store = EventStore()
    
    return _event_store

