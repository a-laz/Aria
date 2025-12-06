"""
Consumer + SwarmEngine Integration Tests

Tests the integration between EventConsumer and SwarmEngine,
verifying that events are correctly routed and processed.
"""

import pytest
import json
import threading
import time
from unittest.mock import Mock, AsyncMock, patch, MagicMock
from datetime import datetime, timezone

import sys
sys.path.insert(0, '/Users/user/series_hackathon/swarm-backend')

from src.events.kafka_consumer import EventConsumer, create_swarm_consumer
from src.engine.swarm_engine import SwarmEngine, SwarmEngineResult
from src.models.events import EventType


class TestConsumerEventRouting:
    """Test EventConsumer routes events to correct handlers."""
    
    def test_intro_request_routed_to_handler(self):
        """Intro request events should be routed to intro handler."""
        handled_events = []
        
        def intro_handler(event):
            handled_events.append(event)
        
        consumer = EventConsumer()
        consumer.register_handler(EventType.INTRO_REQUEST, intro_handler)
        
        # Simulate receiving an event
        event = {
            "type": "intro_request",
            "requester_phone": "+15551234567",
            "candidate_phone": "+15559876543",
            "message_id": "msg-123"
        }
        
        consumer._route_event(event)
        
        assert len(handled_events) == 1
        assert handled_events[0]["type"] == "intro_request"
    
    def test_decision_event_routed_to_handler(self):
        """Decision events should be routed to decision handler."""
        handled_events = []
        
        def decision_handler(event):
            handled_events.append(event)
        
        consumer = EventConsumer()
        consumer.register_handler(EventType.DECISION, decision_handler)
        
        event = {
            "type": "decision",
            "intro_request_id": "msg-123",
            "approved": True
        }
        
        consumer._route_event(event)
        
        assert len(handled_events) == 1
        assert handled_events[0]["approved"] is True
    
    def test_audit_event_routed_to_handler(self):
        """Audit events should be routed to audit handler."""
        handled_events = []
        
        def audit_handler(event):
            handled_events.append(event)
        
        consumer = EventConsumer()
        consumer.register_handler(EventType.AUDIT, audit_handler)
        
        event = {
            "type": "audit",
            "action": "decision_made",
            "intro_request_id": "msg-123"
        }
        
        consumer._route_event(event)
        
        assert len(handled_events) == 1
        assert handled_events[0]["action"] == "decision_made"
    
    def test_vote_event_routed_to_handler(self):
        """Vote events should be routed to vote handler."""
        handled_events = []
        
        def vote_handler(event):
            handled_events.append(event)
        
        consumer = EventConsumer()
        consumer.register_handler(EventType.VOTE, vote_handler)
        
        event = {
            "type": "vote",
            "agent_name": "value",
            "score": 85
        }
        
        consumer._route_event(event)
        
        assert len(handled_events) == 1
        assert handled_events[0]["score"] == 85
    
    def test_multiple_handlers_registered(self):
        """Multiple handlers can be registered for different events."""
        intro_events = []
        decision_events = []
        
        def intro_handler(event):
            intro_events.append(event)
        
        def decision_handler(event):
            decision_events.append(event)
        
        consumer = EventConsumer()
        consumer.register_handler(EventType.INTRO_REQUEST, intro_handler)
        consumer.register_handler(EventType.DECISION, decision_handler)
        
        # Route multiple events
        consumer._route_event({"type": "intro_request", "id": "1"})
        consumer._route_event({"type": "decision", "id": "2"})
        consumer._route_event({"type": "intro_request", "id": "3"})
        
        assert len(intro_events) == 2
        assert len(decision_events) == 1


class TestDefaultHandler:
    """Test default handler behavior."""
    
    def test_default_handler_called_for_unknown_type(self):
        """Default handler should be called for unknown event types."""
        default_events = []
        
        def default_handler(event):
            default_events.append(event)
        
        consumer = EventConsumer()
        consumer.set_default_handler(default_handler)
        
        # Event with unknown type
        event = {"type": "unknown_type", "data": "test"}
        
        consumer._route_event(event)
        
        assert len(default_events) == 1
        assert default_events[0]["type"] == "unknown_type"
    
    def test_default_handler_not_called_when_specific_exists(self):
        """Default handler should NOT be called when specific handler exists."""
        default_events = []
        specific_events = []
        
        def default_handler(event):
            default_events.append(event)
        
        def specific_handler(event):
            specific_events.append(event)
        
        consumer = EventConsumer()
        consumer.set_default_handler(default_handler)
        consumer.register_handler(EventType.INTRO_REQUEST, specific_handler)
        
        event = {"type": "intro_request", "data": "test"}
        
        consumer._route_event(event)
        
        assert len(default_events) == 0
        assert len(specific_events) == 1
    
    def test_no_error_without_handler(self):
        """Events without handlers should be logged, not error."""
        consumer = EventConsumer()
        
        # No handlers registered
        event = {"type": "intro_request", "data": "test"}
        
        # Should not raise
        consumer._route_event(event)


