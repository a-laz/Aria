"""
Tests for Phase 2: Webhook Server

Tests the FastAPI webhook server endpoints and request handling.
"""

import sys
import hmac
import hashlib
import json
import pytest
from unittest.mock import Mock, patch, AsyncMock

sys.path.insert(0, '/Users/user/series_hackathon/swarm-backend')

from fastapi.testclient import TestClient


@pytest.fixture
def test_client():
    """Create a test client for the FastAPI app."""
    from src.api.webhook_server import app
    return TestClient(app)


@pytest.fixture
def webhook_secret():
    """Webhook secret for signature testing."""
    return "test-webhook-secret"


def generate_signature(payload: dict, secret: str) -> str:
    """Generate a valid webhook signature."""
    body = json.dumps(payload).encode('utf-8')
    signature = hmac.new(
        secret.encode('utf-8'),
        body,
        hashlib.sha256
    ).hexdigest()
    return f"sha256={signature}"


class TestHealthEndpoint:
    """Test the /health endpoint."""
    
    def test_health_check_returns_200(self, test_client):
        """Test health endpoint returns 200 OK."""
        response = test_client.get("/health")
        
        assert response.status_code == 200
    
    def test_health_check_returns_status(self, test_client):
        """Test health endpoint returns status field."""
        response = test_client.get("/health")
        data = response.json()
        
        assert data["status"] == "healthy"
        assert "timestamp" in data
    
    def test_health_check_returns_service_name(self, test_client):
        """Test health endpoint returns service name."""
        response = test_client.get("/health")
        data = response.json()
        
        assert data["service"] == "swarm-webhook-server"


class TestRootEndpoint:
    """Test the root endpoint."""
    
    def test_root_returns_200(self, test_client):
        """Test root endpoint returns 200 OK."""
        response = test_client.get("/")
        
        assert response.status_code == 200
    
    def test_root_returns_api_info(self, test_client):
        """Test root endpoint returns API info."""
        response = test_client.get("/")
        data = response.json()
        
        assert "service" in data
        assert "version" in data
        assert "endpoints" in data


class TestWebhookSignatureVerification:
    """Test webhook signature verification."""
    
    def test_valid_signature_accepted(self, test_client, webhook_secret):
        """Test valid signature is accepted."""
        payload = {
            "event_type": "message.received",
            "chat_id": "chat-123",
            "message": {"id": "msg-1", "body": "Hello", "from": "+15551234567"}
        }
        
        # Serialize payload the same way the test client will
        payload_bytes = json.dumps(payload, separators=(",", ":")).encode('utf-8')
        signature = hmac.new(
            webhook_secret.encode('utf-8'),
            payload_bytes,
            hashlib.sha256
        ).hexdigest()
        signature = f"sha256={signature}"
        
        with patch('src.api.webhook_server.settings') as mock_settings:
            mock_settings.SERIES_WEBHOOK_SECRET = webhook_secret
            
            with patch('src.api.webhook_server.detect_intro_request', new_callable=AsyncMock) as mock_detect:
                mock_detect.return_value = Mock(is_intro_request=False)
                
                response = test_client.post(
                    "/webhooks/series",
                    content=payload_bytes,
                    headers={
                        "X-Webhook-Signature": signature,
                        "Content-Type": "application/json"
                    }
                )
        
        assert response.status_code == 200
    
    def test_invalid_signature_rejected(self, test_client):
        """Test invalid signature is rejected."""
        payload = {"event_type": "test"}
        
        with patch('src.api.webhook_server.settings') as mock_settings:
            mock_settings.SERIES_WEBHOOK_SECRET = "real-secret"
            
            response = test_client.post(
                "/webhooks/series",
                json=payload,
                headers={"X-Webhook-Signature": "sha256=invalid"}
            )
        
        assert response.status_code == 401
    
    def test_no_signature_in_dev_mode(self, test_client):
        """Test no signature is accepted when secret is empty (dev mode)."""
        payload = {"event_type": "test"}
        
        with patch('src.api.webhook_server.settings') as mock_settings:
            mock_settings.SERIES_WEBHOOK_SECRET = ""
            
            response = test_client.post(
                "/webhooks/series",
                json=payload
            )
        
        assert response.status_code == 200


