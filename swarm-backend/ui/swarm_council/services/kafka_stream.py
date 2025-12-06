"""
Kafka Stream Service

Background service that consumes events from Kafka and stores them
in the EventStore for the Streamlit UI to display.
"""

import sys
from pathlib import Path
import json
import logging
import threading
from typing import Any

# Add project root to path for imports
project_root = Path(__file__).parent.parent.parent.parent
sys.path.insert(0, str(project_root))

from kafka import KafkaConsumer
from kafka.errors import KafkaError, NoBrokersAvailable

from config.settings import settings
from ui.swarm_council.services.event_store import get_event_store

logger = logging.getLogger(__name__)


class KafkaStreamService:
    """
    Background Kafka consumer service for the Swarm Council UI.
    
    Consumes events from the Kafka topic and stores them in the EventStore.
    Runs in a background thread to not block the Streamlit UI.
    """
    
    def __init__(self, topic: str | None = None):
        """
        Initialize the Kafka stream service.
        
        Args:
            topic: Optional override for Kafka topic (defaults to settings)
        """
        self.topic = topic or settings.KAFKA_TOPIC
        self._consumer: KafkaConsumer | None = None
        self._thread: threading.Thread | None = None
        self._running = False
        self._shutdown_event = threading.Event()
        self._error: str | None = None
        self._event_store = get_event_store()
    
    def _create_consumer(self) -> KafkaConsumer:
        """Create and configure the Kafka consumer."""
        kafka_config = settings.get_kafka_config()
        
        consumer = KafkaConsumer(
            self.topic,
            **kafka_config,
            group_id=f"swarm-council-ui-{id(self)}",  # Unique group per instance
            value_deserializer=lambda m: json.loads(m.decode('utf-8')),
            auto_offset_reset='latest',  # Only get new messages
            enable_auto_commit=True,
            consumer_timeout_ms=1000,  # 1 second timeout for responsive shutdown
        )
        
        logger.info(
            f"Kafka consumer created for UI: topic={self.topic}, "
            f"servers={settings.KAFKA_BOOTSTRAP_SERVERS}"
        )
        
        return consumer
    
    def _consume_loop(self) -> None:
        """Main consumer loop running in background thread."""
        try:
            self._consumer = self._create_consumer()
            self._error = None
            
            logger.info(f"Starting Kafka stream consumer for topic: {self.topic}")
            
            while self._running and not self._shutdown_event.is_set():
                try:
                    # Poll with timeout for graceful shutdown
                    messages = self._consumer.poll(timeout_ms=1000)
                    
                    for topic_partition, records in messages.items():
                        for record in records:
                            event_data = record.value
                            logger.debug(
                                f"UI received event: type={event_data.get('type')}, "
                                f"offset={record.offset}"
                            )
                            # Store the event
                            self._event_store.add_event(event_data)
                            
                except KafkaError as e:
                    logger.error(f"Kafka error in UI consumer: {e}")
                    self._error = str(e)
                    if not self._running:
                        break
                        
        except NoBrokersAvailable as e:
            logger.error(f"No Kafka brokers available: {e}")
            self._error = "No Kafka brokers available. Is Kafka running?"
        except Exception as e:
            logger.error(f"Error in Kafka stream service: {e}", exc_info=True)
            self._error = str(e)
        finally:
            self._cleanup()
    
    def _cleanup(self) -> None:
        """Clean up resources."""
        if self._consumer:
            try:
                self._consumer.close()
                logger.info("Kafka UI consumer closed")
            except Exception as e:
                logger.error(f"Error closing UI consumer: {e}")
            finally:
                self._consumer = None
        
        self._running = False
    
    def start(self) -> bool:
        """
        Start the Kafka stream service in a background thread.
        
        Returns:
            True if started successfully, False if already running
        """
        if self._running:
            logger.warning("Kafka stream service is already running")
            return False
        
        self._running = True
        self._shutdown_event.clear()
        self._error = None
        
        self._thread = threading.Thread(
            target=self._consume_loop,
            daemon=True,
            name="KafkaStreamService"
        )
        self._thread.start()
        
        logger.info("Kafka stream service started in background")
        return True
    
    def stop(self) -> None:
        """Stop the Kafka stream service."""
        if not self._running:
            return
        
        logger.info("Stopping Kafka stream service...")
        self._running = False
        self._shutdown_event.set()
        
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=5)
            if self._thread.is_alive():
                logger.warning("Kafka stream thread did not stop cleanly")
    
    @property
    def is_running(self) -> bool:
        """Check if the service is currently running."""
        return self._running and (self._thread is not None and self._thread.is_alive())
    
    @property
    def error(self) -> str | None:
        """Get the last error message, if any."""
        return self._error


# Global Kafka service instance
_kafka_service: KafkaStreamService | None = None
_service_lock = threading.Lock()


def get_kafka_service() -> KafkaStreamService:
    """
    Get the global Kafka stream service instance.
    
    Returns:
        KafkaStreamService singleton instance
    """
    global _kafka_service
    
    if _kafka_service is None:
        with _service_lock:
            if _kafka_service is None:
                _kafka_service = KafkaStreamService()
    
    return _kafka_service


def start_kafka_stream() -> bool:
    """
    Start the global Kafka stream service.
    
    Convenience function to start the singleton service.
    
    Returns:
        True if started successfully
    """
    service = get_kafka_service()
    return service.start()


def stop_kafka_stream() -> None:
    """
    Stop the global Kafka stream service.
    
    Convenience function to stop the singleton service.
    """
    service = get_kafka_service()
    service.stop()

