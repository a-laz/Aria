"""
Tests for Phase 3: Kafka Consumer

Tests the EventConsumer class with mocked Kafka connections.
"""

import sys
import pytest
from unittest.mock import Mock, patch, MagicMock
import threading
import time

sys.path.insert(0, '/Users/user/series_hackathon/swarm-backend')


class TestEventConsumerInit:
    """Test EventConsumer initialization."""
    
    def test_default_initialization(self):
        """Test consumer initializes with default settings."""
        from src.events.kafka_consumer import EventConsumer
        from config.settings import settings
        
        consumer = EventConsumer()
        
        assert consumer.topic == settings.KAFKA_TOPIC
        assert consumer.consumer_group == settings.KAFKA_CONSUMER_GROUP
        assert consumer.handlers == {}
        assert consumer.is_running is False
    
    def test_initialization_with_custom_topic(self):
        """Test consumer with custom topic and group."""
        from src.events.kafka_consumer import EventConsumer
        
        consumer = EventConsumer(
            topic="custom-topic",
            consumer_group="custom-group"
        )
        
        assert consumer.topic == "custom-topic"
        assert consumer.consumer_group == "custom-group"
    
    def test_initialization_with_handlers(self):
        """Test consumer with pre-registered handlers."""
        from src.events.kafka_consumer import EventConsumer
        from src.models.events import EventType
        
        def my_handler(event):
            pass
        
        consumer = EventConsumer(
            handlers={EventType.INTRO_REQUEST: my_handler}
        )
        
        assert EventType.INTRO_REQUEST in consumer.handlers
        assert consumer.handlers[EventType.INTRO_REQUEST] == my_handler


class TestRegisterHandler:
    """Test handler registration."""
    
    def test_register_handler_with_enum(self):
        """Test registering handler with EventType enum."""
        from src.events.kafka_consumer import EventConsumer
        from src.models.events import EventType
        
        consumer = EventConsumer()
        handler = Mock()
        
        consumer.register_handler(EventType.INTRO_REQUEST, handler)
        
        assert EventType.INTRO_REQUEST in consumer.handlers
        assert consumer.handlers[EventType.INTRO_REQUEST] == handler
    
    def test_register_handler_with_string(self):
        """Test registering handler with string event type."""
        from src.events.kafka_consumer import EventConsumer
        from src.models.events import EventType
        
        consumer = EventConsumer()
        handler = Mock()
        
        consumer.register_handler("intro_request", handler)
        
        assert EventType.INTRO_REQUEST in consumer.handlers
    
    def test_register_multiple_handlers(self):
        """Test registering multiple handlers."""
        from src.events.kafka_consumer import EventConsumer
        from src.models.events import EventType
        
        consumer = EventConsumer()
        intro_handler = Mock()
        decision_handler = Mock()
        
        consumer.register_handler(EventType.INTRO_REQUEST, intro_handler)
        consumer.register_handler(EventType.DECISION, decision_handler)
        
        assert len(consumer.handlers) == 2
    
    def test_set_default_handler(self):
        """Test setting default handler."""
        from src.events.kafka_consumer import EventConsumer
        
        consumer = EventConsumer()
        default_handler = Mock()
        
        consumer.set_default_handler(default_handler)
        
        assert consumer._default_handler == default_handler


class TestRouteEvent:
    """Test event routing logic."""
    
    def test_route_to_registered_handler(self):
        """Test event is routed to registered handler."""
        from src.events.kafka_consumer import EventConsumer
        from src.models.events import EventType
        
        consumer = EventConsumer()
        handler = Mock()
        consumer.register_handler(EventType.INTRO_REQUEST, handler)
        
        event = {
            "type": "intro_request",
            "requester_phone": "+15551234567",
            "candidate_phone": "+15559876543",
            "message_id": "msg-123",
            "chat_id": "chat-456"
        }
        
        consumer._route_event(event)
        
        handler.assert_called_once_with(event)
    
    def test_route_to_default_handler(self):
        """Test unhandled event goes to default handler."""
        from src.events.kafka_consumer import EventConsumer
        
        consumer = EventConsumer()
        default_handler = Mock()
        consumer.set_default_handler(default_handler)
        
        event = {"type": "audit", "action": "test"}
        
        consumer._route_event(event)
        
        default_handler.assert_called_once_with(event)
    
    def test_route_unknown_type_to_default(self):
        """Test unknown event type goes to default handler."""
        from src.events.kafka_consumer import EventConsumer
        
        consumer = EventConsumer()
        default_handler = Mock()
        consumer.set_default_handler(default_handler)
        
        event = {"type": "unknown_type", "data": "test"}
        
        consumer._route_event(event)
        
        default_handler.assert_called_once_with(event)
    
    def test_route_event_without_type(self):
        """Test event without type is logged but not routed."""
        from src.events.kafka_consumer import EventConsumer
        
        consumer = EventConsumer()
        handler = Mock()
        consumer.set_default_handler(handler)
        
        event = {"data": "no type field"}
        
        # Should not raise, just log warning
        consumer._route_event(event)
        
        # Default handler should not be called for events without type
        handler.assert_not_called()
    
    def test_handler_exception_is_caught(self):
        """Test exceptions in handlers are caught and logged."""
        from src.events.kafka_consumer import EventConsumer
        from src.models.events import EventType
        
        consumer = EventConsumer()
        
        def bad_handler(event):
            raise ValueError("Handler error")
        
        consumer.register_handler(EventType.INTRO_REQUEST, bad_handler)
        
        event = {"type": "intro_request", "message_id": "test"}
        
        # Should not raise
        consumer._route_event(event)