class TestMessageReceivedEvent:
    """Test message.received event handling."""
    
    def test_message_received_event(self, test_client):
        """Test message.received event is processed."""
        payload = {
            "event_type": "message.received",
            "chat_id": "chat-123",
            "message": {
                "id": "msg-456",
                "from": "+15551234567",
                "body": "Hello there!",
                "created_at": "2024-01-15T10:30:00Z"
            }
        }
        
        with patch('src.api.webhook_server.settings') as mock_settings:
            mock_settings.SERIES_WEBHOOK_SECRET = ""
            
            with patch('src.api.webhook_server.detect_intro_request', new_callable=AsyncMock) as mock_detect:
                mock_detect.return_value = Mock(is_intro_request=False)
                
                response = test_client.post("/webhooks/series", json=payload)
        
        assert response.status_code == 200
        assert response.json()["status"] == "ok"
        mock_detect.assert_called_once()
        # Verify openai fallback is enabled
        call_kwargs = mock_detect.call_args.kwargs
        assert call_kwargs.get('use_openai_fallback') is True
    
    def test_intro_request_published_to_kafka(self, test_client):
        """Test detected intro request is published to Kafka."""
        payload = {
            "event_type": "message.received",
            "chat_id": "chat-123",
            "message": {
                "id": "msg-456",
                "from": "+15551234567",
                "body": "Can you introduce me to John?",
                "created_at": "2024-01-15T10:30:00Z"
            }
        }
        
        from src.adapters.intro_detector import IntroRequestResult
        mock_result = IntroRequestResult(
            is_intro_request=True,
            confidence=0.9,
            candidate_phone="+15559876543",
            candidate_name="John",
            context="Want to meet John",
            detection_method="keyword"
        )
        
        with patch('src.api.webhook_server.settings') as mock_settings:
            mock_settings.SERIES_WEBHOOK_SECRET = ""
            
            with patch('src.api.webhook_server.detect_intro_request', new_callable=AsyncMock) as mock_detect:
                mock_detect.return_value = mock_result
                
                with patch('src.api.webhook_server.publish_intro_request') as mock_publish:
                    mock_publish.return_value = True
                    
                    response = test_client.post("/webhooks/series", json=payload)
        
        assert response.status_code == 200
        mock_publish.assert_called_once_with(
            requester_phone="+15551234567",
            candidate_phone="+15559876543",
            message_id="msg-456",
            chat_id="chat-123",
            context="Want to meet John",
            timestamp="2024-01-15T10:30:00Z"
        )
    
    def test_empty_message_body_skipped(self, test_client):
        """Test empty message body is skipped."""
        payload = {
            "event_type": "message.received",
            "chat_id": "chat-123",
            "message": {
                "id": "msg-456",
                "from": "+15551234567",
                "body": "",
                "created_at": "2024-01-15T10:30:00Z"
            }
        }
        
        with patch('src.api.webhook_server.settings') as mock_settings:
            mock_settings.SERIES_WEBHOOK_SECRET = ""
            
            with patch('src.api.webhook_server.detect_intro_request', new_callable=AsyncMock) as mock_detect:
                response = test_client.post("/webhooks/series", json=payload)
        
        assert response.status_code == 200
        mock_detect.assert_not_called()


class TestReactionEvent:
    """Test reaction.added event handling."""
    
    def test_reaction_event_processed(self, test_client):
        """Test reaction.added event is processed."""
        payload = {
            "event_type": "reaction.added",
            "message_id": "msg-123",
            "reaction": {
                "type": "like"
            }
        }
        
        with patch('src.api.webhook_server.settings') as mock_settings:
            mock_settings.SERIES_WEBHOOK_SECRET = ""
            
            response = test_client.post("/webhooks/series", json=payload)
        
        assert response.status_code == 200
        assert response.json()["event_type"] == "reaction.added"


class TestUnknownEvent:
    """Test handling of unknown event types."""
    
    def test_unknown_event_returns_ok(self, test_client):
        """Test unknown event types still return 200."""
        payload = {
            "event_type": "unknown.event",
            "data": {}
        }
        
        with patch('src.api.webhook_server.settings') as mock_settings:
            mock_settings.SERIES_WEBHOOK_SECRET = ""
            
            response = test_client.post("/webhooks/series", json=payload)
        
        assert response.status_code == 200


class TestErrorHandling:
    """Test error handling in webhook server."""
    
    def test_invalid_json_returns_400(self, test_client):
        """Test invalid JSON returns 400 error."""
        with patch('src.api.webhook_server.settings') as mock_settings:
            mock_settings.SERIES_WEBHOOK_SECRET = ""
            
            response = test_client.post(
                "/webhooks/series",
                content="not valid json",
                headers={"Content-Type": "application/json"}
            )
        
        assert response.status_code == 400
    
    def test_internal_error_handled(self, test_client):
        """Test internal errors are handled by the exception handler."""
        payload = {
            "event_type": "message.received",
            "chat_id": "chat-123",
            "message": {
                "id": "msg-456",
                "from": "+15551234567",
                "body": "Test",
                "created_at": "2024-01-15T10:30:00Z"
            }
        }
        
        with patch('src.api.webhook_server.settings') as mock_settings:
            mock_settings.SERIES_WEBHOOK_SECRET = ""
            
            with patch('src.api.webhook_server.detect_intro_request', new_callable=AsyncMock) as mock_detect:
                mock_detect.side_effect = Exception("Unexpected error")
                
                # The exception should be caught by the global handler
                # In test client, exceptions propagate, so we just verify it's raised
                with pytest.raises(Exception, match="Unexpected error"):
                    test_client.post("/webhooks/series", json=payload)
