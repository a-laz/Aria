"""
Match Request Consumer Module

Handles match request events from Kafka:
1. Consumes match_request events
2. Finds matching profiles using ProfileStore
3. Publishes match_found events
4. Handles match_found events by sending iMessage to requester

Uses aiokafka (async) to mirror the Series consumer approach.
"""

import json
import logging
import asyncio
import ssl
from typing import Any

from aiokafka import AIOKafkaConsumer
from aiokafka.errors import KafkaError

import sys
sys.path.insert(0, '/Users/user/series_hackathon/swarm-backend')
from config.settings import settings
from src.events.kafka_producer import publish_match_found
from src.models.events import EventType, MatchRequestEvent, MatchFoundEvent
from src.store.profile_store import ProfileStore
from src.adapters.series_adapter import SeriesAdapter, get_series_adapter

logger = logging.getLogger(__name__)

# In-memory store for pending match requests (for YES responses)
# In production, this should be a proper database
_pending_match_requests: dict[str, dict[str, Any]] = {}


def handle_match_request(event_data: dict[str, Any]) -> None:
    """
    Handle a match_request event.
    
    Finds matching profiles and publishes match_found event.
    
    Args:
        event_data: Raw match request event dictionary
    """
    try:
        event = MatchRequestEvent(**event_data)
        logger.info(
            f"Processing match request: requester={event.requester_phone}, "
            f"criteria={event.match_criteria}"
        )
        
        # Initialize ProfileStore
        profile_store = ProfileStore(settings)
        
        # Find matches
        matches = profile_store.find_matches(
            match_criteria=event.match_criteria,
            requester_phone=event.requester_phone,
            limit=1  # Get best match
        )
        
        if not matches:
            logger.warning(f"No matches found for criteria: {event.match_criteria}")
            # Publish match_found with empty match
            publish_match_found(
                match_request_id=event.event_id,
                requester_phone=event.requester_phone,
                matched_profile={},
                match_score=0.0,
                challenge_ready=False
            )
            return
        
        # Get best match
        matched_profile, match_score = matches[0]
        
        logger.info(
            f"Found match: {matched_profile.name} ({matched_profile.phone}) "
            f"with score {match_score:.1f}"
        )
        
        # Store pending match request for YES response handling
        _pending_match_requests[event.event_id] = {
            "requester_phone": event.requester_phone,
            "chat_id": event.chat_id,
            "match_criteria": event.match_criteria,
            "matched_profile": matched_profile.to_store_dict(),
            "match_score": match_score
        }
        
        # Publish match_found event
        success = publish_match_found(
            match_request_id=event.event_id,
            requester_phone=event.requester_phone,
            matched_profile=matched_profile.to_store_dict(),
            match_score=match_score,
            challenge_ready=True
        )
        
        if success:
            logger.info(f"Match found event published: {event.event_id}")
        else:
            logger.error(f"Failed to publish match found event: {event.event_id}")
            
    except Exception as e:
        logger.error(f"Error handling match request: {e}", exc_info=True)


async def handle_match_found(event_data: dict[str, Any]) -> None:
    """
    Handle a match_found event.
    
    Sends iMessage to requester asking if they want to start challenge.
    
    Args:
        event_data: Raw match found event dictionary
    """
    try:
        event = MatchFoundEvent(**event_data)
        
        if not event.challenge_ready or not event.matched_profile:
            logger.info(f"Match found but not ready for challenge: {event.match_request_id}")
            return
        
        matched_name = event.matched_profile.get("name", "Someone")
        matched_role = event.matched_profile.get("bio", "").split("@")[0].strip() if event.matched_profile.get("bio") else ""
        matched_company = ""
        
        # Try to extract company from bio
        bio = event.matched_profile.get("bio", "")
        if "@" in bio:
            parts = bio.split("@")
            if len(parts) > 1:
                matched_company = parts[1].strip()
        
        # Build message
        message = (
            f"Found a match! {matched_name}"
        )
        if matched_role:
            message += f" - {matched_role}"
        if matched_company:
            message += f" @ {matched_company}"
        
        message += "\n\nWould you like to start a collaboration challenge? Reply YES to begin."
        
        # Get Series adapter
        adapter = get_series_adapter()
        
        # Find existing chat with requester
        chat = await adapter.find_chat(phone_number=event.requester_phone)
        
        if chat:
            # Try different possible field names for chat ID
            chat_id = chat.get("id") or chat.get("chat_id") or chat.get("chatId")
            logger.info(f"Found existing chat: chat_id={chat_id}, chat={chat}")
            
            if chat_id:
                # Send message to existing chat
                await adapter.send_message(
                    chat_id=chat_id,
                    message=message
                )
                logger.info(f"Sent match found message to {event.requester_phone} via chat {chat_id}")
                return
            else:
                logger.warning(f"Chat found but no ID extracted. Chat object: {chat}")
        
        # If no chat found or no ID, create a new chat (which sends the message)
        logger.info(f"Creating new chat with {event.requester_phone}")
        try:
            chat = await adapter.create_chat(
                phone_numbers=[event.requester_phone],
                message=message,
                send_from=adapter.sender_phone
            )
            logger.info(f"Created chat and sent message to {event.requester_phone}. Chat: {chat}")
        except Exception as e:
            logger.error(f"Failed to create chat: {e}", exc_info=True)
            raise
        
    except Exception as e:
        logger.error(f"Error handling match found: {e}", exc_info=True)


