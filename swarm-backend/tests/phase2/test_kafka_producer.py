"""
Tests for Phase 2: Kafka Producer

Tests the Kafka producer module with mocked Kafka connections.
"""

import sys
import pytest
from unittest.mock import Mock, patch, MagicMock
from datetime import datetime

sys.path.insert(0, '/Users/user/series_hackathon/swarm-backend')


class TestPublishEvent:
    """Test the publish_event function."""
    
    def test_publish_event_success(self):
        """Test successful event publishing."""
        # Reset the global producer
        from src.events import kafka_producer
        kafka_producer._producer = None
        
        mock_producer = Mock()
        mock_future = Mock()
        mock_future.get.return_value = Mock(topic='test-topic', partition=0, offset=1)
        mock_producer.send.return_value = mock_future
        
        with patch('src.events.kafka_producer.KafkaProducer', return_value=mock_producer):
            from src.events.kafka_producer import publish_event
            
            event = {"type": "test", "data": "hello"}
            result = publish_event(event)
            
            assert result is True
            mock_producer.send.assert_called_once()
    
    def test_publish_event_with_key(self):
        """Test event publishing with partition key."""
        from src.events import kafka_producer
        kafka_producer._producer = None
        
        mock_producer = Mock()
        mock_future = Mock()
        mock_future.get.return_value = Mock(topic='test-topic', partition=0, offset=1)
        mock_producer.send.return_value = mock_future
        
        with patch('src.events.kafka_producer.KafkaProducer', return_value=mock_producer):
            from src.events.kafka_producer import publish_event
            
            event = {"type": "test", "data": "hello"}
            result = publish_event(event, key="+15551234567")
            
            assert result is True
            call_args = mock_producer.send.call_args
            assert call_args.kwargs.get('key') == "+15551234567"
    
    def test_publish_event_failure(self):
        """Test event publishing handles Kafka errors."""
        from src.events import kafka_producer
        from kafka.errors import KafkaError
        kafka_producer._producer = None
        
        mock_producer = Mock()
        mock_producer.send.side_effect = KafkaError("Kafka connection failed")
        
        with patch('src.events.kafka_producer.KafkaProducer', return_value=mock_producer):
            from src.events.kafka_producer import publish_event
            
            event = {"type": "test"}
            result = publish_event(event)
            
            assert result is False


class TestPublishIntroRequest:
    """Test the publish_intro_request convenience function."""
    
    def test_publish_intro_request_structure(self):
        """Test intro request event has correct structure."""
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
            from src.events.kafka_producer import publish_intro_request
            
            result = publish_intro_request(
                requester_phone="+15551234567",
                candidate_phone="+15559876543",
                message_id="msg-123",
                chat_id="chat-456",
                context="Want to connect about AI",
                timestamp="2024-01-15T10:30:00Z"
            )
            
            assert result is True
            assert captured_event is not None
            assert captured_event["type"] == "intro_request"
            assert captured_event["requester_phone"] == "+15551234567"
            assert captured_event["candidate_phone"] == "+15559876543"
            assert captured_event["message_id"] == "msg-123"
            assert captured_event["chat_id"] == "chat-456"
            assert captured_event["context"] == "Want to connect about AI"
    
    def test_publish_intro_request_uses_requester_as_key(self):
        """Test intro request uses requester phone as partition key."""
        from src.events import kafka_producer
        kafka_producer._producer = None
        
        mock_producer = Mock()
        mock_future = Mock()
        mock_future.get.return_value = Mock(topic='test', partition=0, offset=1)
        mock_producer.send.return_value = mock_future
        
        with patch('src.events.kafka_producer.KafkaProducer', return_value=mock_producer):
            from src.events.kafka_producer import publish_intro_request
            
            publish_intro_request(
                requester_phone="+15551234567",
                candidate_phone="+15559876543",
                message_id="msg-123",
                chat_id="chat-456"
            )
            
            call_args = mock_producer.send.call_args
            assert call_args.kwargs.get('key') == "+15551234567"
    
    def test_publish_intro_request_generates_timestamp(self):
        """Test timestamp is generated if not provided."""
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
            from src.events.kafka_producer import publish_intro_request
            
            publish_intro_request(
                requester_phone="+15551234567",
                candidate_phone="+15559876543",
                message_id="msg-123",
                chat_id="chat-456"
            )
            
            assert captured_event["timestamp"] is not None
            # Should be ISO format
            assert "T" in captured_event["timestamp"]


class TestProducerLifecycle:
    """Test producer initialization and cleanup."""
    
    def test_producer_lazy_initialization(self):
        """Test producer is created lazily on first use."""
        from src.events import kafka_producer
        kafka_producer._producer = None
        
        with patch('src.events.kafka_producer.KafkaProducer') as mock_class:
            mock_instance = Mock()
            mock_instance.send.return_value.get.return_value = Mock(
                topic='test', partition=0, offset=1
            )
            mock_class.return_value = mock_instance
            
            # Not created yet
            assert kafka_producer._producer is None
            
            # Force creation by calling _get_producer
            kafka_producer._get_producer()
            
            # Now it should exist
            mock_class.assert_called_once()
    
    def test_close_producer(self):
        """Test producer is properly closed."""
        from src.events import kafka_producer
        
        mock_producer = Mock()
        kafka_producer._producer = mock_producer
        
        kafka_producer.close_producer()
        
        mock_producer.flush.assert_called_once()
        mock_producer.close.assert_called_once()
        assert kafka_producer._producer is None
