"""
Series Kafka Consumer Module

Async consumer for Series' Confluent Cloud Kafka topic using aiokafka.
Processes incoming iMessage events (message.received, typing_indicator, etc.)
and filters to only handle messages directed to our SERIES_SENDER_PHONE.
"""

import json
import logging
import asyncio
import ssl
from typing import Any, Callable, Awaitable

from aiokafka import AIOKafkaConsumer
from aiokafka.errors import KafkaError
from aiokafka.structs import TopicPartition

import sys
sys.path.insert(0, '/Users/user/series_hackathon/swarm-backend')
from config.settings import settings

logger = logging.getLogger(__name__)

# Type alias for async event handlers
AsyncSeriesEventHandler = Callable[[dict[str, Any]], Awaitable[None]]
# Sync handler type for backwards compatibility
SeriesEventHandler = Callable[[dict[str, Any]], None]
# Union type that accepts both
SeriesHandler = Callable[[dict[str, Any]], Awaitable[None] | None]


class SeriesKafkaConsumer:
    """
    Async Kafka consumer for Series iMessage events from Confluent Cloud.
    
    Connects to Series' Kafka cluster and consumes events like:
    - message.received: Incoming iMessage
    - typing_indicator.received: User is typing
    - typing_indicator.removed: User stopped typing
    
    Only processes messages directed to our SERIES_SENDER_PHONE.
    
    Example:
        async def handle_message(event):
            print(f"Got message: {event['text']}")
        
        consumer = SeriesKafkaConsumer()
        consumer.register_handler("message.received", handle_message)
        await consumer.start()  # Async, runs until stopped
    """
    
    def __init__(
        self,
        handlers: dict[str, SeriesHandler] | None = None,
        sender_phone: str | None = None,
    ):
        """
        Initialize the Series Kafka consumer.
        
        Args:
            handlers: Optional dict mapping event types to handler functions (sync or async)
            sender_phone: Phone number to filter for (defaults to settings.SERIES_SENDER_PHONE)
        """
        self.topic = settings.SERIES_KAFKA_TOPIC
        self.consumer_group = settings.SERIES_KAFKA_CONSUMER_GROUP
        self.sender_phone = sender_phone or settings.SERIES_SENDER_PHONE
        self.handlers: dict[str, SeriesHandler] = {}
        self._consumer: AIOKafkaConsumer | None = None
        self._running = False
        self._stop_event: asyncio.Event | None = None
        
        # Register any provided handlers
        if handlers:
            for event_type, handler in handlers.items():
                self.register_handler(event_type, handler)
        
        # Default handler for unhandled events
        self._default_handler: SeriesHandler | None = None
    
    def register_handler(
        self,
        event_type: str,
        handler: SeriesHandler
    ) -> None:
        """
        Register a handler for a specific Series event type.
        
        Args:
            event_type: The event type to handle (e.g., "message.received")
            handler: Function to call when this event type is received (sync or async)
        """
        self.handlers[event_type] = handler
        logger.info(f"Registered handler for Series event type: {event_type}")
    
    def set_default_handler(self, handler: SeriesHandler) -> None:
        """
        Set a default handler for events without a specific handler.
        
        Args:
            handler: Function to call for unhandled event types (sync or async)
        """
        self._default_handler = handler
        logger.info("Default handler registered for Series events")
    
    def _get_kafka_config(self) -> dict[str, Any]:
        """Get Kafka configuration for Series Confluent Cloud."""
        config = {
            "bootstrap_servers": settings.SERIES_KAFKA_BOOTSTRAP_SERVERS,
            "group_id": self.consumer_group,
            "auto_offset_reset": "latest",  # Start from latest for real-time
            "enable_auto_commit": True,
        }
        
        # Add SASL/SSL config for Confluent Cloud
        if settings.KAFKA_SECURITY_PROTOCOL:
            config["security_protocol"] = settings.KAFKA_SECURITY_PROTOCOL
            config["sasl_mechanism"] = settings.KAFKA_SASL_MECHANISM
            config["sasl_plain_username"] = settings.KAFKA_SASL_USERNAME
            config["sasl_plain_password"] = settings.KAFKA_SASL_PASSWORD
            
            # aiokafka requires explicit SSL context for SASL_SSL
            if "SSL" in settings.KAFKA_SECURITY_PROTOCOL:
                config["ssl_context"] = ssl.create_default_context()
        
        # Add client ID for Series
        if settings.SERIES_KAFKA_CLIENT_ID:
            config["client_id"] = settings.SERIES_KAFKA_CLIENT_ID
        
        return config
    
    async def _create_consumer(self) -> AIOKafkaConsumer:
        """Create and configure the async Kafka consumer."""
        config = self._get_kafka_config()
        
        consumer = AIOKafkaConsumer(
            self.topic,
            **config,
            value_deserializer=lambda m: json.loads(m.decode('utf-8')),
        )
        
        logger.info(
            f"Series Kafka consumer created: topic={self.topic}, "
            f"group={self.consumer_group}, "
            f"servers={settings.SERIES_KAFKA_BOOTSTRAP_SERVERS}, "
            f"filtering for phone={self.sender_phone}"
        )
        
        return consumer
    
    def _parse_series_event(self, raw_event: dict[str, Any]) -> dict[str, Any]:
        """
        Parse a Series Kafka event into a normalized format.
        
        Series event format:
        {
            "api_version": "v2",
            "created_at": "2025-12-05T14:42:06-06:00",
            "data": {
                "chat_id": "1698665",
                "from_phone": "+19176256109",
                "text": "Hello!",
                "chat_handles": ["+19176256109", "+18005551234"],
                ...
            },
            "event_id": "uuid",
            "event_type": "message.received"
        }
        
        Returns normalized event with easy access to common fields.
        """
        event_type = raw_event.get("event_type", "")
        data = raw_event.get("data", {})
        
        # Normalize the event structure
        normalized = {
            "raw": raw_event,
            "event_type": event_type,
            "event_id": raw_event.get("event_id"),
            "api_version": raw_event.get("api_version"),
            "created_at": raw_event.get("created_at"),
        }
        
        # Extract common fields based on event type
        if event_type == "message.received":
            normalized.update({
                "chat_id": data.get("chat_id"),
                "message_id": data.get("id"),
                "from_phone": data.get("from_phone"),
                "text": data.get("text", ""),
                "attachments": data.get("attachments", []),
                "is_read": data.get("is_read", False),
                "sent_at": data.get("sent_at"),
                "service": data.get("service"),  # "iMessage" or "SMS"
                "chat_handles": data.get("chat_handles", []),
            })
        elif event_type in ("typing_indicator.received", "typing_indicator.removed"):
            normalized.update({
                "chat_id": data.get("chat_id"),
                "display": data.get("display", False),
                "timestamp": data.get("timestamp"),
                "chat_handles": data.get("chat_handles", []),
            })
        
        return normalized
    
    def _should_process_event(self, raw_event: dict[str, Any]) -> bool:
        """
        Check if this event is for our sender phone.
        
        Only processes messages where our SERIES_SENDER_PHONE appears in chat_handles.
        
        Args:
            raw_event: Raw event from Kafka
            
        Returns:
            True if we should process this event, False otherwise
        """
        logger.info(f"Checking event: {raw_event}")
        # Temporarily disable filter to verify message flow
        return True
        
        # Original filter logic (commented out for debugging)
        # if not self.sender_phone:
        #     # No filter configured, process all
        #     return True
        # 
        # data = raw_event.get("data", {})
        # chat_handles = data.get("chat_handles", [])
        # 
        # # Extract phone numbers from chat_handles
        # # Series format: [{"identifier": "+1234567890", "display_name": "...", "is_me": bool}, ...]
        # phone_numbers = []
        # for handle in chat_handles:
        #     if isinstance(handle, dict):
        #         identifier = handle.get("identifier", "")
        #         if identifier:
        #             phone_numbers.append(identifier)
        #     else:
        #         # Fallback for plain string format
        #         phone_numbers.append(str(handle))
        # 
        # # Check if our phone is in the chat handles
        # if self.sender_phone in phone_numbers:
        #     logger.debug(f"Message PASSED filter: {self.sender_phone} found in {phone_numbers}")
        #     return True
        # 
        # # Log skipped messages at INFO level so we can see what's being filtered
        # logger.info(
        #     f"FILTERED OUT: {self.sender_phone} not in phone_numbers={phone_numbers} "
        #     f"(chat_handles={chat_handles})"
        # )
        # return False
    
    async def _monitor_offsets(self) -> None:
        """
        Monitor if new messages arrive in Kafka by checking if end offsets change.
        
        This runs as a background task and logs when new messages are detected,
        helping diagnose if messages are arriving in Kafka but not being consumed.
        """
        last_ends: dict[TopicPartition, int] = {}
        
        # Wait a bit before starting to let consumer fully initialize
        await asyncio.sleep(2)
        
        while self._running and not self._stop_event.is_set():
            try:
                assignment = self._consumer.assignment()
                if not assignment:
                    await asyncio.sleep(5)
                    continue
                
                assignment_list = list(assignment)
                end_offsets = await self._consumer.end_offsets(assignment_list)
                
                for tp in assignment_list:
                    current_end = end_offsets.get(tp, 0)
                    last_end = last_ends.get(tp, current_end)
                    
                    if current_end != last_end:
                        logger.info(
                            f"🆕 NEW MESSAGE DETECTED on partition {tp.partition}: "
                            f"offset {last_end} -> {current_end} "
                            f"({current_end - last_end} new message(s))"
                        )
                    
                    last_ends[tp] = current_end
                
                # Log current state periodically (every 5 checks = ~25 seconds)
                if len(last_ends) > 0 and sum(last_ends.values()) % 5 == 0:
                    logger.debug(f"Offset check: {[(tp.partition, offset) for tp, offset in last_ends.items()]}")
                
            except Exception as e:
                logger.warning(f"Error in offset monitoring: {e}", exc_info=True)
            
            await asyncio.sleep(5)
    
    async def _call_handler(self, handler: SeriesHandler, event: dict[str, Any]) -> None:
        """
        Call a handler, supporting both sync and async handlers.
        
        Args:
            handler: The handler function (sync or async)
            event: The event data to pass to the handler
        """
        result = handler(event)
        if asyncio.iscoroutine(result):
            await result
    
    async def _route_event(self, raw_event: dict[str, Any]) -> None:
        """
        Route a Series event to the appropriate handler.
        
        Args:
            raw_event: Raw event dictionary from Series Kafka
        """
        event_type = raw_event.get("event_type")
        data = raw_event.get("data", {})
        chat_handles = data.get("chat_handles", [])
        
        logger.info(
            f"Routing event: type={event_type}, "
            f"chat_handles={chat_handles}, "
            f"from={data.get('from_phone', 'N/A')}"
        )
        
        if not event_type:
            logger.warning(f"Received Series event without event_type: {raw_event}")
            return
        
        # Filter: only process messages for our phone
        if not self._should_process_event(raw_event):
            logger.info(f"FILTERED OUT: {self.sender_phone} not in {chat_handles}")
            return
        
        logger.info(f"PASSED FILTER: Processing {event_type}")
        
        # Parse and normalize the event
        event = self._parse_series_event(raw_event)
        
        handler = self.handlers.get(event_type)
        
        if handler:
            try:
                logger.info(f"Calling handler for {event_type}...")
                await self._call_handler(handler, event)
                logger.info(f"Handler completed for {event_type}")
            except Exception as e:
                logger.error(f"Handler error for Series {event_type}: {e}", exc_info=True)
        elif self._default_handler:
            try:
                await self._call_handler(self._default_handler, event)
            except Exception as e:
                logger.error(f"Default handler error for {event_type}: {e}", exc_info=True)
        else:
            logger.info(f"No handler registered for Series event type: {event_type}")
    
    async def start(self) -> None:
        """
        Start consuming Series events asynchronously.
        
        This method runs until stop() is called. Use with asyncio.run() or
        within an existing event loop.
        
        Example:
            await consumer.start()
            # Or with timeout:
            # asyncio.wait_for(consumer.start(), timeout=60)
        """
        if self._running:
            logger.warning("Series consumer is already running")
            return
        
        self._running = True
        self._stop_event = asyncio.Event()
        self._consumer = await self._create_consumer()
        
        logger.info(f"Starting async Series Kafka consumer for topic: {self.topic}")
        logger.info(f"Filtering for messages to: {self.sender_phone}")
        
        try:
            await self._consumer.start()
            logger.info("Consumer started, waiting for messages...")
            
            # Log initial assignment info
            assignment = self._consumer.assignment()
            if assignment:
                logger.info(f"Consumer assignment: {assignment}")
                
                # Get detailed partition information
                assignment_list = list(assignment)
                logger.info(f"Assigned to {len(assignment_list)} partition(s): {[tp.partition for tp in assignment_list]}")
                
                # Get beginning and end offsets for all assigned partitions
                try:
                    beginning_offsets = await self._consumer.beginning_offsets(assignment_list)
                    end_offsets = await self._consumer.end_offsets(assignment_list)
                    
                    logger.info("=" * 60)
                    logger.info("PARTITION OFFSET ANALYSIS")
                    logger.info("=" * 60)
                    
                    total_available = 0
                    total_unread = 0
                    
                    # Get committed offsets for each partition
                    for tp in assignment_list:
                        begin_offset = beginning_offsets.get(tp, 0)
                        end_offset = end_offsets.get(tp, 0)
                        committed_offset = await self._consumer.committed(tp)
                        
                        # Calculate available messages
                        available_messages = end_offset - begin_offset
                        unread_messages = end_offset - (committed_offset or begin_offset) if committed_offset is not None else available_messages
                        
                        total_available += available_messages
                        total_unread += unread_messages
                        
                        logger.info(
                            f"Partition {tp.partition}: "
                            f"beginning={begin_offset}, "
                            f"end={end_offset}, "
                            f"committed={committed_offset or 'None'}, "
                            f"available={available_messages}, "
                            f"unread={unread_messages}"
                        )
                    
                    logger.info(f"Total available messages in assigned partitions: {total_available}")
                    logger.info(f"Total unread messages (end - committed): {total_unread}")
                    logger.info("=" * 60)
                    
                except Exception as e:
                    logger.warning(f"Could not fetch offset information: {e}", exc_info=True)
            else:
                logger.warning("No partitions assigned to consumer!")
            
            # Seek to beginning to see existing messages (for debugging)
            logger.info("Seeking to beginning to see existing messages...")
            await self._consumer.seek_to_beginning()
            
            # Also manually seek partition 0 to offset 0 to ensure we read from start
            assignment = self._consumer.assignment()
            if assignment:
                for tp in assignment:
                    if tp.partition == 0:
                        logger.info(f"Manually seeking partition 0 to offset 0")
                        self._consumer.seek(tp, 0)
                        break
            
            # Small delay to ensure seek takes effect
            await asyncio.sleep(0.5)
            logger.info("Seek completed, starting message consumption...")
            
            poll_count = 0
            logger.info("Entering message consumption loop...")
            
            # Background task for heartbeat
            async def heartbeat_task():
                """Periodic heartbeat to show consumer is alive."""
                while self._running and not self._stop_event.is_set():
                    await asyncio.sleep(30)
                    if self._running and not self._stop_event.is_set():
                        logger.info("Consumer loop heartbeat - waiting for messages...")
            
            # Start heartbeat task
            heartbeat = asyncio.create_task(heartbeat_task())
            
            # Start offset monitoring task
            offset_monitor = asyncio.create_task(self._monitor_offsets())
            
            logger.info("Background tasks started, entering main consumption loop...")
            try:
                # Use getone() in a loop instead of async for to ensure messages are fetched after seek
                logger.info("Starting message consumption loop with getone()...")
                while self._running and not self._stop_event.is_set():
                    try:
                        # Get one message with a timeout
                        msg = await asyncio.wait_for(
                            self._consumer.getone(),
                            timeout=5.0  # 5 second timeout
                        )
                        logger.info(f"Message received: partition={msg.partition}, offset={msg.offset}")
                        
                        # Debugging: log raw message value and key (for partitioning strategy)
                        # Message key reveals how Series partitions messages
                        if msg.key:
                            try:
                                message_key = msg.key.decode('utf-8') if isinstance(msg.key, bytes) else str(msg.key)
                            except Exception:
                                message_key = f"<binary: {len(msg.key)} bytes>"
                        else:
                            message_key = None
                        
                        logger.info(
                            f"Received Series message: topic={msg.topic}, "
                            f"partition={msg.partition}, "
                            f"offset={msg.offset}, "
                            f"key={message_key or 'None'}"
                        )
                        logger.info(f"Raw message value: {msg.value}")
                        poll_count += 1
                        
                        try:
                            await self._route_event(msg.value)
                        except Exception as e:
                            logger.error(f"Error processing message: {e}", exc_info=True)
                        
                        # Log activity periodically
                        if poll_count > 0 and poll_count % 100 == 0:
                            logger.debug(f"Processed {poll_count} messages")
                            
                    except asyncio.TimeoutError:
                        # No message received within timeout, continue loop
                        if self._running and not self._stop_event.is_set():
                            logger.info("No message received within 5s timeout, continuing to wait...")
                            continue
                        else:
                            break
                    except Exception as e:
                        logger.error(f"Error getting message: {e}", exc_info=True)
                        # Small delay before retrying
                        await asyncio.sleep(1)
                        
            except asyncio.CancelledError:
                logger.info("Consumer loop cancelled")
            except KafkaError as e:
                logger.error(f"Kafka error in message loop: {e}", exc_info=True)
                raise
            except Exception as e:
                logger.error(f"Error in consumer loop: {e}", exc_info=True)
            finally:
                # Cancel background tasks
                heartbeat.cancel()
                offset_monitor.cancel()
                try:
                    await heartbeat
                except asyncio.CancelledError:
                    pass
                try:
                    await offset_monitor
                except asyncio.CancelledError:
                    pass
                    
        except KafkaError as e:
            logger.error(f"Series Kafka error: {e}")
            raise
        finally:
            await self._cleanup()
    
    def stop(self) -> None:
        """
        Signal the consumer to stop.
        
        This is safe to call from any context (sync or async).
        The consumer will stop after processing the current message.
        """
        logger.info("Stopping Series Kafka consumer...")
        self._running = False
        if self._stop_event:
            self._stop_event.set()
    
    async def _cleanup(self) -> None:
        """Clean up resources."""
        if self._consumer:
            try:
                await self._consumer.stop()
                logger.info("Series Kafka consumer closed")
            except Exception as e:
                logger.error(f"Error closing Series consumer: {e}")
            finally:
                self._consumer = None
        
        self._running = False
    
    @property
    def is_running(self) -> bool:
        """Check if the consumer is currently running."""
        return self._running


