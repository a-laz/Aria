"""
Phase 7 Integration Test Fixtures

Shared fixtures for integration testing, including:
- TestClient for FastAPI webhook server
- Pre-configured SwarmEngine with mock agents
- Seeded ProfileStore with test data
- Series API mock responses
"""

import pytest
import tempfile
import os
import json
from datetime import datetime, timezone, timedelta
from unittest.mock import Mock, AsyncMock, patch, MagicMock

from fastapi.testclient import TestClient

import sys
sys.path.insert(0, '/Users/user/series_hackathon/swarm-backend')

from config.settings import Settings
from src.api.webhook_server import app
from src.engine.swarm_engine import SwarmEngine, SwarmEngineResult
from src.store.profile_store import ProfileStore
from src.models.profile import Profile, IntroHistoryEntry
from src.adapters.series_adapter import SeriesAdapter


# ============================================================================
# Test Client Fixtures
# ============================================================================

@pytest.fixture
def webhook_client():
    """Create a TestClient for the FastAPI webhook server."""
    return TestClient(app)


@pytest.fixture
def webhook_client_with_mocked_kafka(mock_kafka_producer):
    """TestClient with mocked Kafka producer."""
    with patch('src.api.webhook_server.publish_intro_request') as mock_publish:
        mock_publish.return_value = True
        client = TestClient(app)
        yield client, mock_publish


# ============================================================================
# Profile Store Fixtures
# ============================================================================

@pytest.fixture
def temp_profile_path():
    """Create a temporary path for profile store."""
    with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
        f.write('{}')
        temp_path = f.name
    
    yield temp_path
    
    # Cleanup
    try:
        os.unlink(temp_path)
    except:
        pass


@pytest.fixture
def test_settings(temp_profile_path):
    """Create test settings with temporary profile store."""
    return Settings(
        PROFILE_STORE_PATH=temp_profile_path,
        SERIES_API_BASE_URL="https://test.series.com",
        SERIES_API_KEY="test-api-key",
        SERIES_WEBHOOK_SECRET="test-webhook-secret",
        KAFKA_BOOTSTRAP_SERVERS="localhost:9092",
        KAFKA_TOPIC="test-topic",
    )


@pytest.fixture
def seeded_profile_store(temp_profile_path):
    """
    ProfileStore seeded with test profiles for integration testing.
    
    Contains:
    - Alice (+15551234567): AI researcher, values innovation/collaboration
    - Bob (+15559876543): Product manager, values growth/collaboration
    - Charlie (+15551112222): Engineer, opted OUT of intros
    - Diana (+15553334444): Designer, many recent intros (rate limited)
    """
    settings = Settings(PROFILE_STORE_PATH=temp_profile_path)
    store = ProfileStore(settings)
    
    # Alice - Good match potential with Bob
    alice = Profile(
        phone="+15551234567",
        name="Alice",
        bio="AI researcher at TechCorp, passionate about ML applications",
        interests=["machine learning", "startups", "hiking", "AI products"],
        values=["innovation", "collaboration", "integrity"],
        opt_in_status=True,
    )
    
    # Bob - Good match with Alice
    bob = Profile(
        phone="+15559876543",
        name="Bob",
        bio="Product manager building AI tools for enterprises",
        interests=["AI products", "startups", "running", "product strategy"],
        values=["growth", "collaboration", "transparency"],
        opt_in_status=True,
    )
    
    # Charlie - Opted out
    charlie = Profile(
        phone="+15551112222",
        name="Charlie",
        bio="Backend engineer, prefers direct contact",
        interests=["distributed systems", "databases"],
        values=["privacy", "efficiency"],
        opt_in_status=False,  # Opted OUT
    )
    
    # Diana - Rate limited (many recent intros)
    diana = Profile(
        phone="+15553334444",
        name="Diana",
        bio="UX designer at startup",
        interests=["design", "user research"],
        values=["creativity", "empathy"],
        opt_in_status=True,
    )
    # Add many recent intros to Diana
    for i in range(10):
        diana.history.append(IntroHistoryEntry(
            intro_id=f"intro-{i}",
            other_party_phone=f"+1555000{i:04d}",
            role="candidate",
            outcome="completed",
            created_at=datetime.now(timezone.utc) - timedelta(days=i % 7),
        ))
    
    store.upsert(alice)
    store.upsert(bob)
    store.upsert(charlie)
    store.upsert(diana)
    
    return store


# ============================================================================
# SwarmEngine Fixtures
# ============================================================================