class TestCreateSwarmConsumer:
    """Test the create_swarm_consumer factory function."""
    
    def test_create_with_handlers(self):
        """Test creating consumer with specific handlers."""
        from src.events.kafka_consumer import create_swarm_consumer
        from src.models.events import EventType
        
        intro_handler = Mock()
        decision_handler = Mock()
        audit_handler = Mock()
        
        consumer = create_swarm_consumer(
            intro_handler=intro_handler,
            decision_handler=decision_handler,
            audit_handler=audit_handler
        )
        
        assert EventType.INTRO_REQUEST in consumer.handlers
        assert EventType.DECISION in consumer.handlers
        assert EventType.AUDIT in consumer.handlers
    
    def test_create_with_partial_handlers(self):
        """Test creating consumer with only some handlers."""
        from src.events.kafka_consumer import create_swarm_consumer
        from src.models.events import EventType
        
        intro_handler = Mock()
        
        consumer = create_swarm_consumer(intro_handler=intro_handler)
        
        assert EventType.INTRO_REQUEST in consumer.handlers
        assert EventType.DECISION not in consumer.handlers
    
    def test_create_with_no_handlers(self):
        """Test creating consumer without any handlers."""
        from src.events.kafka_consumer import create_swarm_consumer
        
        consumer = create_swarm_consumer()
        
        assert len(consumer.handlers) == 0


class TestConsumerLifecycle:
    """Test consumer start/stop lifecycle."""
    
    def test_stop_sets_running_false(self):
        """Test stop() sets running flag to false."""
        from src.events.kafka_consumer import EventConsumer
        
        consumer = EventConsumer()
        consumer._running = True
        
        consumer.stop()
        
        assert consumer._running is False
        assert consumer._shutdown_event.is_set()
    
    def test_is_running_property(self):
        """Test is_running property."""
        from src.events.kafka_consumer import EventConsumer
        
        consumer = EventConsumer()
        
        assert consumer.is_running is False
        
        consumer._running = True
        
        assert consumer.is_running is True
    
    def test_start_async_returns_thread(self):
        """Test start_async returns a thread."""
        from src.events.kafka_consumer import EventConsumer
        
        consumer = EventConsumer()
        
        # Mock the consumer creation to avoid actual Kafka connection
        with patch.object(consumer, '_create_consumer') as mock_create:
            mock_kafka = Mock()
            mock_kafka.poll.return_value = {}
            mock_create.return_value = mock_kafka
            
            thread = consumer.start_async()
            
            # Give it a moment to start
            time.sleep(0.1)
            
            assert isinstance(thread, threading.Thread)
            assert thread.daemon is True
            
            # Clean up
            consumer.stop()
            thread.join(timeout=2)


class TestConsumerWithMockedKafka:
    """Test consumer with mocked Kafka."""
    
    def test_create_consumer_uses_settings(self):
        """Test _create_consumer uses settings config."""
        from src.events.kafka_consumer import EventConsumer
        from config.settings import settings
        
        consumer = EventConsumer()
        
        with patch('src.events.kafka_consumer.KafkaConsumer') as mock_class:
            consumer._create_consumer()
            
            mock_class.assert_called_once()
            call_kwargs = mock_class.call_args[1]
            
            assert 'group_id' in call_kwargs
            assert call_kwargs['group_id'] == settings.KAFKA_CONSUMER_GROUP
    
    def test_cleanup_closes_consumer(self):
        """Test _cleanup closes the Kafka consumer."""
        from src.events.kafka_consumer import EventConsumer
        
        consumer = EventConsumer()
        mock_kafka = Mock()
        consumer._consumer = mock_kafka
        consumer._running = True
        
        consumer._cleanup()
        
        mock_kafka.close.assert_called_once()
        assert consumer._consumer is None
        assert consumer._running is False


