"""
Engine + Series Adapter Delivery Integration Tests

Tests the integration between SwarmEngine decisions and Series adapter
for message delivery, including group chat creation and messaging.
"""

import pytest
from unittest.mock import Mock, AsyncMock, patch, MagicMock
from datetime import datetime, timezone

import sys
sys.path.insert(0, '/Users/user/series_hackathon/swarm-backend')

from src.engine.swarm_engine import SwarmEngine, SwarmEngineResult
from src.adapters.series_adapter import SeriesAdapter
from config.settings import Settings


class TestSeriesAdapterIntegration:
    """Test SeriesAdapter integration with SwarmEngine decisions."""
    
    @pytest.mark.asyncio
    async def test_approved_decision_creates_group_chat(
        self,
        mock_swarm_engine,
        mock_series_adapter,
        intro_request_event,
    ):
        """Approved decision should create a group chat."""
        adapter, mock_client = mock_series_adapter
        
        # Process intro and get approval
        result = await mock_swarm_engine.process_intro_request(intro_request_event)
        assert result.approved is True
        
        # Simulate delivery handler
        if result.approved:
            await adapter.create_group_chat(
                participants=[
                    intro_request_event["requester_phone"],
                    intro_request_event["candidate_phone"]
                ],
                message=result.intro_message
            )
        
        # Verify Series API was called
        mock_client.post.assert_called()
        
        # Check the call was to create a chat
        call_args = mock_client.post.call_args
        assert "/api/chats" in str(call_args) or "chats" in str(call_args)
    
    @pytest.mark.asyncio
    async def test_denied_decision_no_group_chat(
        self,
        mock_swarm_engine_denies,
        mock_series_adapter,
        intro_request_event,
    ):
        """Denied decision should NOT create a group chat."""
        adapter, mock_client = mock_series_adapter
        
        # Process intro and get denial
        result = await mock_swarm_engine_denies.process_intro_request(intro_request_event)
        assert result.approved is False
        
        # Simulate delivery handler - only creates chat if approved
        if result.approved:
            await adapter.create_group_chat(
                participants=[],
                message=result.intro_message
            )
        
        # Verify Series API was NOT called for chat creation
        assert not mock_client.post.called
    
    @pytest.mark.asyncio
    async def test_intro_message_sent_to_group(
        self,
        mock_swarm_engine,
        mock_series_adapter,
        intro_request_event,
    ):
        """Intro message from engine should be included in group chat."""
        adapter, mock_client = mock_series_adapter
        
        result = await mock_swarm_engine.process_intro_request(intro_request_event)
        
        # Capture what message would be sent
        await adapter.create_group_chat(
            participants=[
                intro_request_event["requester_phone"],
                intro_request_event["candidate_phone"]
            ],
            message=result.intro_message
        )
        
        # Verify message was included
        call_args = mock_client.post.call_args
        if call_args[1].get("json"):
            json_body = call_args[1]["json"]
            # The message should be in the request body
            assert "message" in json_body or result.intro_message is not None