class TestSwarmConsumerFactory:
    """Test the create_swarm_consumer factory function."""
    
    def test_factory_creates_consumer(self):
        """Factory should create a configured consumer."""
        consumer = create_swarm_consumer()
        
        assert consumer is not None
        assert isinstance(consumer, EventConsumer)
    
    def test_factory_with_handlers(self):
        """Factory should register provided handlers."""
        intro_events = []
        decision_events = []
        
        consumer = create_swarm_consumer(
            intro_handler=lambda e: intro_events.append(e),
            decision_handler=lambda e: decision_events.append(e)
        )
        
        # Test routing
        consumer._route_event({"type": "intro_request", "id": "1"})
        consumer._route_event({"type": "decision", "id": "2"})
        
        assert len(intro_events) == 1
        assert len(decision_events) == 1
    
    def test_factory_with_audit_handler(self):
        """Factory should register audit handler."""
        audit_events = []
        
        consumer = create_swarm_consumer(
            audit_handler=lambda e: audit_events.append(e)
        )
        
        consumer._route_event({"type": "audit", "action": "test"})
        
        assert len(audit_events) == 1


class TestConsumerEngineIntegration:
    """Test integration between consumer and SwarmEngine."""
    
    @pytest.mark.asyncio
    async def test_consumer_triggers_engine_processing(
        self,
        mock_swarm_engine,
        intro_request_event,
    ):
        """Consumer should trigger SwarmEngine for intro requests."""
        processed_events = []
        
        async def handle_intro(event):
            result = await mock_swarm_engine.process_intro_request(event)
            processed_events.append((event, result))
        
        # Simulate what consumer handler would do
        await handle_intro(intro_request_event)
        
        assert len(processed_events) == 1
        event, result = processed_events[0]
        assert event["type"] == "intro_request"
        assert result.approved is True
    
    @pytest.mark.asyncio
    async def test_engine_result_can_be_published(
        self,
        mock_swarm_engine,
        intro_request_event,
    ):
        """Engine result should be publishable as decision event."""
        result = await mock_swarm_engine.process_intro_request(intro_request_event)
        
        # Convert to decision event structure
        decision_event = {
            "type": "decision",
            "intro_request_id": intro_request_event["message_id"],
            "requester_phone": intro_request_event["requester_phone"],
            "candidate_phone": intro_request_event["candidate_phone"],
            "approved": result.approved,
            "reasoning": result.reasoning,
            "suggested_message": result.intro_message,
            "agent_scores": result.agent_scores,
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
        
        # Verify structure is correct for publishing
        assert decision_event["type"] == "decision"
        assert "approved" in decision_event
        assert "reasoning" in decision_event
        assert "agent_scores" in decision_event


class TestConsumerHandlerErrors:
    """Test error handling in consumer handlers."""
    
    def test_handler_error_logged_not_propagated(self):
        """Handler errors should be logged but not crash consumer."""
        def bad_handler(event):
            raise ValueError("Handler error!")
        
        consumer = EventConsumer()
        consumer.register_handler(EventType.INTRO_REQUEST, bad_handler)
        
        event = {"type": "intro_request", "id": "1"}
        
        # Should not raise
        consumer._route_event(event)
    
    def test_event_without_type_logged(self):
        """Events without type field should be logged."""
        consumer = EventConsumer()
        
        # Event missing type field
        event = {"data": "no type field"}
        
        # Should not raise
        consumer._route_event(event)


class TestConsumerLifecycle:
    """Test consumer start/stop lifecycle."""
    
    def test_consumer_not_running_initially(self):
        """Consumer should not be running after creation."""
        consumer = EventConsumer()
        
        assert consumer.is_running is False
    
    def test_stop_before_start_safe(self):
        """Calling stop before start should be safe."""
        consumer = EventConsumer()
        
        # Should not raise
        consumer.stop()
        
        assert consumer.is_running is False
    
    def test_start_async_returns_thread(self):
        """start_async should return a thread."""
        consumer = EventConsumer()
        
        with patch.object(consumer, '_create_consumer') as mock_create:
            # Mock consumer that does nothing
            mock_kafka = Mock()
            mock_kafka.poll.return_value = {}
            mock_create.return_value = mock_kafka
            
            thread = consumer.start_async()
            
            assert isinstance(thread, threading.Thread)
            assert thread.daemon is True
            
            # Stop the consumer
            consumer.stop()
            time.sleep(0.1)  # Give thread time to stop


class TestConsumerWithMockedKafka:
    """Test consumer with mocked Kafka connection."""
    
    def test_messages_processed_in_order(self):
        """Messages should be processed in order."""
        processed = []
        
        def handler(event):
            processed.append(event["id"])
        
        consumer = EventConsumer()
        consumer.register_handler(EventType.INTRO_REQUEST, handler)
        
        # Simulate message processing
        for i in range(5):
            consumer._route_event({"type": "intro_request", "id": str(i)})
        
        assert processed == ["0", "1", "2", "3", "4"]
    
    def test_handler_receives_full_event(self):
        """Handler should receive complete event data."""
        received = []
        
        def handler(event):
            received.append(event)
        
        consumer = EventConsumer()
        consumer.register_handler(EventType.INTRO_REQUEST, handler)
        
        full_event = {
            "type": "intro_request",
            "event_id": "evt-123",
            "requester_phone": "+15551234567",
            "candidate_phone": "+15559876543",
            "message_id": "msg-456",
            "chat_id": "chat-789",
            "context": "Test context",
            "timestamp": "2024-01-15T10:00:00Z"
        }
        
        consumer._route_event(full_event)
        
        assert len(received) == 1
        assert received[0] == full_event


class TestConsumerEventParsing:
    """Test event parsing integration."""
    
    def test_parse_intro_request_event(self):
        """Should correctly parse intro request from JSON."""
        from src.models.events import parse_event, IntroRequestEvent
        
        json_data = {
            "type": "intro_request",
            "event_id": "evt-123",
            "requester_phone": "+15551234567",
            "candidate_phone": "+15559876543",
            "message_id": "msg-456",
            "chat_id": "chat-789",
            "context": "Test",
            "timestamp": "2024-01-15T10:00:00Z"
        }
        
        event = parse_event(json_data)
        
        assert isinstance(event, IntroRequestEvent)
        assert event.requester_phone == "+15551234567"
    
    def test_parse_decision_event(self):
        """Should correctly parse decision event from JSON."""
        from src.models.events import parse_event, DecisionEvent
        
        json_data = {
            "type": "decision",
            "event_id": "evt-456",
            "intro_request_id": "msg-123",
            "requester_phone": "+15551234567",
            "candidate_phone": "+15559876543",
            "approved": True,
            "reasoning": {"summary": "Good match"},
            "suggested_message": "Hey!",
            "timestamp": "2024-01-15T10:00:00Z"
        }
        
        event = parse_event(json_data)
        
        assert isinstance(event, DecisionEvent)
        assert event.approved is True
    
    def test_parse_vote_event(self):
        """Should correctly parse vote event from JSON."""
        from src.models.events import parse_event, VoteEvent
        
        json_data = {
            "type": "vote",
            "event_id": "evt-789",
            "intro_request_id": "msg-123",
            "agent_name": "value",
            "score": 85.5,
            "reasoning": "Good alignment",
            "approved": True,
            "timestamp": "2024-01-15T10:00:00Z"
        }
        
        event = parse_event(json_data)
        
        assert isinstance(event, VoteEvent)
        assert event.score == 85.5
        assert event.agent_name == "value"


class TestConsumerConfiguration:
    """Test consumer configuration options."""
    
    def test_custom_topic(self):
        """Consumer should use custom topic if provided."""
        consumer = EventConsumer(topic="custom-topic")
        
        assert consumer.topic == "custom-topic"
    
    def test_custom_consumer_group(self):
        """Consumer should use custom consumer group if provided."""
        consumer = EventConsumer(consumer_group="custom-group")
        
        assert consumer.consumer_group == "custom-group"
    
    def test_handlers_in_constructor(self):
        """Handlers can be provided in constructor."""
        handled = []
        
        handlers = {
            EventType.INTRO_REQUEST: lambda e: handled.append(e)
        }
        
        consumer = EventConsumer(handlers=handlers)
        consumer._route_event({"type": "intro_request", "id": "1"})
        
        assert len(handled) == 1
    
    def test_string_event_type_converted(self):
        """String event types should be converted to EventType."""
        handled = []
        
        consumer = EventConsumer()
        consumer.register_handler("intro_request", lambda e: handled.append(e))
        
        consumer._route_event({"type": "intro_request", "id": "1"})
        
        assert len(handled) == 1

