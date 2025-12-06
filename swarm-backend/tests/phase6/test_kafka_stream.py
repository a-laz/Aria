"""
Tests for KafkaStreamService

Tests the background Kafka consumer service for the UI,
including lifecycle management and error handling.
"""

import pytest
import threading
import time
from unittest.mock import Mock, patch, MagicMock

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from ui.swarm_council.services.kafka_stream import (
    KafkaStreamService,
    get_kafka_service,
    start_kafka_stream,
    stop_kafka_stream,
)
from ui.swarm_council.services.event_store import EventStore


# ============================================================================
# Fixtures
# ============================================================================

@pytest.fixture
def mock_settings():
    """Mock settings for Kafka configuration."""
    with patch('ui.swarm_council.services.kafka_stream.settings') as mock:
        mock.KAFKA_TOPIC = "test-topic"
        mock.KAFKA_BOOTSTRAP_SERVERS = "localhost:9092"
        mock.get_kafka_config.return_value = {
            "bootstrap_servers": "localhost:9092"
        }
        yield mock


@pytest.fixture
def mock_event_store():
    """Create a mock event store."""
    return Mock(spec=EventStore)


@pytest.fixture
def kafka_service(mock_settings):
    """Create a KafkaStreamService instance."""
    with patch('ui.swarm_council.services.kafka_stream.get_event_store') as mock_get_store:
        mock_get_store.return_value = Mock(spec=EventStore)
        service = KafkaStreamService(topic="test-topic")
        yield service
        # Cleanup
        if service.is_running:
            service.stop()


# ============================================================================
# Initialization Tests
# ============================================================================

class TestKafkaStreamServiceInit:
    """Test KafkaStreamService initialization."""
    
    def test_init_with_default_topic(self, mock_settings):
        """Test initialization with default topic from settings."""
        with patch('ui.swarm_council.services.kafka_stream.get_event_store'):
            service = KafkaStreamService()
            assert service.topic == "test-topic"
    
    def test_init_with_custom_topic(self, mock_settings):
        """Test initialization with custom topic."""
        with patch('ui.swarm_council.services.kafka_stream.get_event_store'):
            service = KafkaStreamService(topic="custom-topic")
            assert service.topic == "custom-topic"
    
    def test_init_not_running(self, mock_settings):
        """Test service is not running after init."""
        with patch('ui.swarm_council.services.kafka_stream.get_event_store'):
            service = KafkaStreamService()
            assert not service.is_running
    
    def test_init_no_error(self, mock_settings):
        """Test no error after init."""
        with patch('ui.swarm_council.services.kafka_stream.get_event_store'):
            service = KafkaStreamService()
            assert service.error is None


# ============================================================================
# Lifecycle Tests
# ============================================================================

class TestKafkaStreamServiceLifecycle:
    """Test service start/stop lifecycle."""
    
    def test_start_returns_true(self, kafka_service, mock_settings):
        """Test start returns True on first call."""
        with patch.object(kafka_service, '_create_consumer') as mock_create:
            mock_consumer = MagicMock()
            mock_consumer.poll.return_value = {}
            mock_create.return_value = mock_consumer
            
            result = kafka_service.start()
            
            assert result is True
            
            # Give thread time to start
            time.sleep(0.1)
            
            kafka_service.stop()
    
    def test_start_twice_returns_false(self, kafka_service, mock_settings):
        """Test starting twice returns False."""
        with patch.object(kafka_service, '_create_consumer') as mock_create:
            mock_consumer = MagicMock()
            mock_consumer.poll.return_value = {}
            mock_create.return_value = mock_consumer
            
            kafka_service.start()
            time.sleep(0.1)
            
            # Second start should return False
            result = kafka_service.start()
            assert result is False
            
            kafka_service.stop()
    
    def test_is_running_after_start(self, kafka_service, mock_settings):
        """Test is_running is True after start."""
        with patch.object(kafka_service, '_create_consumer') as mock_create:
            mock_consumer = MagicMock()
            mock_consumer.poll.return_value = {}
            mock_create.return_value = mock_consumer
            
            kafka_service.start()
            time.sleep(0.1)
            
            # Need to check internal state since is_running checks thread
            assert kafka_service._running is True
            
            kafka_service.stop()
    
    def test_stop_sets_not_running(self, kafka_service, mock_settings):
        """Test stop sets running to False."""
        with patch.object(kafka_service, '_create_consumer') as mock_create:
            mock_consumer = MagicMock()
            mock_consumer.poll.return_value = {}
            mock_create.return_value = mock_consumer
            
            kafka_service.start()
            time.sleep(0.1)
            
            kafka_service.stop()
            time.sleep(0.2)
            
            assert kafka_service._running is False
    
    def test_stop_when_not_running(self, kafka_service):
        """Test stop is safe when not running."""
        # Should not raise
        kafka_service.stop()
        assert kafka_service._running is False


# ============================================================================
# Error Handling Tests
# ============================================================================

class TestKafkaStreamServiceErrors:
    """Test error handling."""
    
    def test_error_on_no_brokers(self, mock_settings):
        """Test error is set when no brokers available."""
        from kafka.errors import NoBrokersAvailable
        
        with patch('ui.swarm_council.services.kafka_stream.get_event_store'):
            with patch('ui.swarm_council.services.kafka_stream.KafkaConsumer') as mock_consumer:
                mock_consumer.side_effect = NoBrokersAvailable()
                
                service = KafkaStreamService()
                service.start()
                
                # Wait for error to be set
                time.sleep(0.2)
                
                assert service.error is not None
                assert "brokers" in service.error.lower()
    
    def test_error_cleared_on_start(self, kafka_service, mock_settings):
        """Test error is cleared when starting."""
        kafka_service._error = "Previous error"
        
        with patch.object(kafka_service, '_create_consumer') as mock_create:
            mock_consumer = MagicMock()
            mock_consumer.poll.return_value = {}
            mock_create.return_value = mock_consumer
            
            kafka_service.start()
            time.sleep(0.1)
            
            # Error should be cleared at start
            assert kafka_service._error is None
            
            kafka_service.stop()


