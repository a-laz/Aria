"""
Kafka Consumer Module

Consumes events from Kafka topic and routes them to appropriate handlers.
Supports both local Docker Kafka and Confluent Cloud via settings.
"""

import json
import logging
import signal
import threading
from typing import Any, Callable
from kafka import KafkaConsumer
from kafka.errors import KafkaError

import sys
sys.path.insert(0, '/Users/user/series_hackathon/swarm-backend')
from config.settings import settings
from src.models.events import EventType, parse_event, SwarmEvent

logger = logging.getLogger(__name__)

# Type alias for event handlers
EventHandler = Callable[[dict[str, Any]], None]
AsyncEventHandler = Callable[[dict[str, Any]], Any]  # Can be async


class EventConsumer:
    """
    Kafka event consumer with event type routing.
    
    Consumes events from the configured Kafka topic and routes them
    to registered handlers based on event type.
    
    Example:
        consumer = EventConsumer()
        consumer.register_handler(EventType.INTRO_REQUEST, handle_intro)
        consumer.register_handler(EventType.DECISION, handle_decision)
        consumer.start()  # Blocking
    """
    
    def __init__(
        self,
        handlers: dict[EventType | str, EventHandler] | None = None,
        topic: str | None = None,
        consumer_group: str | None = None,
    ):
        """
        Initialize the event consumer.
        
        Args:
            handlers: Optional dict mapping event types to handler functions
            topic: Optional override for Kafka topic (defaults to settings)
            consumer_group: Optional override for consumer group (defaults to settings)
        """
        self.topic = topic or settings.KAFKA_TOPIC
        self.consumer_group = consumer_group or settings.KAFKA_CONSUMER_GROUP
        self.handlers: dict[EventType, EventHandler] = {}
        self._consumer: KafkaConsumer | None = None
        self._running = False
        self._shutdown_event = threading.Event()
        
        # Register any provided handlers
        if handlers:
            for event_type, handler in handlers.items():
                self.register_handler(event_type, handler)
        
        # Default handler for unhandled events
        self._default_handler: EventHandler | None = None
    
    def register_handler(
        self,
        event_type: EventType | str,
        handler: EventHandler
    ) -> None:
        """
        Register a handler for a specific event type.
        
        Args:
            event_type: The event type to handle
            handler: Function to call when this event type is received
        """
        if isinstance(event_type, str):
            event_type = EventType(event_type)
        
        self.handlers[event_type] = handler
        logger.info(f"Registered handler for event type: {event_type.value}")
    
    def set_default_handler(self, handler: EventHandler) -> None:
        """
        Set a default handler for events without a specific handler.
        
        Args:
            handler: Function to call for unhandled event types
        """
        self._default_handler = handler
        logger.info("Default handler registered")
    
    def _create_consumer(self) -> KafkaConsumer:
        """Create and configure the Kafka consumer."""
        kafka_config = settings.get_kafka_config()
        
        consumer = KafkaConsumer(
            self.topic,
            **kafka_config,
            group_id=self.consumer_group,
            value_deserializer=lambda m: json.loads(m.decode('utf-8')),
            auto_offset_reset='earliest',
            enable_auto_commit=True,
            consumer_timeout_ms=1000,  # 1 second timeout for graceful shutdown
        )
        
        logger.info(
            f"Kafka consumer created: topic={self.topic}, "
            f"group={self.consumer_group}, "
            f"servers={settings.KAFKA_BOOTSTRAP_SERVERS}"
        )
        
        return consumer
    
    def _route_event(self, event_data: dict[str, Any]) -> None:
        """
        Route an event to the appropriate handler.
        
        Args:
            event_data: Raw event dictionary from Kafka
        """
        event_type_str = event_data.get("type")
        
        if not event_type_str:
            logger.warning(f"Received event without type field: {event_data}")
            return
        
        try:
            event_type = EventType(event_type_str)
        except ValueError:
            logger.warning(f"Unknown event type: {event_type_str}")
            if self._default_handler:
                self._default_handler(event_data)
            return
        
        handler = self.handlers.get(event_type)
        
        if handler:
            try:
                handler(event_data)
                logger.debug(f"Event handled: type={event_type.value}")
            except Exception as e:
                logger.error(f"Handler error for {event_type.value}: {e}", exc_info=True)
        elif self._default_handler:
            self._default_handler(event_data)
        else:
            logger.debug(f"No handler registered for event type: {event_type.value}")
    
    def start(self) -> None:
        """
        Start consuming events (blocking).
        
        This method blocks and continuously polls for events until
        stop() is called or a shutdown signal is received.
        """
        if self._running:
            logger.warning("Consumer is already running")
            return
        
        self._running = True
        self._shutdown_event.clear()
        self._consumer = self._create_consumer()
        
        # Set up signal handlers for graceful shutdown (only in main thread)
        is_main_thread = threading.current_thread() is threading.main_thread()
        original_sigint = None
        original_sigterm = None
        
        if is_main_thread:
            original_sigint = signal.getsignal(signal.SIGINT)
            original_sigterm = signal.getsignal(signal.SIGTERM)
            
            def signal_handler(signum, frame):
                logger.info(f"Received signal {signum}, shutting down...")
                self.stop()
            
            signal.signal(signal.SIGINT, signal_handler)
            signal.signal(signal.SIGTERM, signal_handler)
        
        logger.info(f"Starting event consumer for topic: {self.topic}")
        
        try:
            while self._running and not self._shutdown_event.is_set():
                try:
                    # Poll with timeout for graceful shutdown
                    messages = self._consumer.poll(timeout_ms=1000)
                    
                    for topic_partition, records in messages.items():
                        for record in records:
                            logger.debug(
                                f"Received message: topic={record.topic}, "
                                f"partition={record.partition}, "
                                f"offset={record.offset}"
                            )
                            self._route_event(record.value)
                            
                except KafkaError as e:
                    logger.error(f"Kafka error: {e}")
                    if not self._running:
                        break
                        
        finally:
            # Restore original signal handlers (only if we set them)
            if is_main_thread and original_sigint is not None:
                signal.signal(signal.SIGINT, original_sigint)
                signal.signal(signal.SIGTERM, original_sigterm)
            
            self._cleanup()
    
    def start_async(self) -> threading.Thread:
        """
        Start consuming events in a background thread.
        
        Returns:
            The thread running the consumer
        """
        thread = threading.Thread(target=self.start, daemon=True)
        thread.start()
        logger.info("Consumer started in background thread")
        return thread
    
    def stop(self) -> None:
        """Stop the consumer gracefully."""
        logger.info("Stopping event consumer...")
        self._running = False
        self._shutdown_event.set()
    
    def _cleanup(self) -> None:
        """Clean up resources."""
        if self._consumer:
            try:
                self._consumer.close()
                logger.info("Kafka consumer closed")
            except Exception as e:
                logger.error(f"Error closing consumer: {e}")
            finally:
                self._consumer = None
        
        self._running = False
    
    @property
    def is_running(self) -> bool:
        """Check if the consumer is currently running."""
        return self._running


