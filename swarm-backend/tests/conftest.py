"""
Shared pytest fixtures for Swarm Backend tests.
"""

import os
import sys
import pytest
from unittest.mock import Mock, AsyncMock, patch

# Add swarm-backend to path
sys.path.insert(0, '/Users/user/series_hackathon/swarm-backend')


@pytest.fixture(autouse=True)
def setup_test_env(monkeypatch):
    """Set up test environment variables."""
    monkeypatch.setenv("SERIES_API_BASE_URL", "https://test.series.com")
    monkeypatch.setenv("SERIES_API_KEY", "test-api-key")
    monkeypatch.setenv("SERIES_WEBHOOK_SECRET", "test-webhook-secret")
    monkeypatch.setenv("OPENAI_API_KEY", "test-openai-key")
    monkeypatch.setenv("KAFKA_BOOTSTRAP_SERVERS", "localhost:9092")
    monkeypatch.setenv("KAFKA_TOPIC", "test-topic")


@pytest.fixture
def mock_kafka_producer():
    """Mock KafkaProducer for testing without actual Kafka connection."""
    with patch('src.events.kafka_producer.KafkaProducer') as mock:
        mock_instance = Mock()
        mock_instance.send.return_value.get.return_value = Mock(
            topic='test-topic',
            partition=0,
            offset=1
        )
        mock.return_value = mock_instance
        yield mock_instance


@pytest.fixture
def mock_httpx_client():
    """Mock httpx.AsyncClient for testing Series API calls."""
    with patch('httpx.AsyncClient') as mock:
        mock_instance = AsyncMock()
        mock.return_value = mock_instance
        mock_instance.is_closed = False
        yield mock_instance


@pytest.fixture
def mock_openai():
    """Mock OpenAI client for testing OpenAI API calls."""
    with patch('src.adapters.intro_detector.OpenAI') as mock:
        mock_instance = Mock()
        mock.return_value = mock_instance
        yield mock_instance


@pytest.fixture
def sample_webhook_payload():
    """Sample webhook payload from Series API."""
    return {
        "event_type": "message.received",
        "chat_id": "chat-123",
        "message": {
            "id": "msg-456",
            "from": "+15551234567",
            "body": "Can you introduce me to John Smith? His number is +15559876543",
            "created_at": "2024-01-15T10:30:00Z"
        }
    }


@pytest.fixture
def sample_intro_messages():
    """Various sample messages for intro detection testing."""
    return {
        "clear_intro": "Can you introduce me to Sarah? She's at +15551112222",
        "connect_request": "Please connect me with Bob from the AI team",
        "meeting_request": "I'd love to meet Jane Doe, could you set something up?",
        "not_intro": "Hey, how's it going? Want to grab coffee?",
        "ambiguous": "I was wondering if you know anyone in fintech",
        "with_phone": "Intro me to +1-555-333-4444 please",
    }

