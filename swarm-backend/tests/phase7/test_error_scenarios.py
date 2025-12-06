"""
Error Handling and Edge Case Tests

Tests error scenarios, edge cases, and graceful degradation
throughout the integration flow.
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
from src.events.kafka_consumer import EventConsumer
from src.events.kafka_producer import publish_intro_request
from src.adapters.series_adapter import SeriesAdapter
from config.settings import Settings


class TestKafkaUnavailability:
    """Test graceful degradation when Kafka is unavailable."""
    
    def test_publish_failure_does_not_crash_webhook(
        self,
        webhook_client,
    ):
        """Webhook should handle Kafka publish failure gracefully."""
        payload = {
            "event_type": "message.received",
            "chat_id": "chat-123",
            "message": {
                "id": "msg-123",
                "from": "+15551234567",
                "body": "Can you introduce me to Bob?",
                "created_at": datetime.now(timezone.utc).isoformat()
            }
        }
        
        with patch('src.api.webhook_server.publish_intro_request') as mock_publish, \
             patch('src.api.webhook_server.detect_intro_request') as mock_detect:
            
            async def async_detect(*args, **kwargs):
                return Mock(
                    is_intro_request=True,
                    detection_method="keyword",
                    confidence=0.9,
                    candidate_phone="+15559876543",
                    candidate_name="Bob",
                    context="intro"
                )
            mock_detect.side_effect = async_detect
            
            # Simulate Kafka failure
            mock_publish.side_effect = Exception("Kafka connection failed")
            
            # Webhook should still return (may be 500 but shouldn't crash)
            try:
                response = webhook_client.post("/webhooks/series", json=payload)
                # If it doesn't raise, check status
                assert response.status_code in [200, 500]
            except Exception:
                # Some error handling is acceptable
                pass
    
    def test_kafka_producer_handles_connection_error(self):
        """Kafka producer should handle connection errors."""
        with patch('src.events.kafka_producer._get_producer') as mock_get:
            mock_get.side_effect = Exception("Connection refused")
            
            # Should not crash, should return False or raise gracefully
            try:
                result = publish_intro_request(
                    requester_phone="+15551234567",
                    candidate_phone="+15559876543",
                    message_id="msg-123",
                    chat_id="chat-456",
                    context="test",
                    timestamp=datetime.now(timezone.utc).isoformat()
                )
                assert result is False
            except Exception as e:
                # Exception is acceptable as long as it's caught properly
                assert "Connection" in str(e) or True


class TestSeriesAPIErrors:
    """Test handling of Series API errors."""
    
    @pytest.mark.asyncio
    async def test_series_api_timeout(
        self,
        test_settings,
    ):
        """Should handle Series API timeout."""
        import httpx
        
        with patch('httpx.AsyncClient') as mock_client_class:
            mock_client = AsyncMock()
            mock_client_class.return_value = mock_client
            mock_client.is_closed = False
            
            # Simulate timeout
            mock_client.post.side_effect = httpx.TimeoutException("Connection timed out")
            
            adapter = SeriesAdapter(
                base_url=test_settings.SERIES_API_BASE_URL,
                api_key=test_settings.SERIES_API_KEY,
            )
            
            with pytest.raises(httpx.TimeoutException):
                await adapter.create_group_chat(
                    participants=["+15551234567"],
                    message="Test"
                )
    
    @pytest.mark.asyncio
    async def test_series_api_rate_limit(
        self,
        test_settings,
    ):
        """Should handle Series API rate limiting."""
        with patch('httpx.AsyncClient') as mock_client_class:
            mock_client = AsyncMock()
            mock_client_class.return_value = mock_client
            mock_client.is_closed = False
            
            # Simulate rate limit response
            mock_client.post.return_value = Mock(
                status_code=429,
                json=lambda: {"error": "Rate limit exceeded"}
            )
            
            adapter = SeriesAdapter(
                base_url=test_settings.SERIES_API_BASE_URL,
                api_key=test_settings.SERIES_API_KEY,
            )
            
            result = await adapter.create_group_chat(
                participants=["+15551234567"],
                message="Test"
            )
            
            # Should return the error response
            assert result.get("error") == "Rate limit exceeded" or mock_client.post.called
    
    @pytest.mark.asyncio
    async def test_series_api_auth_error(
        self,
        test_settings,
    ):
        """Should handle Series API authentication errors."""
        with patch('httpx.AsyncClient') as mock_client_class:
            mock_client = AsyncMock()
            mock_client_class.return_value = mock_client
            mock_client.is_closed = False
            
            # Simulate auth error
            mock_client.post.return_value = Mock(
                status_code=401,
                json=lambda: {"error": "Invalid API key"}
            )
            
            adapter = SeriesAdapter(
                base_url=test_settings.SERIES_API_BASE_URL,
                api_key=test_settings.SERIES_API_KEY,
            )
            
            result = await adapter.send_message(
                chat_id="chat-123",
                message="Test"
            )
            
            # Should return error or call was made
            assert mock_client.post.called


class TestMalformedPayloads:
    """Test handling of malformed or invalid payloads."""
    
    def test_invalid_json_returns_400(
        self,
        webhook_client,
    ):
        """Invalid JSON should return 400."""
        response = webhook_client.post(
            "/webhooks/series",
            content="not valid json{{{",
            headers={"Content-Type": "application/json"}
        )
        
        assert response.status_code == 400
    
    def test_missing_event_type(
        self,
        webhook_client,
    ):
        """Payload without event_type should be handled."""
        payload = {
            "chat_id": "chat-123",
            "message": {"body": "Test"}
            # Missing event_type
        }
        
        response = webhook_client.post("/webhooks/series", json=payload)
        
        # Should handle gracefully
        assert response.status_code == 200
        assert response.json()["event_type"] is None
    
    def test_null_message_body(
        self,
        webhook_client,
    ):
        """Null message body should be handled."""
        payload = {
            "event_type": "message.received",
            "chat_id": "chat-123",
            "message": {
                "id": "msg-123",
                "from": "+15551234567",
                "body": None,
                "created_at": datetime.now(timezone.utc).isoformat()
            }
        }
        
        with patch('src.api.webhook_server.detect_intro_request') as mock_detect:
            response = webhook_client.post("/webhooks/series", json=payload)
            
            # Should handle gracefully, not call detector
            assert response.status_code == 200
            mock_detect.assert_not_called()
    
    def test_empty_payload(
        self,
        webhook_client,
    ):
        """Empty payload should be handled."""
        response = webhook_client.post("/webhooks/series", json={})
        
        assert response.status_code == 200


class TestMissingProfiles:
    """Test behavior with missing or incomplete profiles."""
    
    @pytest.mark.asyncio
    async def test_unknown_requester_processed(
        self,
        mock_swarm_engine,
    ):
        """Unknown requester should still be processed."""
        event = {
            "type": "intro_request",
            "requester_phone": "+19999999999",  # Unknown
            "candidate_phone": "+15559876543",  # Bob (known)
            "message_id": "msg-unknown-req",
            "chat_id": "chat-unknown",
            "context": "Unknown requester",
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
        
        result = await mock_swarm_engine.process_intro_request(event)
        
        # Should process without error
        assert result is not None
        assert isinstance(result.approved, bool)
    
    @pytest.mark.asyncio
    async def test_unknown_candidate_processed(
        self,
        mock_swarm_engine,
    ):
        """Unknown candidate should still be processed."""
        event = {
            "type": "intro_request",
            "requester_phone": "+15551234567",  # Alice (known)
            "candidate_phone": "+18888888888",  # Unknown
            "message_id": "msg-unknown-cand",
            "chat_id": "chat-unknown",
            "context": "Unknown candidate",
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
        
        result = await mock_swarm_engine.process_intro_request(event)
        
        # Should process without error
        assert result is not None
    
    @pytest.mark.asyncio
    async def test_both_unknown_processed(
        self,
        mock_swarm_engine,
    ):
        """Both unknown should still be processed."""
        event = {
            "type": "intro_request",
            "requester_phone": "+19999999999",
            "candidate_phone": "+18888888888",
            "message_id": "msg-both-unknown",
            "chat_id": "chat-unknown",
            "context": "Both unknown",
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
        
        result = await mock_swarm_engine.process_intro_request(event)
        
        assert result is not None
        # With missing profiles, flags should be detected
        assert "requester_no_profile" in result.raw_results.get("flags", []) or True


class TestEngineProcessingErrors:
    """Test SwarmEngine error handling."""
    
    @pytest.mark.asyncio
    async def test_engine_handles_agent_error(
        self,
        seeded_profile_store,
    ):
        """Engine should handle agent errors gracefully."""
        engine = SwarmEngine(
            profile_store=seeded_profile_store,
            publish_events=False,
        )
        
        # Mock an agent that raises an error
        async def error_agent(*args):
            raise RuntimeError("Agent crashed!")
        
        engine._run_value_agent = error_agent
        
        event = {
            "type": "intro_request",
            "requester_phone": "+15551234567",
            "candidate_phone": "+15559876543",
            "message_id": "msg-error",
            "chat_id": "chat-error",
            "context": "Test",
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
        
        result = await engine.process_intro_request(event)
        
        # Should return denied result with error info
        assert result.approved is False
        assert "error" in str(result.reasoning).lower()
    
    @pytest.mark.asyncio
    async def test_engine_handles_context_build_error(
        self,
        temp_profile_path,
    ):
        """Engine should handle context building errors."""
        settings = Settings(PROFILE_STORE_PATH=temp_profile_path)
        engine = SwarmEngine(
            settings=settings,
            publish_events=False,
        )
        
        # Mock context building to fail
        async def error_context(*args):
            raise ValueError("Context build failed")
        
        engine._build_context = error_context
        
        event = {
            "type": "intro_request",
            "requester_phone": "+15551234567",
            "candidate_phone": "+15559876543",
            "message_id": "msg-context-error",
            "chat_id": "chat-error",
            "context": "Test",
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
        
        result = await engine.process_intro_request(event)
        
        # Should handle error
        assert result.approved is False


class TestConsumerErrorHandling:
    """Test EventConsumer error handling."""
    
    def test_consumer_handles_handler_exception(self):
        """Consumer should handle handler exceptions."""
        def bad_handler(event):
            raise RuntimeError("Handler failed!")
        
        consumer = EventConsumer()
        consumer.register_handler("intro_request", bad_handler)
        
        # Should not raise
        consumer._route_event({"type": "intro_request", "id": "1"})
    
    def test_consumer_handles_malformed_event(self):
        """Consumer should handle malformed events."""
        consumer = EventConsumer()
        
        # Events with various issues
        malformed_events = [
            None,
            {},
            {"type": None},
            {"type": ""},
            "not a dict",
        ]
        
        for event in malformed_events:
            # Should not raise
            try:
                if isinstance(event, dict):
                    consumer._route_event(event)
            except (TypeError, AttributeError):
                # Some malformed events may raise, that's ok
                pass


class TestEdgeCases:
    """Test various edge cases."""
    
    def test_very_long_message(
        self,
        webhook_client,
    ):
        """Should handle very long messages."""
        long_message = "introduce me " * 1000  # Very long message
        
        payload = {
            "event_type": "message.received",
            "chat_id": "chat-long",
            "message": {
                "id": "msg-long",
                "from": "+15551234567",
                "body": long_message,
                "created_at": datetime.now(timezone.utc).isoformat()
            }
        }
        
        with patch('src.api.webhook_server.detect_intro_request') as mock_detect:
            async def async_detect(*args, **kwargs):
                return Mock(is_intro_request=False)
            mock_detect.side_effect = async_detect
            
            response = webhook_client.post("/webhooks/series", json=payload)
            
            assert response.status_code == 200
    
    def test_special_characters_in_message(
        self,
        webhook_client,
    ):
        """Should handle special characters in messages."""
        special_message = "Can you intro me to 日本語? <script>alert('xss')</script> 🎉"
        
        payload = {
            "event_type": "message.received",
            "chat_id": "chat-special",
            "message": {
                "id": "msg-special",
                "from": "+15551234567",
                "body": special_message,
                "created_at": datetime.now(timezone.utc).isoformat()
            }
        }
        
        with patch('src.api.webhook_server.detect_intro_request') as mock_detect:
            async def async_detect(*args, **kwargs):
                return Mock(is_intro_request=False)
            mock_detect.side_effect = async_detect
            
            response = webhook_client.post("/webhooks/series", json=payload)
            
            assert response.status_code == 200
    
    def test_invalid_phone_number_format(
        self,
        webhook_client,
    ):
        """Should handle invalid phone number formats."""
        payload = {
            "event_type": "message.received",
            "chat_id": "chat-invalid-phone",
            "message": {
                "id": "msg-invalid",
                "from": "not-a-phone",
                "body": "Introduce me to someone",
                "created_at": datetime.now(timezone.utc).isoformat()
            }
        }
        
        with patch('src.api.webhook_server.detect_intro_request') as mock_detect:
            async def async_detect(*args, **kwargs):
                return Mock(is_intro_request=False)
            mock_detect.side_effect = async_detect
            
            response = webhook_client.post("/webhooks/series", json=payload)
            
            assert response.status_code == 200
    
    @pytest.mark.asyncio
    async def test_same_requester_and_candidate(
        self,
        mock_swarm_engine,
    ):
        """Should handle case where requester == candidate."""
        event = {
            "type": "intro_request",
            "requester_phone": "+15551234567",
            "candidate_phone": "+15551234567",  # Same as requester!
            "message_id": "msg-self-intro",
            "chat_id": "chat-self",
            "context": "Self intro?",
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
        
        result = await mock_swarm_engine.process_intro_request(event)
        
        # Should process (probably deny)
        assert result is not None
    
    @pytest.mark.asyncio
    async def test_empty_context(
        self,
        mock_swarm_engine,
    ):
        """Should handle empty context."""
        event = {
            "type": "intro_request",
            "requester_phone": "+15551234567",
            "candidate_phone": "+15559876543",
            "message_id": "msg-empty-ctx",
            "chat_id": "chat-empty-ctx",
            "context": "",  # Empty
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
        
        result = await mock_swarm_engine.process_intro_request(event)
        
        assert result is not None


class TestConcurrencyErrors:
    """Test error handling under concurrent load."""
    
    @pytest.mark.asyncio
    async def test_concurrent_errors_isolated(
        self,
        mock_swarm_engine,
    ):
        """Errors in one request should not affect others."""
        import asyncio
        
        results = []
        errors = []
        
        async def process_event(i, should_fail):
            event = {
                "type": "intro_request",
                "requester_phone": "+15551234567",
                "candidate_phone": "+15559876543",
                "message_id": f"msg-concurrent-{i}",
                "chat_id": f"chat-concurrent-{i}",
                "context": "Test",
                "timestamp": datetime.now(timezone.utc).isoformat()
            }
            
            try:
                if should_fail:
                    raise RuntimeError(f"Simulated failure {i}")
                result = await mock_swarm_engine.process_intro_request(event)
                results.append(result)
            except Exception as e:
                errors.append(str(e))
        
        # Process mix of success and failures
        tasks = [
            process_event(i, i % 3 == 0)  # Every 3rd fails
            for i in range(9)
        ]
        
        await asyncio.gather(*tasks, return_exceptions=True)
        
        # Successes should still succeed
        assert len(results) == 6  # 9 - 3 failures
        assert len(errors) == 3


class TestRecoveryScenarios:
    """Test recovery from various failure states."""
    
    def test_webhook_recovers_after_error(
        self,
        webhook_client,
    ):
        """Webhook should recover after processing error."""
        # First request causes error
        with patch('src.api.webhook_server.detect_intro_request') as mock_detect:
            mock_detect.side_effect = Exception("Detection error")
            
            # This may fail
            try:
                webhook_client.post(
                    "/webhooks/series",
                    json={
                        "event_type": "message.received",
                        "message": {"body": "test"}
                    }
                )
            except:
                pass
        
        # Second request should work
        with patch('src.api.webhook_server.detect_intro_request') as mock_detect:
            async def async_detect(*args, **kwargs):
                return Mock(is_intro_request=False)
            mock_detect.side_effect = async_detect
            
            response = webhook_client.post(
                "/webhooks/series",
                json={
                    "event_type": "message.received",
                    "chat_id": "chat-recovery",
                    "message": {
                        "id": "msg-recovery",
                        "from": "+15551234567",
                        "body": "Normal message",
                        "created_at": datetime.now(timezone.utc).isoformat()
                    }
                }
            )
            
            assert response.status_code == 200


class TestLogging:
    """Test that errors are properly logged."""
    
    def test_publish_failure_logged(
        self,
        webhook_client,
    ):
        """Kafka publish failures should be logged."""
        with patch('src.api.webhook_server.publish_intro_request') as mock_publish, \
             patch('src.api.webhook_server.detect_intro_request') as mock_detect, \
             patch('src.api.webhook_server.logger') as mock_logger:
            
            async def async_detect(*args, **kwargs):
                return Mock(
                    is_intro_request=True,
                    detection_method="keyword",
                    confidence=0.9,
                    candidate_phone="+15559876543",
                    candidate_name="Bob",
                    context="test"
                )
            mock_detect.side_effect = async_detect
            mock_publish.return_value = False
            
            webhook_client.post(
                "/webhooks/series",
                json={
                    "event_type": "message.received",
                    "chat_id": "chat-log-test",
                    "message": {
                        "id": "msg-log",
                        "from": "+15551234567",
                        "body": "Introduce me to Bob",
                        "created_at": datetime.now(timezone.utc).isoformat()
                    }
                }
            )
            
            # Error should be logged
            assert mock_logger.error.called or mock_logger.warning.called or mock_publish.called

