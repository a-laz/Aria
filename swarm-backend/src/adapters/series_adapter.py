"""
Series iMessage API Adapter

Client for interacting with the Series iMessage Service API.
Handles sending messages, creating group chats, and checking iMessage availability.

API Reference: https://api.series.ai
"""

import logging
from typing import Any
import httpx

import sys
sys.path.insert(0, '/Users/user/series_hackathon/swarm-backend')
from config.settings import settings

logger = logging.getLogger(__name__)


class SeriesAdapter:
    """Async client for the Series iMessage API."""
    
    def __init__(
        self,
        base_url: str | None = None,
        api_key: str | None = None,
        sender_phone: str | None = None
    ):
        """
        Initialize the Series adapter.
        
        Args:
            base_url: API base URL (defaults to settings)
            api_key: API key (defaults to settings)
            sender_phone: Phone number to send messages from (defaults to settings)
        """
        self.base_url = (base_url or settings.SERIES_API_BASE_URL).rstrip('/')
        # Trim whitespace from API key (common .env file issue)
        raw_key = api_key or settings.SERIES_API_KEY
        self.api_key = raw_key.strip() if raw_key else ""
        self.sender_phone = sender_phone or settings.SERIES_SENDER_PHONE
        
        if not self.api_key:
            logger.warning(
                "SERIES_API_KEY is not set! API calls will fail with 401 Unauthorized. "
                "Set SERIES_API_KEY in your .env file."
            )
        else:
            # Log key info for debugging (without exposing the actual key)
            key_preview = f"{self.api_key[:8]}...{self.api_key[-4:]}" if len(self.api_key) > 12 else "***"
            logger.debug(f"Series API key loaded: {key_preview} (length: {len(self.api_key)})")
        
        self._client: httpx.AsyncClient | None = None
    
    async def _get_client(self) -> httpx.AsyncClient:
        """Get or create the HTTP client."""
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(
                base_url=self.base_url,
                headers={   
                    "Authorization": f"Bearer {settings.SERIES_API_KEY}",
                    "Content-Type": "application/json"
                },
                timeout=30.0
            )
        return self._client


    async def close(self):
        """Close the HTTP client."""
        if self._client is not None:
            await self._client.aclose()
            self._client = None
    
    async def __aenter__(self):
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.close()
    
    # ==================== Chat Operations ====================
    
    async def list_chats(self) -> list[dict[str, Any]]:
        """List all chats."""
        client = await self._get_client()
        response = await client.get("/api/chats")
        response.raise_for_status()
        return response.json()
    
    async def get_chat(self, chat_id: str) -> dict[str, Any]:
        """Get a specific chat by ID."""
        client = await self._get_client()
        response = await client.get(f"/api/chats/{chat_id}")
        response.raise_for_status()
        return response.json()
    
    async def create_chat(
        self,
        phone_numbers: list[str],
        message: str,
        send_from: str | None = None,
        display_name: str | None = None
    ) -> dict[str, Any]:
        """
        Create a new chat (DM or group).
        
        Args:
            phone_numbers: List of recipient phone numbers in E.164 format
            message: Initial message to send
            send_from: Sender phone (defaults to self.sender_phone)
            display_name: Optional group name for group chats
        
        Returns:
            Created chat object
        """
        client = await self._get_client()
        
        # Build chat object per Series API spec
        chat_obj: dict[str, Any] = {"phone_numbers": phone_numbers}
        if display_name:
            chat_obj["display_name"] = display_name
        
        payload = {
            "send_from": send_from or self.sender_phone,
            "chat": chat_obj,
            "message": {"text": message}
        }
        
        # ADD THIS - Log the FULL payload
        logger.info(f"🔥 CREATE CHAT PAYLOAD: {payload}")
        logger.info(f"🔥 Phone numbers being sent: {phone_numbers}")
        
        # Log request details for debugging
        auth_header = f"Bearer {self.api_key[:8]}...{self.api_key[-4:]}" if len(self.api_key) > 12 else "Bearer ***"
        logger.debug(f"Making request to {self.base_url}/api/chats with auth: {auth_header}")
        
        response = await client.post("/api/chats", json=payload)
        
        # ADD THIS - Log error response body
        if response.status_code >= 400:
            logger.error(f"🔥 Error {response.status_code}: {response.text}")
        
        if response.status_code == 401:
            # Check response body for more details
            try:
                error_detail = response.json()
                logger.error(
                    f"Series API authentication failed (401). "
                    f"Response: {error_detail}. "
                    f"API key present: {bool(self.api_key)}, "
                    f"Key length: {len(self.api_key) if self.api_key else 0}, "
                    f"Key starts with: {self.api_key[:10] if self.api_key and len(self.api_key) >= 10 else 'N/A'}"
                )
            except:
                logger.error(
                    f"Series API authentication failed (401). "
                    f"Check that SERIES_API_KEY is correct and not expired. "
                    f"API key present: {bool(self.api_key)}, "
                    f"Key length: {len(self.api_key) if self.api_key else 0}"
                )
        
        response.raise_for_status()
        
        logger.info(f"Created chat with participants: {phone_numbers}")
        return response.json()
    
    async def create_group_chat(
        self,
        participants: list[str],
        message: str,
        send_from: str | None = None,
        display_name: str | None = None
    ) -> dict[str, Any]:
        """
        Create a group chat for an introduction.
        
        Args:
            participants: List of phone numbers (requester + candidate) in E.164 format
            message: Introduction message
            send_from: Sender phone
            display_name: Optional group name
        
        Returns:
            Created chat object
        """
        return await self.create_chat(participants, message, send_from, display_name)
    
    async def mark_as_read(self, chat_id: str) -> dict[str, Any]:
        """Mark a chat as read."""
        client = await self._get_client()
        response = await client.put(f"/api/chats/{chat_id}/mark_as_read")
        response.raise_for_status()
        return response.json()
    
    # ==================== Typing Indicators ====================
    
    async def start_typing(self, chat_id: str) -> dict[str, Any]:
        """Start typing indicator in a chat."""
        client = await self._get_client()
        response = await client.post(f"/api/chats/{chat_id}/start_typing")
        response.raise_for_status()
        return response.json()
    
    async def stop_typing(self, chat_id: str) -> dict[str, Any]:
        """Stop typing indicator in a chat."""
        client = await self._get_client()
        response = await client.delete(f"/api/chats/{chat_id}/stop_typing")
        response.raise_for_status()
        return response.json()
    
    # ==================== Message Operations ====================
    
    async def list_messages(self, chat_id: str) -> list[dict[str, Any]]:
        """List messages in a chat."""
        client = await self._get_client()
        response = await client.get(f"/api/chats/{chat_id}/chat_messages")
        response.raise_for_status()
        return response.json()
    
    async def get_message(self, chat_id: str, message_id: str) -> dict[str, Any]:
        """Get a specific message."""
        client = await self._get_client()
        response = await client.get(
            f"/api/chats/{chat_id}/chat_messages/{message_id}"
        )
        response.raise_for_status()
        return response.json()
    
    async def send_message(
        self,
        chat_id: str,
        message: str,
        attachments: list[dict] | None = None
    ) -> dict[str, Any]:
        """
        Send a message to an existing chat.
        
        Args:
            chat_id: Target chat ID
            message: Message text
            attachments: Optional list of attachments with data_base64, filename, mime_type
        
        Returns:
            Created message object
        """
        client = await self._get_client()
        
        payload: dict[str, Any] = {
            "message": {"text": message}
        }
        
        if attachments:
            payload["message"]["attachments"] = attachments
        
        logger.debug(f"Sending message to chat {chat_id}: {payload}")
        
        response = await client.post(
            f"/api/chats/{chat_id}/chat_messages",
            json=payload
        )
        response.raise_for_status()
        
        logger.info(f"Sent message to chat {chat_id}")
        return response.json()
    
    async def edit_message(
        self,
        chat_id: str,
        message_id: str,
        new_text: str
    ) -> dict[str, Any]:
        """Edit an existing message (allowed within 15 minutes of creation)."""
        client = await self._get_client()
        
        response = await client.post(
            f"/api/chats/{chat_id}/chat_messages/{message_id}/edit",
            json={"text": new_text}
        )
        response.raise_for_status()
        return response.json()
    
    async def delete_message(self, chat_id: str, message_id: str) -> dict[str, Any]:
        """Delete a message."""
        client = await self._get_client()
        response = await client.delete(
            f"/api/chats/{chat_id}/chat_messages/{message_id}"
        )
        response.raise_for_status()
        return response.json()
    
    # ==================== Reactions ====================
    
    async def react_to_message(
        self,
        message_id: str,
        reaction_type: str,
        operation: str = "add"
    ) -> dict[str, Any]:
        """
        Add or remove a reaction to a message.
        
        Args:
            message_id: Target message ID
            reaction_type: Type of reaction (e.g., "love", "like", "laugh")
            operation: "add" or "remove"
        """
        client = await self._get_client()
        
        response = await client.post(
            f"/api/chat_messages/{message_id}/reactions",
            json={"type": reaction_type, "operation": operation}
        )
        response.raise_for_status()
        return response.json()
    
    # ==================== Chat Discovery ====================
    
    async def find_chat(
        self,
        phone_number: str | None = None,
        phone_numbers: list[str] | None = None
    ) -> dict[str, Any] | None:
        """
        Find an existing chat by phone number(s).
        
        Args:
            phone_number: Primary phone number to search for
            phone_numbers: Additional phone numbers to match
        
        Returns:
            Chat object if found, None otherwise
        """
        client = await self._get_client()
        
        params = {}
        if phone_number:
            params["phone_number"] = phone_number
        if phone_numbers:
            params["phone_numbers[]"] = phone_numbers
        
        try:
            response = await client.get("/api/chats/find", params=params)
            response.raise_for_status()
            return response.json()
        except httpx.HTTPStatusError as e:
            if e.response.status_code == 404:
                return None
            logger.warning(f"Find chat failed: {e}")
            raise
    
    # ==================== iMessage Availability ====================
    
    async def check_imessage_availability(self, phone: str) -> bool:
        """
        Check if a phone number has iMessage.
        
        Args:
            phone: Phone number to check (E.164 format)
        
        Returns:
            True if iMessage is available, False otherwise
        """
        client = await self._get_client()
        
        try:
            response = await client.post(
                "/api/i_message_availability/check",
                json={"phone_number": phone}
            )
            response.raise_for_status()
            result = response.json()
            return result.get("available", False)
        except httpx.HTTPStatusError as e:
            logger.warning(f"iMessage check failed for {phone}: {e}")
            return False


# Singleton instance for convenience
_adapter: SeriesAdapter | None = None


def get_series_adapter() -> SeriesAdapter:
    """Get or create the global Series adapter instance."""
    global _adapter
    if _adapter is None:
        _adapter = SeriesAdapter(
            sender_phone=settings.SERIES_SENDER_PHONE
        )
    return _adapter


async def close_series_adapter() -> None:
    """Close the global Series adapter instance."""
    global _adapter
    if _adapter is not None:
        await _adapter.close()
        _adapter = None