def create_swarm_consumer(
    intro_handler: EventHandler | None = None,
    decision_handler: EventHandler | None = None,
    audit_handler: EventHandler | None = None,
) -> EventConsumer:
    """
    Create an EventConsumer pre-configured for the Swarm system.
    
    Args:
        intro_handler: Handler for intro request events
        decision_handler: Handler for decision events
        audit_handler: Handler for audit events
    
    Returns:
        Configured EventConsumer instance
    """
    consumer = EventConsumer()
    
    if intro_handler:
        consumer.register_handler(EventType.INTRO_REQUEST, intro_handler)
    
    if decision_handler:
        consumer.register_handler(EventType.DECISION, decision_handler)
    
    if audit_handler:
        consumer.register_handler(EventType.AUDIT, audit_handler)
    
    return consumer


# Example usage and main entry point
if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    def log_event(event: dict[str, Any]) -> None:
        """Simple handler that logs events."""
        print(f"\nReceived event:")
        print(f"  Type: {event.get('type')}")
        print(f"  Event ID: {event.get('event_id')}")
        print(f"  Timestamp: {event.get('timestamp')}")
        print(f"  Full data: {json.dumps(event, indent=2, default=str)}")
    
    # Create consumer with logging handler for all event types
    consumer = EventConsumer()
    consumer.set_default_handler(log_event)
    
    # Also register specific handlers
    for event_type in EventType:
        consumer.register_handler(event_type, log_event)
    
    print(f"Listening to topic: {settings.KAFKA_TOPIC}")
    print("Waiting for messages... (Press Ctrl+C to stop)")
    
    consumer.start()
