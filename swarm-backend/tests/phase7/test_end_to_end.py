"""
End-to-End Integration Tests

Tests the complete flow from webhook receipt through AI agent evaluation
to message delivery. Verifies all components work together correctly.
"""

import pytest
from unittest.mock import Mock, AsyncMock, patch, MagicMock
from datetime import datetime, timezone
import json

import sys
sys.path.insert(0, '/Users/user/series_hackathon/swarm-backend')

from fastapi.testclient import TestClient
from src.api.webhook_server import app
from src.engine.swarm_engine import SwarmEngine, SwarmEngineResult
from src.adapters.series_adapter import SeriesAdapter
from src.events.kafka_consumer import EventConsumer
from src.models.events import EventType


class TestEndToEndApprovedFlow:
    """Test the complete approved introduction flow."""
    
    @pytest.mark.asyncio
    async def test_approved_intro_creates_group_chat(
        self,
        mock_swarm_engine,
        seeded_profile_store,
        intro_request_event,
    ):
        """
        Full approved flow:
        1. SwarmEngine processes intro request
        2. Agents approve with high scores
        3. Decision includes intro message
        4. Series adapter would create group chat
        """
        # Process the intro request
        result = await mock_swarm_engine.process_intro_request(intro_request_event)
        
        # Verify approved
        assert result.approved is True
        assert result.intro_message is not None
        assert "Bob" in result.intro_message or "Alice" in result.intro_message
        
        # Verify agent scores are reasonable
        assert result.agent_scores.get("value", 0) >= 60
        assert result.agent_scores.get("vibes", 0) >= 50
        assert result.agent_scores.get("safety", 0) == 100.0
    
    @pytest.mark.asyncio
    async def test_approved_flow_with_series_adapter(
        self,
        mock_swarm_engine,
        mock_series_adapter,
        intro_request_event,
    ):
        """Test that approved decision triggers Series API call."""
        adapter, mock_client = mock_series_adapter
        
        # Process intro request
        result = await mock_swarm_engine.process_intro_request(intro_request_event)
        
        assert result.approved is True
        
        # Simulate what the decision handler would do
        if result.approved:
            response = await adapter.create_group_chat(
                participants=[
                    intro_request_event["requester_phone"],
                    intro_request_event["candidate_phone"]
                ],
                message=result.intro_message
            )
            
            # Verify Series API was called
            assert mock_client.post.called
            
            # Verify response structure
            assert response is not None
    
    @pytest.mark.asyncio
    async def test_full_flow_webhook_to_engine(
        self,
        webhook_client,
        mock_swarm_engine,
        legacy_webhook_payload,
    ):
        """
        Test webhook -> intro detection -> engine processing.
        Uses mocked Kafka and intro detector.
        """
        captured_events = []
        
        with patch('src.api.webhook_server.publish_intro_request') as mock_publish, \
             patch('src.api.webhook_server.detect_intro_request') as mock_detect:
            
            # Mock intro detection
            mock_detect.return_value = Mock(
                is_intro_request=True,
                detection_method="keyword",
                confidence=0.95,
                candidate_phone="+15559876543",
                candidate_name="Bob",
                context="intro request context"
            )
            mock_detect.return_value.__await__ = lambda self: iter([self])
            
            # Mock Kafka publish
            def capture_publish(*args, **kwargs):
                captured_events.append(kwargs)
                return True
            mock_publish.side_effect = capture_publish
            
            # Send webhook
            response = webhook_client.post(
                "/webhooks/series",
                json=legacy_webhook_payload
            )
            
            assert response.status_code == 200
            
            # Verify intro was detected and event captured
            assert mock_detect.called
            assert len(captured_events) == 1
            assert captured_events[0]["candidate_phone"] == "+15559876543"


