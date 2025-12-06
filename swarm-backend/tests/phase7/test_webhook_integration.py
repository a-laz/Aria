"""
Webhook + Kafka Integration Tests

Tests the integration between the webhook server and Kafka producer,
verifying that messages are correctly processed and published.
"""

import pytest
import hmac
import hashlib
import json
from unittest.mock import Mock, AsyncMock, patch, call
from datetime import datetime, timezone

import sys
sys.path.insert(0, '/Users/user/series_hackathon/swarm-backend')

from fastapi.testclient import TestClient
from src.api.webhook_server import app, verify_webhook_signature


class TestWebhookToKafkaPublishing:
    """Test webhook handler correctly publishes to Kafka."""
    
    def test_intro_request_publishes_to_kafka(
        self,
        webhook_client,
        legacy_webhook_payload,
    ):
        """Intro request message should be published to Kafka."""
        with patch('src.api.webhook_server.publish_intro_request') as mock_publish, \
             patch('src.api.webhook_server.detect_intro_request') as mock_detect:
            
            # Mock intro detection
            async def async_detect(*args, **kwargs):
                return Mock(
                    is_intro_request=True,
                    detection_method="keyword",
                    confidence=0.95,
                    candidate_phone="+15559876543",
                    candidate_name="Bob",
                    context="intro request context"
                )
            mock_detect.side_effect = async_detect
            mock_publish.return_value = True
            
            response = webhook_client.post(
                "/webhooks/series",
                json=legacy_webhook_payload
            )
            
            assert response.status_code == 200
            
            # Verify Kafka publish was called with correct parameters
            mock_publish.assert_called_once()
            call_kwargs = mock_publish.call_args[1]
            
            assert call_kwargs["requester_phone"] == "+15551234567"
            assert call_kwargs["candidate_phone"] == "+15559876543"
            assert call_kwargs["message_id"] == "msg-456"
            assert call_kwargs["chat_id"] == "chat-789"
    
    def test_publish_includes_context(
        self,
        webhook_client,
    ):
        """Published event should include context from detection."""
        payload = {
            "event_type": "message.received",
            "chat_id": "chat-context-test",
            "message": {
                "id": "msg-context",
                "from": "+15551234567",
                "body": "Can you please introduce me to Sarah for the AI project?",
                "created_at": datetime.now(timezone.utc).isoformat()
            }
        }
        
        with patch('src.api.webhook_server.publish_intro_request') as mock_publish, \
             patch('src.api.webhook_server.detect_intro_request') as mock_detect:
            
            detected_context = "Intro to Sarah for AI project"
            
            async def async_detect(*args, **kwargs):
                return Mock(
                    is_intro_request=True,
                    detection_method="openai",
                    confidence=0.88,
                    candidate_phone="+15558887777",
                    candidate_name="Sarah",
                    context=detected_context
                )
            mock_detect.side_effect = async_detect
            mock_publish.return_value = True
            
            webhook_client.post("/webhooks/series", json=payload)
            
            # Verify context was passed
            call_kwargs = mock_publish.call_args[1]
            assert call_kwargs["context"] == detected_context
    
    def test_publish_failure_logged(
        self,
        webhook_client,
        legacy_webhook_payload,
    ):
        """Kafka publish failure should be logged but not fail webhook."""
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
                    context="context"
                )
            mock_detect.side_effect = async_detect
            mock_publish.return_value = False  # Publish fails
            
            response = webhook_client.post(
                "/webhooks/series",
                json=legacy_webhook_payload
            )
            
            # Webhook should still return 200
            assert response.status_code == 200
            
            # Error should be logged
            error_calls = [c for c in mock_logger.error.call_args_list]
            assert any("Failed to publish" in str(c) for c in error_calls)