class TestPublishFunctions:
    """Test the producer publish functions are available."""
    
    def test_publish_decision_exists(self):
        """Test publish_decision is exported."""
        from src.events import publish_decision
        assert callable(publish_decision)
    
    def test_publish_audit_exists(self):
        """Test publish_audit is exported."""
        from src.events import publish_audit
        assert callable(publish_audit)
    
    def test_publish_opt_in_reply_exists(self):
        """Test publish_opt_in_reply is exported."""
        from src.events import publish_opt_in_reply
        assert callable(publish_opt_in_reply)
    
    def test_publish_vote_exists(self):
        """Test publish_vote is exported."""
        from src.events import publish_vote
        assert callable(publish_vote)


class TestPublishDecision:
    """Test the publish_decision function."""
    
    def test_publish_decision_structure(self):
        """Test decision event has correct structure."""
        from src.events import kafka_producer
        kafka_producer._producer = None
        
        captured_event = None
        
        def capture_send(topic, value, key=None):
            nonlocal captured_event
            captured_event = value
            mock_future = Mock()
            mock_future.get.return_value = Mock(topic=topic, partition=0, offset=1)
            return mock_future
        
        mock_producer = Mock()
        mock_producer.send.side_effect = capture_send
        
        with patch('src.events.kafka_producer.KafkaProducer', return_value=mock_producer):
            from src.events.kafka_producer import publish_decision
            
            result = publish_decision(
                intro_request_id="req-123",
                requester_phone="+15551234567",
                candidate_phone="+15559876543",
                approved=True,
                reasoning={"value": "Good match"},
                suggested_message="Alice, meet Bob!",
                agent_scores={"value": 85.0}
            )
            
            assert result is True
            assert captured_event["type"] == "decision"
            assert captured_event["intro_request_id"] == "req-123"
            assert captured_event["approved"] is True
            assert captured_event["suggested_message"] == "Alice, meet Bob!"


class TestPublishAudit:
    """Test the publish_audit function."""
    
    def test_publish_audit_structure(self):
        """Test audit event has correct structure."""
        from src.events import kafka_producer
        kafka_producer._producer = None
        
        captured_event = None
        
        def capture_send(topic, value, key=None):
            nonlocal captured_event
            captured_event = value
            mock_future = Mock()
            mock_future.get.return_value = Mock(topic=topic, partition=0, offset=1)
            return mock_future
        
        mock_producer = Mock()
        mock_producer.send.side_effect = capture_send
        
        with patch('src.events.kafka_producer.KafkaProducer', return_value=mock_producer):
            from src.events.kafka_producer import publish_audit
            
            result = publish_audit(
                intro_request_id="req-123",
                action="decision_made",
                actor="broker",
                details={"score": 85},
                final_decision=True
            )
            
            assert result is True
            assert captured_event["type"] == "audit"
            assert captured_event["action"] == "decision_made"
            assert captured_event["actor"] == "broker"
            assert captured_event["final_decision"] is True


class TestPublishOptInReply:
    """Test the publish_opt_in_reply function."""
    
    def test_publish_opt_in_reply_structure(self):
        """Test opt-in reply event has correct structure."""
        from src.events import kafka_producer
        kafka_producer._producer = None
        
        captured_event = None
        
        def capture_send(topic, value, key=None):
            nonlocal captured_event
            captured_event = value
            mock_future = Mock()
            mock_future.get.return_value = Mock(topic=topic, partition=0, offset=1)
            return mock_future
        
        mock_producer = Mock()
        mock_producer.send.side_effect = capture_send
        
        with patch('src.events.kafka_producer.KafkaProducer', return_value=mock_producer):
            from src.events.kafka_producer import publish_opt_in_reply
            
            result = publish_opt_in_reply(
                intro_request_id="req-123",
                candidate_phone="+15559876543",
                opted_in=True,
                response_method="reaction",
                response_content="love"
            )
            
            assert result is True
            assert captured_event["type"] == "opt_in_reply"
            assert captured_event["opted_in"] is True
            assert captured_event["response_method"] == "reaction"


class TestPublishVote:
    """Test the publish_vote function."""
    
    def test_publish_vote_structure(self):
        """Test vote event has correct structure."""
        from src.events import kafka_producer
        kafka_producer._producer = None
        
        captured_event = None
        
        def capture_send(topic, value, key=None):
            nonlocal captured_event
            captured_event = value
            mock_future = Mock()
            mock_future.get.return_value = Mock(topic=topic, partition=0, offset=1)
            return mock_future
        
        mock_producer = Mock()
        mock_producer.send.side_effect = capture_send
        
        with patch('src.events.kafka_producer.KafkaProducer', return_value=mock_producer):
            from src.events.kafka_producer import publish_vote
            
            result = publish_vote(
                intro_request_id="req-123",
                agent_name="value_agent",
                score=85.0,
                reasoning="Good value alignment",
                approved=True
            )
            
            assert result is True
            assert captured_event["type"] == "vote"
            assert captured_event["agent_name"] == "value_agent"
            assert captured_event["score"] == 85.0
            assert captured_event["approved"] is True