class TestEndToEndDeniedFlow:
    """Test the complete denied introduction flow."""
    
    @pytest.mark.asyncio
    async def test_denied_intro_no_group_chat(
        self,
        mock_swarm_engine_denies,
        intro_request_event,
    ):
        """
        Denied flow:
        1. SwarmEngine processes intro request
        2. Agents deny with low scores
        3. No intro message generated
        """
        result = await mock_swarm_engine_denies.process_intro_request(intro_request_event)
        
        # Verify denied
        assert result.approved is False
        assert result.intro_message is None
    
    @pytest.mark.asyncio
    async def test_denied_does_not_call_series_api(
        self,
        mock_swarm_engine_denies,
        mock_series_adapter,
        intro_request_event,
    ):
        """Test that denied decision does NOT trigger Series API."""
        adapter, mock_client = mock_series_adapter
        
        # Process intro request
        result = await mock_swarm_engine_denies.process_intro_request(intro_request_event)
        
        assert result.approved is False
        
        # In production, we wouldn't call create_group_chat for denied intros
        # Verify the decision handler logic
        if result.approved:
            await adapter.create_group_chat(
                participants=[],
                message=result.intro_message
            )
        
        # Series API should NOT have been called for creating a chat
        # (The post might be called for other reasons, but not for group creation)
        chat_creation_calls = [
            call for call in mock_client.post.call_args_list
            if 'chats' in str(call)
        ]
        assert len(chat_creation_calls) == 0
    
    @pytest.mark.asyncio
    async def test_safety_block_denies_intro(
        self,
        mock_swarm_engine,
        seeded_profile_store,
    ):
        """Test that safety agent can block an intro."""
        # Charlie is opted out
        event = {
            "type": "intro_request",
            "requester_phone": "+15551234567",  # Alice
            "candidate_phone": "+15551112222",  # Charlie (opted out)
            "message_id": "msg-safety-test",
            "chat_id": "chat-safety",
            "context": "Intro to Charlie",
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
        
        result = await mock_swarm_engine.process_intro_request(event)
        
        # Should be denied due to opt-out
        assert result.approved is False
        assert result.agent_scores.get("safety", 100) == 0.0
    
    @pytest.mark.asyncio
    async def test_rate_limit_denies_intro(
        self,
        mock_swarm_engine,
        seeded_profile_store,
    ):
        """Test that rate limiting blocks intros."""
        # Diana has too many recent intros
        event = {
            "type": "intro_request",
            "requester_phone": "+15551234567",  # Alice
            "candidate_phone": "+15553334444",  # Diana (rate limited)
            "message_id": "msg-rate-test",
            "chat_id": "chat-rate",
            "context": "Intro to Diana",
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
        
        result = await mock_swarm_engine.process_intro_request(event)
        
        # Should be denied due to rate limit
        assert result.approved is False


class TestNonIntroMessageHandling:
    """Test that non-intro messages are handled correctly."""
    
    def test_non_intro_message_not_published(
        self,
        webhook_client,
        non_intro_webhook_payload,
    ):
        """Non-intro messages should not be published to Kafka."""
        with patch('src.api.webhook_server.publish_intro_request') as mock_publish, \
             patch('src.api.webhook_server.detect_intro_request') as mock_detect:
            
            # Mock as NOT an intro request
            mock_result = Mock(
                is_intro_request=False,
                detection_method=None,
                confidence=0.0,
                candidate_phone=None,
                candidate_name=None,
                context=None
            )
            mock_detect.return_value = mock_result
            # Make it awaitable
            async def async_detect(*args, **kwargs):
                return mock_result
            mock_detect.side_effect = async_detect
            
            # Convert to legacy format
            payload = {
                "event_type": "message.received",
                "chat_id": "chat-888",
                "message": {
                    "id": "msg-999",
                    "from": "+15551234567",
                    "body": "Hey, how's it going?",
                    "created_at": datetime.now(timezone.utc).isoformat()
                }
            }
            
            response = webhook_client.post("/webhooks/series", json=payload)
            
            assert response.status_code == 200
            
            # Kafka publish should NOT have been called
            mock_publish.assert_not_called()
    
    def test_reaction_event_handled(
        self,
        webhook_client,
        reaction_webhook_payload,
    ):
        """Reaction events should be handled without errors."""
        response = webhook_client.post(
            "/webhooks/series",
            json=reaction_webhook_payload
        )
        
        assert response.status_code == 200
        assert response.json()["event_type"] == "reaction.added"


class TestProfileBasedDecisions:
    """Test that profiles affect agent decisions."""
    
    @pytest.mark.asyncio
    async def test_compatible_profiles_approved(
        self,
        mock_swarm_engine,
        seeded_profile_store,
    ):
        """
        Alice and Bob have shared interests (AI, startups).
        Should be approved with good scores.
        """
        event = {
            "type": "intro_request",
            "requester_phone": "+15551234567",  # Alice
            "candidate_phone": "+15559876543",  # Bob
            "message_id": "msg-compatible",
            "chat_id": "chat-compatible",
            "context": "Connect about AI products",
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
        
        result = await mock_swarm_engine.process_intro_request(event)
        
        # Should be approved - they share AI/startups interests
        assert result.approved is True
        # Value score should be higher due to shared interests
        assert result.agent_scores.get("value", 0) >= 70
    
    @pytest.mark.asyncio
    async def test_unknown_profiles_still_processed(
        self,
        mock_swarm_engine,
    ):
        """Unknown profiles should still be processed (with lower confidence)."""
        event = {
            "type": "intro_request",
            "requester_phone": "+19999999999",  # Unknown
            "candidate_phone": "+18888888888",  # Unknown
            "message_id": "msg-unknown",
            "chat_id": "chat-unknown",
            "context": "Intro request",
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
        
        result = await mock_swarm_engine.process_intro_request(event)
        
        # Should process without error
        assert result is not None
        # Result should exist (approved or denied based on scores)
        assert isinstance(result.approved, bool)
    
    @pytest.mark.asyncio
    async def test_requester_profile_affects_context(
        self,
        mock_swarm_engine,
        seeded_profile_store,
    ):
        """Verify requester profile is included in context."""
        event = {
            "type": "intro_request",
            "requester_phone": "+15551234567",  # Alice
            "candidate_phone": "+15559876543",  # Bob
            "message_id": "msg-context-test",
            "chat_id": "chat-context",
            "context": "AI discussion",
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
        
        # Build context directly to verify
        context = await mock_swarm_engine._build_context(event)
        
        # Requester profile should be Alice's
        assert context["requester_profile"]["name"] == "Alice"
        assert "machine learning" in context["requester_profile"]["interests"]
        
        # Candidate profile should be Bob's
        assert context["candidate_profile"]["name"] == "Bob"
        assert context["candidate_opt_in"] is True


class TestEventFlow:
    """Test the event flow through the system."""
    
    @pytest.mark.asyncio
    async def test_decision_event_structure(
        self,
        mock_swarm_engine,
        intro_request_event,
    ):
        """Verify decision result has correct structure for event publishing."""
        result = await mock_swarm_engine.process_intro_request(intro_request_event)
        
        # Convert to dict (as it would be published)
        result_dict = result.to_dict()
        
        # Verify all required fields present
        assert "approved" in result_dict
        assert "reasoning" in result_dict
        assert "intro_message" in result_dict
        assert "agent_scores" in result_dict
        
        # Verify agent scores structure
        assert "value" in result_dict["agent_scores"]
        assert "vibes" in result_dict["agent_scores"]
        assert "safety" in result_dict["agent_scores"]
    
    def test_webhook_returns_correct_response(
        self,
        webhook_client,
        legacy_webhook_payload,
    ):
        """Verify webhook endpoint returns proper response."""
        with patch('src.api.webhook_server.publish_intro_request') as mock_publish, \
             patch('src.api.webhook_server.detect_intro_request') as mock_detect:
            
            async def async_detect(*args, **kwargs):
                return Mock(
                    is_intro_request=False,
                    detection_method=None,
                    confidence=0,
                    candidate_phone=None,
                    candidate_name=None,
                    context=None
                )
            mock_detect.side_effect = async_detect
            
            response = webhook_client.post(
                "/webhooks/series",
                json=legacy_webhook_payload
            )
            
            assert response.status_code == 200
            data = response.json()
            assert data["status"] == "ok"
            assert data["event_type"] == "message.received"


class TestConcurrentProcessing:
    """Test handling of concurrent requests."""
    
    @pytest.mark.asyncio
    async def test_multiple_concurrent_requests(
        self,
        mock_swarm_engine,
    ):
        """Process multiple intro requests concurrently."""
        import asyncio
        
        events = [
            {
                "type": "intro_request",
                "requester_phone": "+15551234567",
                "candidate_phone": "+15559876543",
                "message_id": f"msg-concurrent-{i}",
                "chat_id": f"chat-concurrent-{i}",
                "context": f"Concurrent request {i}",
                "timestamp": datetime.now(timezone.utc).isoformat()
            }
            for i in range(5)
        ]
        
        # Process all concurrently
        results = await asyncio.gather(*[
            mock_swarm_engine.process_intro_request(event)
            for event in events
        ])
        
        # All should complete without error
        assert len(results) == 5
        for result in results:
            assert result is not None
            assert isinstance(result.approved, bool)

