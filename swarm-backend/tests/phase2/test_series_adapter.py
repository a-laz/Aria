"""
Tests for Phase 2: Series Adapter

Tests the Series iMessage API client with mocked HTTP responses.
"""

import sys
import pytest
from unittest.mock import Mock, AsyncMock, patch, MagicMock

sys.path.insert(0, '/Users/user/series_hackathon/swarm-backend')


@pytest.fixture
def series_adapter():
    """Create a SeriesAdapter instance for testing."""
    from src.adapters.series_adapter import SeriesAdapter
    return SeriesAdapter(
        base_url="https://test.series.com",
        api_key="test-key",
        sender_phone="+15550001234"
    )


class TestSeriesAdapterInit:
    """Test SeriesAdapter initialization."""
    
    def test_adapter_uses_provided_values(self):
        """Test adapter uses provided configuration."""
        from src.adapters.series_adapter import SeriesAdapter
        
        adapter = SeriesAdapter(
            base_url="https://custom.api.com",
            api_key="custom-key",
            sender_phone="+15559999999"
        )
        
        assert adapter.base_url == "https://custom.api.com"
        assert adapter.api_key == "custom-key"
        assert adapter.sender_phone == "+15559999999"
    
    def test_adapter_strips_trailing_slash(self):
        """Test adapter strips trailing slash from base URL."""
        from src.adapters.series_adapter import SeriesAdapter
        
        adapter = SeriesAdapter(base_url="https://api.com/")
        
        assert adapter.base_url == "https://api.com"
    
    def test_adapter_uses_settings_defaults(self):
        """Test adapter uses settings when no values provided."""
        # Patch settings directly in the module
        with patch('src.adapters.series_adapter.settings') as mock_settings:
            mock_settings.SERIES_API_BASE_URL = "https://settings.api.com"
            mock_settings.SERIES_API_KEY = "settings-key"
            
            from src.adapters.series_adapter import SeriesAdapter
            adapter = SeriesAdapter()
            
            assert adapter.base_url == "https://settings.api.com"
            assert adapter.api_key == "settings-key"


class TestSendMessage:
    """Test send_message method."""
    
    @pytest.mark.asyncio
    async def test_send_message_success(self, series_adapter):
        """Test successful message sending."""
        mock_response = MagicMock()
        mock_response.json.return_value = {"id": "msg-123", "status": "sent"}
        mock_response.raise_for_status = Mock()
        
        mock_client = AsyncMock()
        mock_client.post.return_value = mock_response
        mock_client.is_closed = False
        
        series_adapter._client = mock_client
        
        result = await series_adapter.send_message(
            chat_id="chat-456",
            message="Hello, world!"
        )
        
        assert result["id"] == "msg-123"
        mock_client.post.assert_called_once()
        
        # Check the URL and payload
        call_args = mock_client.post.call_args
        assert "/api/chats/chat-456/chat_messages" in call_args.args[0]
        assert call_args.kwargs["json"]["message"]["body"] == "Hello, world!"
    
    @pytest.mark.asyncio
    async def test_send_message_with_attachments(self, series_adapter):
        """Test sending message with attachments."""
        mock_response = MagicMock()
        mock_response.json.return_value = {"id": "msg-123"}
        mock_response.raise_for_status = Mock()
        
        mock_client = AsyncMock()
        mock_client.post.return_value = mock_response
        mock_client.is_closed = False
        
        series_adapter._client = mock_client
        
        attachments = [{
            "data_base64": "SGVsbG8=",
            "filename": "test.txt",
            "mime_type": "text/plain"
        }]
        
        result = await series_adapter.send_message(
            chat_id="chat-456",
            message="Check this file",
            attachments=attachments
        )
        
        call_args = mock_client.post.call_args
        payload = call_args.kwargs["json"]
        assert "attachments" in payload["message"]


