"""
Match Request Worker

Separate worker process that handles match request events from Kafka:
1. Consumes match_request events
2. Finds matching profiles using ProfileStore
3. Publishes match_found events
4. Handles match_found events by sending iMessage to requester

Usage:
    python -m src.match_worker
"""

from dotenv import load_dotenv
load_dotenv()

import asyncio
import logging
import signal
import sys

sys.path.insert(0, '/Users/user/series_hackathon/swarm-backend')

from config.settings import settings
from src.events.match_consumer import create_match_consumer

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class MatchWorker:
    """
    Worker that processes match request events from Kafka.
    
    Flow:
    1. Kafka -> match_request event
    2. Find matching profiles from ProfileStore
    3. Publish match_found event
    4. Handle match_found -> send iMessage asking if user wants challenge
    """
    
    def __init__(self):
        """Initialize the match worker."""
        self.consumer = None
        self._running = False
    
    def _init_components(self):
        """Initialize components."""
        logger.info("Initializing match worker components...")
        
        # Create match consumer (uses Series Kafka, same as main worker)
        self.consumer = create_match_consumer()
        logger.info("Match consumer initialized")
        logger.info(f"  Topic: {settings.SERIES_KAFKA_TOPIC}")
        logger.info(f"  Consumer Group: {settings.SERIES_KAFKA_CONSUMER_GROUP}")
        logger.info(f"  Kafka Servers: {settings.SERIES_KAFKA_BOOTSTRAP_SERVERS}")
        logger.info("  (Using same Series Kafka topic and connection as main worker)")
    
    async def start_async(self):
        """Start the match worker asynchronously (mirrors main worker)."""
        logger.info("=" * 60)
        logger.info("Starting Match Worker (Async)")
        logger.info("=" * 60)
        
        # Validate configuration
        if not self._validate_config():
            logger.error("Configuration validation failed. Exiting.")
            sys.exit(1)
        
        # Initialize components
        self._init_components()
        
        self._running = True
        
        # Set up signal handlers for graceful shutdown
        loop = asyncio.get_running_loop()
        for sig in (signal.SIGINT, signal.SIGTERM):
            loop.add_signal_handler(sig, self.stop)
        
        logger.info("Match worker started. Listening for match_request/match_found events...")
        logger.info(f"  Topic: {settings.SERIES_KAFKA_TOPIC}")
        logger.info(f"  Consumer Group: {settings.SERIES_KAFKA_CONSUMER_GROUP}")
        logger.info(f"  Kafka Servers: {settings.SERIES_KAFKA_BOOTSTRAP_SERVERS}")
        logger.info("Press Ctrl+C to stop")
        
        try:
            # Start consuming asynchronously
            await self.consumer.start()
        finally:
            await self._cleanup()
    
    def start(self):
        """Start the match worker (sync wrapper for async)."""
        asyncio.run(self.start_async())
    
    def stop(self):
        """Stop the worker gracefully."""
        logger.info("Stopping match worker...")
        self._running = False
        
        if self.consumer:
            self.consumer.stop()
    
    async def _cleanup(self):
        """Clean up resources asynchronously."""
        logger.info("Cleaning up...")
        
        if self.consumer:
            try:
                await self.consumer._cleanup()
            except Exception as e:
                logger.warning(f"Error cleaning up consumer: {e}")
        
        logger.info("Match worker stopped")
    
    def _validate_config(self) -> bool:
        """Validate required configuration (same as main worker)."""
        errors = []
        
        # Use same validation as main worker for Series Kafka
        if not settings.SERIES_KAFKA_BOOTSTRAP_SERVERS:
            errors.append("SERIES_KAFKA_BOOTSTRAP_SERVERS is required")
        if not settings.KAFKA_SASL_USERNAME:
            errors.append("KAFKA_SASL_USERNAME is required for Confluent Cloud")
        if not settings.KAFKA_SASL_PASSWORD:
            errors.append("KAFKA_SASL_PASSWORD is required for Confluent Cloud")
        if not settings.SERIES_KAFKA_TOPIC:
            errors.append("SERIES_KAFKA_TOPIC is required (topic name for match events)")
        if not settings.SERIES_KAFKA_CONSUMER_GROUP:
            errors.append("SERIES_KAFKA_CONSUMER_GROUP is required")
        if not settings.SERIES_API_KEY:
            errors.append("SERIES_API_KEY is required for sending iMessages")
        if not settings.SERIES_SENDER_PHONE:
            errors.append("SERIES_SENDER_PHONE is required")
        
        if errors:
            logger.error("Configuration errors:")
            for error in errors:
                logger.error(f"  - {error}")
            return False
        
        logger.info("Configuration validated successfully")
        logger.info("Using Series Kafka (Confluent Cloud) for match events (same as main worker)")
        return True


def main():
    """Main entry point."""
    worker = MatchWorker()
    worker.start()


if __name__ == "__main__":
    main()