@pytest.fixture
def mock_swarm_engine(seeded_profile_store):
    """
    SwarmEngine with mocked agent methods for integration testing.
    Returns predictable results without calling actual LLMs.
    """
    engine = SwarmEngine(
        profile_store=seeded_profile_store,
        publish_events=False,
    )
    
    # Default to approved with good scores
    async def mock_value_agent(context):
        # Higher score if profiles have shared interests
        req_interests = set(context.get("requester_profile", {}).get("interests", []))
        cand_interests = set(context.get("candidate_profile", {}).get("interests", []))
        shared = len(req_interests & cand_interests)
        score = min(60 + shared * 10, 95)
        return {"score": score, "reasoning": f"Shared {shared} interests"}
    
    async def mock_vibes_agent(context):
        # Higher score if both have profiles
        has_req = bool(context.get("requester_profile"))
        has_cand = bool(context.get("candidate_profile"))
        score = 75 if (has_req and has_cand) else 50
        return {"score": score, "reasoning": "Compatible communication styles"}
    
    async def mock_safety_agent(context):
        # Block if candidate not opted in or too many recent intros
        if not context.get("candidate_opt_in", True):
            return {"approved": False, "decision": "BLOCK", "reasoning": "Candidate opted out"}
        if context.get("recent_intros", 0) > 5:
            return {"approved": False, "decision": "BLOCK", "reasoning": "Rate limit exceeded"}
        return {"approved": True, "decision": "APPROVE", "reasoning": "All safety checks passed"}
    
    async def mock_broker_agent(context, value_result, vibes_result, safety_result):
        import json
        value_data = json.loads(value_result) if isinstance(value_result, str) else value_result
        vibes_data = json.loads(vibes_result) if isinstance(vibes_result, str) else vibes_result
        safety_data = json.loads(safety_result) if isinstance(safety_result, str) else safety_result
        
        # Safety veto
        if not safety_data.get("approved", False):
            return {
                "approved": False,
                "reasoning": {"summary": safety_data.get("reasoning", "Safety blocked")},
                "intro_message": None,
            }
        
        # Score threshold
        avg_score = (value_data.get("score", 50) + vibes_data.get("score", 50)) / 2
        approved = avg_score >= 60
        
        req_name = context.get("requester_profile", {}).get("name", "Someone")
        cand_name = context.get("candidate_profile", {}).get("name", "someone")
        
        return {
            "approved": approved,
            "reasoning": {"summary": f"Average score: {avg_score:.1f}"},
            "intro_message": f"Hey {cand_name}, meet {req_name}! You both share interests in AI." if approved else None,
        }
    
    engine._run_value_agent = mock_value_agent
    engine._run_vibes_agent = mock_vibes_agent
    engine._run_safety_agent = mock_safety_agent
    engine._run_broker_agent = mock_broker_agent
    
    return engine


@pytest.fixture
def mock_swarm_engine_denies(seeded_profile_store):
    """SwarmEngine that always denies (for testing denied flow)."""
    engine = SwarmEngine(
        profile_store=seeded_profile_store,
        publish_events=False,
    )
    
    async def mock_value_agent(context):
        return {"score": 30, "reasoning": "Poor value alignment"}
    
    async def mock_vibes_agent(context):
        return {"score": 35, "reasoning": "Incompatible styles"}
    
    async def mock_safety_agent(context):
        return {"approved": True, "decision": "APPROVE", "reasoning": "Safe"}
    
    async def mock_broker_agent(context, value_result, vibes_result, safety_result):
        return {
            "approved": False,
            "reasoning": {"summary": "Scores too low"},
            "intro_message": None,
        }
    
    engine._run_value_agent = mock_value_agent
    engine._run_vibes_agent = mock_vibes_agent
    engine._run_safety_agent = mock_safety_agent
    engine._run_broker_agent = mock_broker_agent
    
    return engine


# ============================================================================
# Series Adapter Fixtures
# ============================================================================

@pytest.fixture
def mock_series_adapter(test_settings):
    """Mocked SeriesAdapter for integration testing."""
    with patch('httpx.AsyncClient') as mock_client_class:
        mock_client = AsyncMock()
        mock_client_class.return_value = mock_client
        mock_client.is_closed = False
        
        # Mock successful responses
        mock_client.post.return_value = Mock(
            status_code=201,
            json=lambda: {
                "id": "chat-12345",
                "participants": ["+15551234567", "+15559876543"],
                "message": {"id": "msg-67890", "body": "Introduction message"}
            }
        )
        
        mock_client.get.return_value = Mock(
            status_code=200,
            json=lambda: {"available": True}
        )
        
        # SeriesAdapter takes individual params, not Settings object
        adapter = SeriesAdapter(
            base_url=test_settings.SERIES_API_BASE_URL,
            api_key=test_settings.SERIES_API_KEY,
        )
        yield adapter, mock_client


# ============================================================================
# Webhook Payload Fixtures
# ============================================================================