def get_pending_match_request(match_request_id: str) -> dict[str, Any] | None:
    """
    Get a pending match request by ID.
    
    Args:
        match_request_id: ID of the match request
        
    Returns:
        Pending match request data or None
    """
    return _pending_match_requests.get(match_request_id)


def clear_pending_match_request(match_request_id: str) -> None:
    """
    Clear a pending match request.
    
    Args:
        match_request_id: ID of the match request to clear
    """
    _pending_match_requests.pop(match_request_id, None)


class MatchKafkaConsumer:
    """
    Async Kafka consumer for match request events (mirrors SeriesKafkaConsumer).
    
    Uses aiokafka to consume from Series Kafka (cloud) for match_request/match_found events.
    """
    
    def __init__(self):
        """Initialize the match consumer (uses same topic as Series consumer)."""
        self.topic = settings.SERIES_KAFKA_TOPIC
        # Use a separate consumer group so match worker gets its own copy of all messages
        # This allows both main worker and match worker to process messages independently
        base_group = settings.SERIES_KAFKA_CONSUMER_GROUP
        self.consumer_group = f"{base_group}-match"
        # Use +13477919004 as the sender phone (your phone number)
        self.sender_phone = "+13477919004"
        self._consumer: AIOKafkaConsumer | None = None
        self._running = False
        self._stop_event: asyncio.Event | None = None
    
    def _get_kafka_config(self) -> dict[str, Any]:
        """Get Kafka configuration (mirrors SeriesKafkaConsumer._get_kafka_config)."""
        config = {
            "bootstrap_servers": settings.SERIES_KAFKA_BOOTSTRAP_SERVERS,
            "group_id": self.consumer_group,
            "auto_offset_reset": "latest",  # Only get new messages
            "enable_auto_commit": True,
        }
        
        # Add SASL/SSL config for Confluent Cloud (same as Series consumer)
        if settings.KAFKA_SECURITY_PROTOCOL:
            config["security_protocol"] = settings.KAFKA_SECURITY_PROTOCOL
            config["sasl_mechanism"] = settings.KAFKA_SASL_MECHANISM
            config["sasl_plain_username"] = settings.KAFKA_SASL_USERNAME
            config["sasl_plain_password"] = settings.KAFKA_SASL_PASSWORD
            
            # aiokafka requires explicit SSL context for SASL_SSL
            if "SSL" in settings.KAFKA_SECURITY_PROTOCOL:
                config["ssl_context"] = ssl.create_default_context()
        
        # Add client ID for Series (same as Series consumer)
        if settings.SERIES_KAFKA_CLIENT_ID:
            config["client_id"] = settings.SERIES_KAFKA_CLIENT_ID
        
        return config
    
    async def _create_consumer(self) -> AIOKafkaConsumer:
        """Create and configure the async Kafka consumer (mirrors SeriesKafkaConsumer)."""
        config = self._get_kafka_config()
        
        consumer = AIOKafkaConsumer(
            self.topic,
            **config,
            value_deserializer=lambda m: json.loads(m.decode('utf-8')),
        )
        
        logger.info(
            f"Match Kafka consumer created: topic={self.topic}, "
            f"group={self.consumer_group}, "
            f"servers={settings.SERIES_KAFKA_BOOTSTRAP_SERVERS}, "
            f"filtering for sender_phone={self.sender_phone}"
        )
        
        return consumer
    
    def _should_process_event(self, raw_event: dict[str, Any]) -> bool:
        """
        Check if this event is from our sender phone.
        
        Only processes messages where from_phone matches SERIES_SENDER_PHONE.
        
        Args:
            raw_event: Raw event from Kafka
            
        Returns:
            True if we should process this event, False otherwise
        """
        # Check if it's a Series event (has event_type field)
        if "event_type" in raw_event:
            # Series event format
            if raw_event.get("event_type") == "message.received":
                data = raw_event.get("data", {})
                from_phone = data.get("from_phone", "")
                message_text = data.get("text", "")
                
                logger.info(
                    f"Checking Series message: from_phone={from_phone}, "
                    f"sender_phone={self.sender_phone}, "
                    f"text={message_text[:50]}..."
                )
                
                # Only process messages FROM our sender phone
                if from_phone == self.sender_phone:
                    logger.info(f"✓ Message PASSED filter: from_phone={from_phone} matches sender={self.sender_phone}")
                    return True
                else:
                    logger.info(f"✗ FILTERED OUT: from_phone={from_phone} != sender={self.sender_phone}")
                    return False
            else:
                # Other Series event types (typing indicators, etc.) - skip
                logger.debug(f"Skipping non-message event: {raw_event.get('event_type')}")
                return False
        else:
            # Internal event (match_request, match_found) - process all
            logger.info(f"Processing internal event: type={raw_event.get('type', 'unknown')}")
            return True
    
    async def _route_event(self, event_data: dict[str, Any]) -> None:
        """
        Route an event to the appropriate handler.
        
        Handles both Series events (message.received) and internal events (match_request, match_found).
        
        Args:
            event_data: Raw event dictionary from Kafka
        """
        # Check if it's a Series event
        if "event_type" in event_data:
            # Series event - check if it's a message from our phone
            if event_data.get("event_type") == "message.received":
                data = event_data.get("data", {})
                from_phone = data.get("from_phone", "")
                message_text = data.get("text", "")
                
                # Only process if from our sender phone
                if from_phone == self.sender_phone:
                    # Check for YES response to challenge prompt first
                    message_upper = message_text.strip().upper()
                    if message_upper in ["YES", "Y", "OK", "SURE", "LET'S DO IT", "START", "LET'S GO"]:
                        logger.info(f"Potential YES response detected from {from_phone}")
                        
                        # Find most recent pending match request for this requester
                        pending_request = None
                        for req_id, req_data in _pending_match_requests.items():
                            if req_data.get("requester_phone") == from_phone:
                                pending_request = (req_id, req_data)
                                break
                        
                        if pending_request:
                            req_id, req_data = pending_request
                            logger.info(f"Found pending match request: {req_id} for YES response")
                            
                            try:
                                # Create challenge session
                                from src.api.aria_api import create_challenge_session, CreateChallengeSessionRequest
                                
                                request = CreateChallengeSessionRequest(
                                    requester_phone=from_phone,
                                    matched_profile=req_data["matched_profile"],
                                    context=f"Match request: {req_data.get('match_criteria', 'unknown')}"
                                )
                                
                                session_data = await create_challenge_session(request)
                                session_id = session_data["session_id"]
                                challenge_url = session_data["frontend_url"]
                                
                                # Send challenge link via iMessage
                                from src.adapters.series_adapter import SeriesAdapter
                                adapter = SeriesAdapter()
                                
                                chat_id = data.get("chat_id")
                                if not chat_id:
                                    # Try to find or create chat
                                    chat = await adapter.find_chat(phone_number=from_phone)
                                    if chat and chat.get("id"):
                                        chat_id = chat["id"]
                                    else:
                                        # Create new chat
                                        chat = await adapter.create_chat(phone_numbers=[from_phone])
                                        if chat and chat.get("id"):
                                            chat_id = chat["id"]
                                
                                if chat_id:
                                    message = (
                                        f"Great! Here's your collaboration challenge:\n\n"
                                        f"{challenge_url}\n\n"
                                        f"Click the link to start!"
                                    )
                                    await adapter.send_message(chat_id=chat_id, message=message)
                                    logger.info(f"✅ Sent challenge link to {from_phone}: {challenge_url}")
                                    
                                    # Clear pending request
                                    clear_pending_match_request(req_id)
                                else:
                                    logger.error(f"Could not find or create chat for {from_phone}")
                            except Exception as e:
                                logger.error(f"Error handling YES response: {e}", exc_info=True)
                        else:
                            logger.debug(f"YES response from {from_phone} but no pending match request found")
                        return  # Don't check for match request if it's a YES response
                    
                    # Detect match request in the message
                    from src.adapters.intro_detector import detect_match_request
                    match_result = await detect_match_request(
                        message_text,
                        use_openai_fallback=True
                    )
                    
                    if match_result.is_match_request:
                        logger.info(f"Match request detected in message from {from_phone}: {match_result.match_criteria}")
                        # Create match_request event and handle it
                        match_request_event = {
                            "type": "match_request",
                            "requester_phone": from_phone,
                            "match_criteria": match_result.match_criteria or "",
                            "message_id": data.get("id", ""),
                            "chat_id": data.get("chat_id", ""),
                            "context": match_result.context,
                            "timestamp": event_data.get("created_at"),
                            "event_id": event_data.get("event_id", "")
                        }
                        try:
                            handle_match_request(match_request_event)
                        except Exception as e:
                            logger.error(f"Error handling match request: {e}", exc_info=True)
                    else:
                        logger.debug(f"Message from {from_phone} is not a match request: {message_text[:50]}")
            # Other Series event types - ignore
            return
        
        # Internal event (match_request, match_found)
        event_type_str = event_data.get("type")
        
        if not event_type_str:
            logger.debug(f"Received event without type field (may be Series event): {event_data.get('event_type', 'unknown')}")
            return
        
        try:
            event_type = EventType(event_type_str)
        except ValueError:
            logger.warning(f"Unknown event type: {event_type_str}")
            return
        
        # Route to appropriate handler
        if event_type == EventType.MATCH_REQUEST:
            try:
                handle_match_request(event_data)
            except Exception as e:
                logger.error(f"Error handling match request: {e}", exc_info=True)
        elif event_type == EventType.MATCH_FOUND:
            try:
                await handle_match_found(event_data)
            except Exception as e:
                logger.error(f"Error handling match found: {e}", exc_info=True)
        else:
            logger.debug(f"No handler for event type: {event_type.value}")
    
    async def start(self) -> None:
        """
        Start consuming match events asynchronously (mirrors SeriesKafkaConsumer.start).
        
        This method runs until stop() is called.
        """
        if self._running:
            logger.warning("Match consumer is already running")
            return
        
        self._running = True
        self._stop_event = asyncio.Event()
        self._consumer = await self._create_consumer()
        
        logger.info(f"Starting async match Kafka consumer for topic: {self.topic}")
        
        try:
            await self._consumer.start()
            logger.info("Match consumer started, waiting for messages...")
            
            # Log initial assignment
            assignment = self._consumer.assignment()
            if assignment:
                logger.info(f"Consumer assignment: {assignment}")
                
                # Get current committed offsets and end offsets
                assignment_list = list(assignment)
                
                # Get end offsets for all partitions
                end_offsets = await self._consumer.end_offsets(assignment_list)
                
                # Get committed offsets (where consumer group last left off)
                committed_offsets = {}
                for tp in assignment_list:
                    committed = await self._consumer.committed(tp)
                    committed_offsets[tp] = committed
                
                # Log offset information
                for tp in assignment_list:
                    end_offset = end_offsets.get(tp, 0)
                    committed_offset = committed_offsets.get(tp)
                    logger.info(
                        f"Partition {tp.partition}: end_offset={end_offset}, "
                        f"committed_offset={committed_offset}"
                    )
                
                # Seek to end to get new messages (this positions us at the latest messages)
                await self._consumer.seek_to_end()
                logger.info(f"Seeked to end of {len(assignment_list)} partition(s) - will receive new messages")
                
                # Log current position after seeking
                for tp in assignment_list:
                    position = await self._consumer.position(tp)
                    logger.info(f"   Partition {tp.partition}: current position={position}, end_offset={end_offsets.get(tp, 0)}")
                
                # Small delay to ensure seek takes effect
                await asyncio.sleep(0.5)
                logger.info("Seek completed, ready to receive new messages...")
            else:
                logger.warning("No partitions assigned to consumer!")
            
            # Main consumption loop (mirrors Series consumer)
            poll_count = 0
            last_heartbeat = asyncio.get_event_loop().time()
            
            logger.info("✅ Consumer ready! Waiting for new messages...")
            logger.info(f"   Listening for messages from: {self.sender_phone}")
            logger.info("   Send a message from your phone to test!")
            
            while self._running and not self._stop_event.is_set():
                try:
                    # Get one message with timeout
                    msg = await asyncio.wait_for(
                        self._consumer.getone(),
                        timeout=5.0
                    )
                    
                    logger.info(
                        f"📨 Received event: topic={msg.topic}, "
                        f"partition={msg.partition}, "
                        f"offset={msg.offset}"
                    )
                    
                    # Log raw message value for debugging
                    try:
                        raw_value = msg.value
                        logger.info(f"   Raw event keys: {list(raw_value.keys()) if isinstance(raw_value, dict) else type(raw_value)}")
                        if isinstance(raw_value, dict):
                            if "event_type" in raw_value:
                                logger.info(f"   Event type: {raw_value.get('event_type')}")
                                if raw_value.get("event_type") == "message.received":
                                    data = raw_value.get("data", {})
                                    from_phone = data.get("from_phone", "MISSING")
                                    logger.info(f"   Message from_phone: {from_phone}")
                                    logger.info(f"   Message text: {data.get('text', '')[:100]}")
                    except Exception as e:
                        logger.warning(f"   Could not parse message value: {e}")
                    
                    # Reset heartbeat timer when we get a message
                    last_heartbeat = asyncio.get_event_loop().time()
                    
                    # Filter events to only process messages from our sender phone
                    # Check if we should process this event
                    should_process = self._should_process_event(msg.value)
                    if not should_process:
                        logger.info(f"⏭️  Event filtered out (not from sender phone {self.sender_phone})")
                        logger.info(f"   Event details: partition={msg.partition}, offset={msg.offset}")
                        continue
                    
                    logger.info(f"✅ Event passed filter, routing...")
                    
                    try:
                        await self._route_event(msg.value)
                    except Exception as e:
                        logger.error(f"Error processing message: {e}", exc_info=True)
                    
                    poll_count += 1
                    if poll_count % 100 == 0:
                        logger.debug(f"Processed {poll_count} messages")
                        
                except asyncio.TimeoutError:
                    # No message received, continue
                    if self._running and not self._stop_event.is_set():
                        # Log heartbeat every 30 seconds
                        current_time = asyncio.get_event_loop().time()
                        if current_time - last_heartbeat > 30:
                            logger.info("💓 Consumer heartbeat - still waiting for messages...")
                            logger.info(f"   (Listening for messages from: {self.sender_phone})")
                            last_heartbeat = current_time
                        continue
                    else:
                        break
                except Exception as e:
                    logger.error(f"Error getting message: {e}", exc_info=True)
                    await asyncio.sleep(1)
                    
        except KafkaError as e:
            logger.error(f"Kafka error: {e}", exc_info=True)
            raise
        except Exception as e:
            logger.error(f"Error in consumer loop: {e}", exc_info=True)
        finally:
            await self._cleanup()
    
    def stop(self) -> None:
        """Signal the consumer to stop."""
        logger.info("Stopping match Kafka consumer...")
        self._running = False
        if self._stop_event:
            self._stop_event.set()
    
    async def _cleanup(self) -> None:
        """Clean up resources."""
        if self._consumer:
            try:
                await self._consumer.stop()
                logger.info("Match Kafka consumer closed")
            except Exception as e:
                logger.error(f"Error closing match consumer: {e}")
            finally:
                self._consumer = None
        
        self._running = False
    
    @property
    def is_running(self) -> bool:
        """Check if the consumer is currently running."""
        return self._running


def create_match_consumer() -> MatchKafkaConsumer:
    """
    Create a MatchKafkaConsumer configured for match request handling.
    
    Uses the same Series Kafka configuration as the main worker.
    
    Returns:
        Configured MatchKafkaConsumer instance
    """
    return MatchKafkaConsumer()