class TestWebhookSignatureVerification:
    """Test webhook signature verification."""
    
    def test_valid_signature_accepted(self):
        """Valid signature should be accepted."""
        secret = "test-secret"
        payload = b'{"event_type": "message.received"}'
        
        # Generate valid signature
        expected = hmac.new(
            secret.encode('utf-8'),
            payload,
            hashlib.sha256
        ).hexdigest()
        signature = f"sha256={expected}"
        
        result = verify_webhook_signature(payload, signature, secret)
        assert result is True
    
    def test_invalid_signature_rejected(self):
        """Invalid signature should be rejected."""
        secret = "test-secret"
        payload = b'{"event_type": "message.received"}'
        signature = "sha256=invalid_signature_here"
        
        result = verify_webhook_signature(payload, signature, secret)
        assert result is False
    
    def test_missing_signature_in_dev_mode(self):
        """Missing signature should be allowed in dev mode (when secret empty)."""
        result = verify_webhook_signature(b'{}', None, "")
        assert result is True
    
    def test_missing_signature_with_secret_skipped(self):
        """Missing signature with secret set should be skipped (dev mode)."""
        # Current implementation skips verification if no signature provided
        result = verify_webhook_signature(b'{}', None, "secret")
        assert result is True  # Skipped for dev mode
    
    def test_webhook_with_invalid_signature_returns_401(
        self,
        webhook_client,
    ):
        """Webhook with invalid signature should return 401."""
        with patch('src.api.webhook_server.settings') as mock_settings:
            mock_settings.SERIES_WEBHOOK_SECRET = "production-secret"
            
            response = webhook_client.post(
                "/webhooks/series",
                json={"event_type": "message.received"},
                headers={"X-Webhook-Signature": "sha256=invalid"}
            )
            
            # Should reject with 401
            assert response.status_code == 401


class TestWebhookEventRouting:
    """Test routing of different webhook event types."""
    
    def test_message_received_routed_correctly(
        self,
        webhook_client,
        legacy_webhook_payload,
    ):
        """message.received events should be processed."""
        with patch('src.api.webhook_server.process_inbound_message') as mock_process:
            mock_process.return_value = None
            
            response = webhook_client.post(
                "/webhooks/series",
                json=legacy_webhook_payload
            )
            
            assert response.status_code == 200
            mock_process.assert_called_once()
    
    def test_reaction_added_routed_correctly(
        self,
        webhook_client,
        reaction_webhook_payload,
    ):
        """reaction.added events should be processed."""
        with patch('src.api.webhook_server.process_reaction') as mock_process:
            mock_process.return_value = None
            
            response = webhook_client.post(
                "/webhooks/series",
                json=reaction_webhook_payload
            )
            
            assert response.status_code == 200
            mock_process.assert_called_once()
    
    def test_message_sent_acknowledged(
        self,
        webhook_client,
    ):
        """message.sent confirmations should be acknowledged."""
        payload = {
            "event_type": "message.sent",
            "message": {"id": "msg-sent-123"}
        }
        
        response = webhook_client.post("/webhooks/series", json=payload)
        
        assert response.status_code == 200
        assert response.json()["event_type"] == "message.sent"
    
    def test_unknown_event_type_handled(
        self,
        webhook_client,
    ):
        """Unknown event types should be handled gracefully."""
        payload = {"event_type": "unknown.event.type"}
        
        response = webhook_client.post("/webhooks/series", json=payload)
        
        # Should return 200, just log warning
        assert response.status_code == 200
        assert response.json()["event_type"] == "unknown.event.type"