class TestCreateGroupChat:
    """Test create_group_chat method."""
    
    @pytest.mark.asyncio
    async def test_create_group_chat_success(self, series_adapter):
        """Test successful group chat creation."""
        mock_response = MagicMock()
        mock_response.json.return_value = {
            "id": "chat-789",
            "participants": ["+15551111111", "+15552222222"]
        }
        mock_response.raise_for_status = Mock()
        
        mock_client = AsyncMock()
        mock_client.post.return_value = mock_response
        mock_client.is_closed = False
        
        series_adapter._client = mock_client
        
        result = await series_adapter.create_group_chat(
            participants=["+15551111111", "+15552222222"],
            message="Hey everyone, meet each other!"
        )
        
        assert result["id"] == "chat-789"
        
        # Verify payload structure
        call_args = mock_client.post.call_args
        payload = call_args.kwargs["json"]
        assert payload["chat"]["participant_phones"] == ["+15551111111", "+15552222222"]
        assert payload["message"]["body"] == "Hey everyone, meet each other!"
        assert payload["send_from"] == "+15550001234"


class TestCheckiMessageAvailability:
    """Test check_imessage_availability method."""
    
    @pytest.mark.asyncio
    async def test_imessage_available(self, series_adapter):
        """Test checking iMessage availability - available."""
        mock_response = MagicMock()
        mock_response.json.return_value = {"available": True}
        mock_response.raise_for_status = Mock()
        
        mock_client = AsyncMock()
        mock_client.post.return_value = mock_response
        mock_client.is_closed = False
        
        series_adapter._client = mock_client
        
        result = await series_adapter.check_imessage_availability("+15551234567")
        
        assert result is True
    
    @pytest.mark.asyncio
    async def test_imessage_not_available(self, series_adapter):
        """Test checking iMessage availability - not available."""
        mock_response = MagicMock()
        mock_response.json.return_value = {"available": False}
        mock_response.raise_for_status = Mock()
        
        mock_client = AsyncMock()
        mock_client.post.return_value = mock_response
        mock_client.is_closed = False
        
        series_adapter._client = mock_client
        
        result = await series_adapter.check_imessage_availability("+15551234567")
        
        assert result is False
    
    @pytest.mark.asyncio
    async def test_imessage_check_handles_error(self, series_adapter):
        """Test iMessage check handles errors gracefully."""
        import httpx
        
        mock_client = AsyncMock()
        mock_client.post.side_effect = httpx.HTTPStatusError(
            "Server error",
            request=Mock(),
            response=Mock(status_code=500)
        )
        mock_client.is_closed = False
        
        series_adapter._client = mock_client
        
        result = await series_adapter.check_imessage_availability("+15551234567")
        
        assert result is False


class TestTypingIndicators:
    """Test typing indicator methods."""
    
    @pytest.mark.asyncio
    async def test_start_typing(self, series_adapter):
        """Test starting typing indicator."""
        mock_response = MagicMock()
        mock_response.json.return_value = {"status": "typing"}
        mock_response.raise_for_status = Mock()
        
        mock_client = AsyncMock()
        mock_client.post.return_value = mock_response
        mock_client.is_closed = False
        
        series_adapter._client = mock_client
        
        result = await series_adapter.start_typing("chat-123")
        
        call_args = mock_client.post.call_args
        assert "/api/chats/chat-123/start_typing" in call_args.args[0]
    
    @pytest.mark.asyncio
    async def test_stop_typing(self, series_adapter):
        """Test stopping typing indicator."""
        mock_response = MagicMock()
        mock_response.json.return_value = {"status": "stopped"}
        mock_response.raise_for_status = Mock()
        
        mock_client = AsyncMock()
        mock_client.delete.return_value = mock_response
        mock_client.is_closed = False
        
        series_adapter._client = mock_client
        
        result = await series_adapter.stop_typing("chat-123")
        
        call_args = mock_client.delete.call_args
        assert "/api/chats/chat-123/stop_typing" in call_args.args[0]


class TestAdapterContextManager:
    """Test adapter context manager functionality."""
    
    @pytest.mark.asyncio
    async def test_context_manager_closes_client(self, series_adapter):
        """Test context manager closes HTTP client."""
        mock_client = AsyncMock()
        mock_client.is_closed = False
        mock_client.aclose = AsyncMock()
        
        series_adapter._client = mock_client
        
        async with series_adapter:
            pass
        
        mock_client.aclose.assert_called_once()