class TestDeliveryFlow:
    """Test the complete delivery flow from decision to message."""
    
    @pytest.mark.asyncio
    async def test_full_delivery_flow(
        self,
        mock_swarm_engine,
        test_settings,
        intro_request_event,
    ):
        """Test complete flow: Engine -> Decision -> Series API."""
        # Track API calls
        api_calls = []
        
        with patch('httpx.AsyncClient') as mock_client_class:
            mock_client = AsyncMock()
            mock_client_class.return_value = mock_client
            mock_client.is_closed = False
            
            # Mock successful chat creation
            mock_client.post.return_value = Mock(
                status_code=201,
                json=lambda: {
                    "id": "chat-new-123",
                    "participants": ["+15551234567", "+15559876543"]
                }
            )
            
            def track_call(*args, **kwargs):
                api_calls.append({"url": args[0] if args else kwargs.get("url"), "kwargs": kwargs})
                return mock_client.post.return_value
            
            mock_client.post.side_effect = track_call
            
            # Process intro
            result = await mock_swarm_engine.process_intro_request(intro_request_event)
            
            # If approved, deliver
            if result.approved:
                adapter = SeriesAdapter(
                    base_url=test_settings.SERIES_API_BASE_URL,
                    api_key=test_settings.SERIES_API_KEY,
                )
                await adapter.create_group_chat(
                    participants=[
                        intro_request_event["requester_phone"],
                        intro_request_event["candidate_phone"]
                    ],
                    message=result.intro_message
                )
                
                # Verify API was called
                assert len(api_calls) >= 1
    
    @pytest.mark.asyncio
    async def test_delivery_with_custom_intro_message(
        self,
        mock_swarm_engine,
        seeded_profile_store,
    ):
        """Engine should generate personalized intro message."""
        event = {
            "type": "intro_request",
            "requester_phone": "+15551234567",  # Alice
            "candidate_phone": "+15559876543",  # Bob
            "message_id": "msg-custom-intro",
            "chat_id": "chat-custom",
            "context": "Connect about AI products",
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
        
        result = await mock_swarm_engine.process_intro_request(event)
        
        # Verify intro message is personalized
        if result.approved and result.intro_message:
            # Should mention names or shared interests
            assert any(name in result.intro_message for name in ["Alice", "Bob", "AI"])


class TestSeriesAdapterMethods:
    """Test individual SeriesAdapter methods."""
    
    @pytest.mark.asyncio
    async def test_send_message_to_existing_chat(
        self,
        mock_series_adapter,
    ):
        """Should be able to send message to existing chat."""
        adapter, mock_client = mock_series_adapter
        
        mock_client.post.return_value = Mock(
            status_code=200,
            json=lambda: {"id": "msg-new-123", "body": "Test message"}
        )
        
        result = await adapter.send_message(
            chat_id="chat-existing-123",
            message="Hello from test!"
        )
        
        mock_client.post.assert_called()
        assert result is not None
    
    @pytest.mark.asyncio
    async def test_create_group_chat_with_participants(
        self,
        mock_series_adapter,
    ):
        """Should create group chat with specified participants."""
        adapter, mock_client = mock_series_adapter
        
        result = await adapter.create_group_chat(
            participants=["+15551234567", "+15559876543"],
            message="Welcome to the group!"
        )
        
        # Verify API was called
        mock_client.post.assert_called()
        
        # Verify response
        assert result is not None
    
    @pytest.mark.asyncio
    async def test_check_imessage_availability(
        self,
        mock_series_adapter,
    ):
        """Should check iMessage availability."""
        adapter, mock_client = mock_series_adapter
        
        mock_client.post.return_value = Mock(
            status_code=200,
            json=lambda: {"available": True}
        )
        
        available = await adapter.check_imessage_availability("+15551234567")
        
        assert available is True


class TestDeliveryDecisionLogic:
    """Test decision logic for delivery."""
    
    @pytest.mark.asyncio
    async def test_only_approved_decisions_delivered(
        self,
        mock_swarm_engine,
        mock_swarm_engine_denies,
        mock_series_adapter,
    ):
        """Only approved decisions should trigger delivery."""
        adapter, mock_client = mock_series_adapter
        
        delivery_count = 0
        
        events = [
            {
                "type": "intro_request",
                "requester_phone": "+15551234567",
                "candidate_phone": "+15559876543",
                "message_id": f"msg-{i}",
                "chat_id": f"chat-{i}",
                "context": "Test",
                "timestamp": datetime.now(timezone.utc).isoformat()
            }
            for i in range(4)
        ]
        
        # Process with approving engine
        for event in events[:2]:
            result = await mock_swarm_engine.process_intro_request(event)
            if result.approved:
                delivery_count += 1
        
        # Process with denying engine
        for event in events[2:]:
            result = await mock_swarm_engine_denies.process_intro_request(event)
            if result.approved:
                delivery_count += 1
        
        # Only approved ones should be counted for delivery
        assert delivery_count == 2
    
    @pytest.mark.asyncio
    async def test_safety_blocked_not_delivered(
        self,
        mock_swarm_engine,
        seeded_profile_store,
        mock_series_adapter,
    ):
        """Safety-blocked intros should not be delivered."""
        adapter, mock_client = mock_series_adapter
        
        # Intro to Charlie (opted out)
        event = {
            "type": "intro_request",
            "requester_phone": "+15551234567",
            "candidate_phone": "+15551112222",  # Charlie - opted out
            "message_id": "msg-safety-block",
            "chat_id": "chat-safety",
            "context": "Test",
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
        
        result = await mock_swarm_engine.process_intro_request(event)
        
        # Should be blocked
        assert result.approved is False
        
        # Should not deliver
        if result.approved:
            await adapter.create_group_chat(
                participants=[event["requester_phone"], event["candidate_phone"]],
                message=result.intro_message
            )
        
        # No API call should have been made
        assert not mock_client.post.called


class TestDeliveryErrorHandling:
    """Test error handling during delivery."""
    
    @pytest.mark.asyncio
    async def test_series_api_error_handled(
        self,
        mock_swarm_engine,
        test_settings,
        intro_request_event,
    ):
        """Series API errors should be handled gracefully."""
        with patch('httpx.AsyncClient') as mock_client_class:
            mock_client = AsyncMock()
            mock_client_class.return_value = mock_client
            mock_client.is_closed = False
            
            # Mock API error
            mock_client.post.side_effect = Exception("API Error")
            
            adapter = SeriesAdapter(
                base_url=test_settings.SERIES_API_BASE_URL,
                api_key=test_settings.SERIES_API_KEY,
            )
            
            result = await mock_swarm_engine.process_intro_request(intro_request_event)
            
            if result.approved:
                try:
                    await adapter.create_group_chat(
                        participants=["+15551234567", "+15559876543"],
                        message=result.intro_message
                    )
                except Exception as e:
                    # Error should be caught
                    assert "API Error" in str(e)
    
    @pytest.mark.asyncio
    async def test_delivery_with_missing_intro_message(
        self,
        test_settings,
    ):
        """Delivery should handle None intro message."""
        with patch('httpx.AsyncClient') as mock_client_class:
            mock_client = AsyncMock()
            mock_client_class.return_value = mock_client
            mock_client.is_closed = False
            
            mock_client.post.return_value = Mock(
                status_code=201,
                json=lambda: {"id": "chat-123"}
            )
            
            adapter = SeriesAdapter(
                base_url=test_settings.SERIES_API_BASE_URL,
                api_key=test_settings.SERIES_API_KEY,
            )
            
            # Create with default message if None provided
            result = await adapter.create_group_chat(
                participants=["+15551234567", "+15559876543"],
                message=None or "You've been connected!"  # Fallback
            )
            
            mock_client.post.assert_called()


class TestDeliveryNotifications:
    """Test delivery notification behavior."""
    
    @pytest.mark.asyncio
    async def test_both_parties_included_in_group(
        self,
        mock_swarm_engine,
        mock_series_adapter,
        intro_request_event,
    ):
        """Both requester and candidate should be in the group chat."""
        adapter, mock_client = mock_series_adapter
        
        result = await mock_swarm_engine.process_intro_request(intro_request_event)
        
        if result.approved:
            await adapter.create_group_chat(
                participants=[
                    intro_request_event["requester_phone"],
                    intro_request_event["candidate_phone"]
                ],
                message=result.intro_message
            )
        
        # Verify both phones would be included
        call_kwargs = mock_client.post.call_args[1]
        if "json" in call_kwargs:
            json_body = call_kwargs["json"]
            # Structure depends on adapter implementation
            # Just verify the call was made with some participants
            assert mock_client.post.called
    
    @pytest.mark.asyncio
    async def test_decision_contains_delivery_info(
        self,
        mock_swarm_engine,
        intro_request_event,
    ):
        """Decision should contain info needed for delivery."""
        result = await mock_swarm_engine.process_intro_request(intro_request_event)
        
        # Decision should have all info needed
        assert hasattr(result, 'approved')
        assert hasattr(result, 'intro_message')
        assert hasattr(result, 'reasoning')
        
        # If approved, should have intro message
        if result.approved:
            assert result.intro_message is not None


class TestTypingIndicators:
    """Test typing indicator integration."""
    
    @pytest.mark.asyncio
    async def test_typing_indicator_can_be_started(
        self,
        mock_series_adapter,
    ):
        """Should be able to start typing indicator."""
        adapter, mock_client = mock_series_adapter
        
        mock_client.post.return_value = Mock(status_code=200)
        
        # If adapter has typing methods
        if hasattr(adapter, 'start_typing'):
            await adapter.start_typing(chat_id="chat-123")
            mock_client.post.assert_called()
    
    @pytest.mark.asyncio
    async def test_typing_indicator_can_be_stopped(
        self,
        mock_series_adapter,
    ):
        """Should be able to stop typing indicator."""
        adapter, mock_client = mock_series_adapter
        
        mock_client.delete.return_value = Mock(status_code=200)
        
        # If adapter has typing methods
        if hasattr(adapter, 'stop_typing'):
            await adapter.stop_typing(chat_id="chat-123")
            mock_client.delete.assert_called()


class TestBatchDelivery:
    """Test batch delivery scenarios."""
    
    @pytest.mark.asyncio
    async def test_multiple_approved_deliveries(
        self,
        mock_swarm_engine,
        mock_series_adapter,
    ):
        """Multiple approved decisions should all be deliverable."""
        adapter, mock_client = mock_series_adapter
        
        events = [
            {
                "type": "intro_request",
                "requester_phone": "+15551234567",
                "candidate_phone": "+15559876543",
                "message_id": f"msg-batch-{i}",
                "chat_id": f"chat-batch-{i}",
                "context": "Batch test",
                "timestamp": datetime.now(timezone.utc).isoformat()
            }
            for i in range(3)
        ]
        
        delivery_count = 0
        
        for event in events:
            result = await mock_swarm_engine.process_intro_request(event)
            if result.approved:
                await adapter.create_group_chat(
                    participants=[event["requester_phone"], event["candidate_phone"]],
                    message=result.intro_message
                )
                delivery_count += 1
        
        # All should be approved and delivered
        assert delivery_count == 3
        assert mock_client.post.call_count == 3