class TestIntroDetectionIntegration:
    """Test integration between webhook and intro detector."""
    
    def test_keyword_detection_triggers_publish(
        self,
        webhook_client,
    ):
        """Keyword-detected intro should trigger Kafka publish."""
        payload = {
            "event_type": "message.received",
            "chat_id": "chat-keyword",
            "message": {
                "id": "msg-keyword",
                "from": "+15551111111",
                "body": "Can you introduce me to John? He's at +15552222222",
                "created_at": datetime.now(timezone.utc).isoformat()
            }
        }
        
        with patch('src.api.webhook_server.publish_intro_request') as mock_publish, \
             patch('src.api.webhook_server.detect_intro_request') as mock_detect:
            
            async def async_detect(*args, **kwargs):
                return Mock(
                    is_intro_request=True,
                    detection_method="keyword",
                    confidence=0.95,
                    candidate_phone="+15552222222",
                    candidate_name="John",
                    context="Intro to John"
                )
            mock_detect.side_effect = async_detect
            mock_publish.return_value = True
            
            response = webhook_client.post("/webhooks/series", json=payload)
            
            assert response.status_code == 200
            mock_publish.assert_called_once()
    
    def test_openai_detection_triggers_publish(
        self,
        webhook_client,
    ):
        """OpenAI-detected intro should trigger Kafka publish."""
        payload = {
            "event_type": "message.received",
            "chat_id": "chat-openai",
            "message": {
                "id": "msg-openai",
                "from": "+15551111111",
                "body": "I'd love to meet your friend Sarah, she sounds amazing!",
                "created_at": datetime.now(timezone.utc).isoformat()
            }
        }
        
        with patch('src.api.webhook_server.publish_intro_request') as mock_publish, \
             patch('src.api.webhook_server.detect_intro_request') as mock_detect:
            
            async def async_detect(*args, **kwargs):
                return Mock(
                    is_intro_request=True,
                    detection_method="openai",
                    confidence=0.78,
                    candidate_phone=None,
                    candidate_name="Sarah",
                    context="Meeting Sarah"
                )
            mock_detect.side_effect = async_detect
            mock_publish.return_value = True
            
            response = webhook_client.post("/webhooks/series", json=payload)
            
            assert response.status_code == 200
            mock_publish.assert_called_once()
            
            # Candidate phone may be empty if only name detected
            call_kwargs = mock_publish.call_args[1]
            assert call_kwargs["candidate_phone"] == ""
    
    def test_empty_message_skipped(
        self,
        webhook_client,
    ):
        """Empty messages should be skipped without calling detector."""
        payload = {
            "event_type": "message.received",
            "chat_id": "chat-empty",
            "message": {
                "id": "msg-empty",
                "from": "+15551111111",
                "body": "",
                "created_at": datetime.now(timezone.utc).isoformat()
            }
        }
        
        with patch('src.api.webhook_server.detect_intro_request') as mock_detect:
            response = webhook_client.post("/webhooks/series", json=payload)
            
            assert response.status_code == 200
            # Detector should not be called for empty messages
            mock_detect.assert_not_called()


class TestWebhookPayloadFormats:
    """Test handling of different webhook payload formats."""
    
    def test_legacy_format_payload(
        self,
        webhook_client,
        legacy_webhook_payload,
    ):
        """Handle legacy webhook format."""
        with patch('src.api.webhook_server.detect_intro_request') as mock_detect:
            async def async_detect(*args, **kwargs):
                return Mock(is_intro_request=False)
            mock_detect.side_effect = async_detect
            
            response = webhook_client.post(
                "/webhooks/series",
                json=legacy_webhook_payload
            )
            
            assert response.status_code == 200
    
    def test_missing_message_field(
        self,
        webhook_client,
    ):
        """Handle payload with missing message field."""
        payload = {
            "event_type": "message.received",
            "chat_id": "chat-123"
            # Missing "message" field
        }
        
        with patch('src.api.webhook_server.detect_intro_request') as mock_detect:
            response = webhook_client.post("/webhooks/series", json=payload)
            
            # Should handle gracefully
            assert response.status_code == 200
            # Detector not called without message body
            mock_detect.assert_not_called()
    
    def test_missing_body_field(
        self,
        webhook_client,
    ):
        """Handle message with missing body field."""
        payload = {
            "event_type": "message.received",
            "chat_id": "chat-123",
            "message": {
                "id": "msg-123",
                "from": "+15551234567"
                # Missing "body" field
            }
        }
        
        with patch('src.api.webhook_server.detect_intro_request') as mock_detect:
            response = webhook_client.post("/webhooks/series", json=payload)
            
            assert response.status_code == 200
            # Detector not called without message body
            mock_detect.assert_not_called()


class TestWebhookHealthCheck:
    """Test webhook server health and status endpoints."""
    
    def test_health_endpoint(
        self,
        webhook_client,
    ):
        """Health endpoint should return healthy status."""
        response = webhook_client.get("/health")
        
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"
        assert data["service"] == "swarm-webhook-server"
        assert "timestamp" in data
    
    def test_root_endpoint(
        self,
        webhook_client,
    ):
        """Root endpoint should return API info."""
        response = webhook_client.get("/")
        
        assert response.status_code == 200
        data = response.json()
        assert data["service"] == "Swarm Backend Webhook Server"
        assert "endpoints" in data