# ============================================================================
# Event Processing Tests
# ============================================================================

class TestKafkaStreamServiceEventProcessing:
    """Test event processing from Kafka."""
    
    def test_events_added_to_store(self, mock_settings):
        """Test that received events are added to event store."""
        mock_store = Mock(spec=EventStore)
        
        with patch('ui.swarm_council.services.kafka_stream.get_event_store') as mock_get:
            mock_get.return_value = mock_store
            
            with patch('ui.swarm_council.services.kafka_stream.KafkaConsumer') as mock_kafka:
                # Create mock consumer that returns one message then empty
                mock_consumer = MagicMock()
                mock_record = MagicMock()
                mock_record.value = {
                    "type": "intro_request",
                    "event_id": "test-123",
                }
                mock_record.offset = 0
                
                # First poll returns message, subsequent polls return empty
                poll_results = [
                    {("test-topic", 0): [mock_record]},
                    {},
                    {},
                ]
                mock_consumer.poll.side_effect = poll_results
                mock_kafka.return_value = mock_consumer
                
                service = KafkaStreamService()
                service.start()
                
                # Wait for processing
                time.sleep(0.3)
                
                service.stop()
                
                # Verify event was added to store
                mock_store.add_event.assert_called()


# ============================================================================
# Singleton Tests
# ============================================================================

class TestKafkaStreamServiceSingleton:
    """Test singleton behavior."""
    
    def test_get_kafka_service_returns_same_instance(self, mock_settings):
        """Test get_kafka_service returns singleton."""
        import ui.swarm_council.services.kafka_stream as module
        module._kafka_service = None
        
        with patch('ui.swarm_council.services.kafka_stream.get_event_store'):
            service1 = get_kafka_service()
            service2 = get_kafka_service()
            
            assert service1 is service2
    
    def test_start_kafka_stream_starts_service(self, mock_settings):
        """Test convenience function starts service."""
        import ui.swarm_council.services.kafka_stream as module
        module._kafka_service = None
        
        with patch('ui.swarm_council.services.kafka_stream.get_event_store'):
            with patch.object(KafkaStreamService, 'start', return_value=True) as mock_start:
                with patch.object(KafkaStreamService, '_create_consumer'):
                    result = start_kafka_stream()
                    
                    mock_start.assert_called_once()
    
    def test_stop_kafka_stream_stops_service(self, mock_settings):
        """Test convenience function stops service."""
        import ui.swarm_council.services.kafka_stream as module
        
        with patch('ui.swarm_council.services.kafka_stream.get_event_store'):
            mock_service = Mock(spec=KafkaStreamService)
            module._kafka_service = mock_service
            
            stop_kafka_stream()
            
            mock_service.stop.assert_called_once()


# ============================================================================
# Consumer Creation Tests
# ============================================================================

class TestKafkaStreamServiceConsumer:
    """Test Kafka consumer creation."""
    
    def test_create_consumer_uses_settings(self, mock_settings):
        """Test consumer is created with settings config."""
        with patch('ui.swarm_council.services.kafka_stream.get_event_store'):
            with patch('ui.swarm_council.services.kafka_stream.KafkaConsumer') as mock_kafka:
                service = KafkaStreamService()
                
                # Call the protected method directly
                service._create_consumer()
                
                # Verify KafkaConsumer was called
                mock_kafka.assert_called_once()
                
                # Check topic was passed
                args, kwargs = mock_kafka.call_args
                assert args[0] == "test-topic"
    
    def test_create_consumer_sets_latest_offset(self, mock_settings):
        """Test consumer is configured for latest offset."""
        with patch('ui.swarm_council.services.kafka_stream.get_event_store'):
            with patch('ui.swarm_council.services.kafka_stream.KafkaConsumer') as mock_kafka:
                service = KafkaStreamService()
                service._create_consumer()
                
                _, kwargs = mock_kafka.call_args
                assert kwargs.get('auto_offset_reset') == 'latest'


# ============================================================================
# Cleanup Tests
# ============================================================================

class TestKafkaStreamServiceCleanup:
    """Test resource cleanup."""
    
    def test_cleanup_closes_consumer(self, kafka_service, mock_settings):
        """Test cleanup closes the consumer."""
        mock_consumer = MagicMock()
        kafka_service._consumer = mock_consumer
        
        kafka_service._cleanup()
        
        mock_consumer.close.assert_called_once()
    
    def test_cleanup_sets_consumer_none(self, kafka_service, mock_settings):
        """Test cleanup sets consumer to None."""
        mock_consumer = MagicMock()
        kafka_service._consumer = mock_consumer
        
        kafka_service._cleanup()
        
        assert kafka_service._consumer is None
    
    def test_cleanup_handles_close_error(self, kafka_service, mock_settings):
        """Test cleanup handles consumer close errors."""
        mock_consumer = MagicMock()
        mock_consumer.close.side_effect = Exception("Close failed")
        kafka_service._consumer = mock_consumer
        
        # Should not raise
        kafka_service._cleanup()
        
        # Consumer should still be None
        assert kafka_service._consumer is None