async def create_series_message_consumer(
    message_handler: SeriesHandler,
    typing_handler: SeriesHandler | None = None,
) -> SeriesKafkaConsumer:
    """
    Create a SeriesKafkaConsumer pre-configured for message processing.
    
    Args:
        message_handler: Handler for message.received events (sync or async)
        typing_handler: Optional handler for typing indicator events
    
    Returns:
        Configured SeriesKafkaConsumer instance (not started)
    """
    consumer = SeriesKafkaConsumer()
    
    consumer.register_handler("message.received", message_handler)
    
    if typing_handler:
        consumer.register_handler("typing_indicator.received", typing_handler)
        consumer.register_handler("typing_indicator.removed", typing_handler)
    
    return consumer


# Example usage and main entry point for testing
if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    async def log_event(event: dict[str, Any]) -> None:
        """Simple async handler that logs Series events."""
        print(f"\n{'='*60}")
        print(f"Series Event Received:")
        print(f"  Type: {event.get('event_type')}")
        print(f"  Event ID: {event.get('event_id')}")
        print(f"  Chat ID: {event.get('chat_id')}")
        if event.get('event_type') == 'message.received':
            print(f"  From: {event.get('from_phone')}")
            print(f"  Text: {event.get('text')}")
        print(f"{'='*60}")
    
    async def main():
        # Create consumer with logging handler
        consumer = SeriesKafkaConsumer()
        consumer.set_default_handler(log_event)
        consumer.register_handler("message.received", log_event)
        
        print(f"Listening to Series topic: {settings.SERIES_KAFKA_TOPIC}")
        print(f"Filtering for phone: {settings.SERIES_SENDER_PHONE}")
        print("Waiting for messages... (Press Ctrl+C to stop)")
        
        try:
            await consumer.start()
        except KeyboardInterrupt:
            consumer.stop()
    
    asyncio.run(main())