@pytest.fixture
def intro_request_webhook_payload():
    """Realistic webhook payload for an intro request."""
    return {
        "api_version": "v2",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "event_id": "evt-abc123",
        "event_type": "message.received",
        "data": {
            "id": "msg-456",
            "chat_id": "chat-789",
            "text": "Can you introduce me to Bob? His number is +15559876543",
            "from_phone": "+15551234567",
            "sent_at": datetime.now(timezone.utc).isoformat(),
            "is_read": False,
            "service": "iMessage",
            "chat_handles": [
                {"identifier": "+15551234567", "is_me": False},
                {"identifier": "+16463458837", "is_me": True}
            ],
            "attachments": []
        }
    }


@pytest.fixture
def non_intro_webhook_payload():
    """Webhook payload for a regular message (not intro request)."""
    return {
        "api_version": "v2",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "event_id": "evt-xyz789",
        "event_type": "message.received",
        "data": {
            "id": "msg-999",
            "chat_id": "chat-888",
            "text": "Hey, how's it going? Want to grab coffee later?",
            "from_phone": "+15551234567",
            "sent_at": datetime.now(timezone.utc).isoformat(),
            "is_read": False,
            "service": "iMessage",
            "chat_handles": [
                {"identifier": "+15551234567", "is_me": False},
                {"identifier": "+16463458837", "is_me": True}
            ],
            "attachments": []
        }
    }


@pytest.fixture
def legacy_webhook_payload():
    """
    Webhook payload in the format the webhook_server.py expects.
    (Different structure from the Kafka event format)
    """
    return {
        "event_type": "message.received",
        "chat_id": "chat-789",
        "message": {
            "id": "msg-456",
            "from": "+15551234567",
            "body": "Can you introduce me to Bob? His number is +15559876543",
            "created_at": datetime.now(timezone.utc).isoformat()
        }
    }


@pytest.fixture
def reaction_webhook_payload():
    """Webhook payload for a reaction event."""
    return {
        "event_type": "reaction.added",
        "message_id": "msg-456",
        "chat_id": "chat-789",
        "reaction": {
            "type": "love",
            "from": "+15551234567"
        }
    }


@pytest.fixture
def typing_indicator_payload():
    """Webhook payload for typing indicator."""
    return {
        "api_version": "v2",
        "event_type": "typing_indicator.received",
        "event_id": "evt-typing-123",
        "data": {
            "chat_id": "chat-789",
            "display": True,
            "chat_handles": [
                {"identifier": "+15551234567", "is_me": False}
            ]
        }
    }


# ============================================================================
# Kafka Event Fixtures
# ============================================================================

@pytest.fixture
def intro_request_event():
    """Kafka event for an intro request."""
    return {
        "type": "intro_request",
        "event_id": "evt-intro-123",
        "requester_phone": "+15551234567",
        "candidate_phone": "+15559876543",
        "message_id": "msg-456",
        "chat_id": "chat-789",
        "context": "Would love to connect about AI products",
        "timestamp": datetime.now(timezone.utc).isoformat()
    }


@pytest.fixture
def decision_event_approved():
    """Kafka event for an approved decision."""
    return {
        "type": "decision",
        "event_id": "evt-decision-123",
        "intro_request_id": "msg-456",
        "requester_phone": "+15551234567",
        "candidate_phone": "+15559876543",
        "approved": True,
        "reasoning": {"summary": "Great match!"},
        "suggested_message": "Hey Bob, meet Alice!",
        "agent_scores": {"value": 85, "vibes": 80, "safety": 100},
        "timestamp": datetime.now(timezone.utc).isoformat()
    }


@pytest.fixture
def decision_event_denied():
    """Kafka event for a denied decision."""
    return {
        "type": "decision",
        "event_id": "evt-decision-456",
        "intro_request_id": "msg-789",
        "requester_phone": "+15551234567",
        "candidate_phone": "+15551112222",
        "approved": False,
        "reasoning": {"summary": "Candidate opted out"},
        "suggested_message": None,
        "agent_scores": {"value": 70, "vibes": 65, "safety": 0},
        "timestamp": datetime.now(timezone.utc).isoformat()
    }


# ============================================================================
# Event Capture Fixtures
# ============================================================================

@pytest.fixture
def captured_kafka_events():
    """Capture events published to Kafka during tests."""
    events = []
    
    def capture(event):
        events.append(event)
    
    return events, capture


@pytest.fixture
def mock_kafka_capture(captured_kafka_events):
    """Mock Kafka producer that captures events."""
    events, capture = captured_kafka_events
    
    with patch('src.events.kafka_producer.get_producer') as mock_get:
        mock_producer = Mock()
        mock_producer.send.return_value.get.return_value = Mock(
            topic='test-topic',
            partition=0,
            offset=len(events)
        )
        
        def side_effect(topic, value):
            capture(value)
            return mock_producer.send.return_value
        
        mock_producer.send.side_effect = side_effect
        mock_get.return_value = mock_producer
        
        yield events, mock_producer

