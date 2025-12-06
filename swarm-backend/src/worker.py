"""
Swarm Backend Worker

Main production worker process that:
1. Consumes iMessage events from Series Kafka (Confluent Cloud) asynchronously
2. Detects intro requests
3. Processes them through the Swarm Engine
4. Delivers decisions via Series REST API

Usage:
    python -m src.worker
"""

from dotenv import load_dotenv
load_dotenv()

import asyncio
import logging
import signal
import sys
from typing import Any

sys.path.insert(0, '/Users/user/series_hackathon/swarm-backend')

from config.settings import settings
from src.events.series_consumer import SeriesKafkaConsumer
from src.adapters.intro_detector import detect_intro_request
from src.adapters.series_adapter import SeriesAdapter, close_series_adapter
from src.engine.swarm_engine import SwarmEngine, SwarmEngineResult
from src.store.profile_store import ProfileStore
from src.events.kafka_producer import publish_audit

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class SwarmWorker:
    """
    Main async worker that processes Series iMessage events.
    
    Flow:
    1. Series Kafka -> message.received event (async)
    2. Intro Detector -> detect if it's an intro request
    3. Swarm Engine -> AI agents evaluate the request
    4. Series API -> create group chat if approved
    """
    
    def __init__(self):
        """Initialize the worker components."""
        self.consumer: SeriesKafkaConsumer | None = None
        self.engine: SwarmEngine | None = None
        self.series_adapter: SeriesAdapter | None = None
        self.profile_store: ProfileStore | None = None
        self._running = False
        self._message_processed = False  # Track if we've processed the first message
        
    def _init_components(self):
        """Initialize all components."""
        logger.info("Initializing worker components...")
        
        # Initialize profile store
        self.profile_store = ProfileStore(settings)
        logger.info(f"Profile store initialized: {settings.PROFILE_STORE_PATH}")
        
        # Initialize swarm engine
        self.engine = SwarmEngine(
            settings=settings,
            profile_store=self.profile_store,
            publish_events=True
        )
        logger.info("Swarm engine initialized")
        
        # Initialize Series adapter
        self.series_adapter = SeriesAdapter(
            sender_phone=settings.SERIES_SENDER_PHONE
        )
        logger.info(f"Series adapter initialized: sender={settings.SERIES_SENDER_PHONE}")
        
        # Initialize async Series Kafka consumer with handlers
        self.consumer = SeriesKafkaConsumer()
        self.consumer.register_handler("message.received", self._handle_message)
        self.consumer.register_handler("typing_indicator.received", self._handle_typing)
        self.consumer.register_handler("typing_indicator.removed", self._handle_typing)
        logger.info(f"Series consumer initialized: topic={settings.SERIES_KAFKA_TOPIC}")
    
    async def _handle_message(self, event: dict[str, Any]) -> None:
        """
        Handle incoming message.received events asynchronously.
        
        This is called directly by the async consumer - no threading needed.
        """
        logger.info(
            f"Message received: chat={event.get('chat_id')}, "
            f"from={event.get('from_phone')}, "
            f"text={event.get('text', '')[:50]}..."
        )
        
        await self._process_message(event)
    
    async def _handle_typing(self, event: dict[str, Any]) -> None:
        """Handle typing indicator events (for future use)."""
        logger.debug(
            f"Typing indicator: chat={event.get('chat_id')}, "
            f"display={event.get('display')}"
        )
    
    async def _process_message(self, event: dict[str, Any]) -> None:
        """
        Process an incoming message asynchronously.
        
        1. Detect if it's an intro request
        2. If yes, run through swarm engine
        3. If approved, create group chat
        """
        try:
            message_text = event.get("text", "")
            from_phone = event.get("from_phone", "")
            chat_id = event.get("chat_id", "")
            message_id = event.get("message_id", "")
            
            if not message_text:
                logger.debug("Empty message, skipping")
                return
            
            # For testing: only process the first message (regardless of phone number)
            if self._message_processed:
                logger.info("Skipping message - already processed first message for testing")
                return
            
            # Step 1: Detect intro request
            detection_result = await detect_intro_request(
                message_text,
                use_openai_fallback=True
            )
            
            if not detection_result.is_intro_request:
                logger.info(f"Not an intro request: {message_id}")
                # Mark as processed even if not an intro request (for testing)
                self._message_processed = True
                return
            
            logger.info(
                f"Intro request detected! "
                f"Method={detection_result.detection_method}, "
                f"Confidence={detection_result.confidence:.2f}, "
                f"Candidate={detection_result.candidate_name or detection_result.candidate_phone}"
            )
            
            # Step 2: Build intro event for swarm engine
            intro_event = {
                "type": "intro_request",
                "requester_phone": from_phone,
                "candidate_phone": detection_result.candidate_phone or "",
                "candidate_name": detection_result.candidate_name,
                "message_id": message_id,
                "chat_id": chat_id,
                "context": detection_result.context or message_text,
                "timestamp": event.get("created_at"),
            }
            
            # Step 3: Process through swarm engine
            result = await self.engine.process_intro_request(intro_event)
            
            logger.info(
                f"Swarm decision: approved={result.approved}, "
                f"scores={result.agent_scores}"
            )
            
            # Step 4: Take action based on decision
            await self._handle_decision(intro_event, result)
            
            # Mark as processed after handling the first message (for testing)
            self._message_processed = True
            
        except Exception as e:
            logger.exception(f"Error processing message: {e}")
            # Publish error audit
            publish_audit(
                intro_request_id=event.get("message_id", "unknown"),
                action="processing_error",
                actor="worker",
                details={"error": str(e)}
            )
    
    async def _handle_decision(
        self,
        intro_event: dict[str, Any],
        result: SwarmEngineResult
    ) -> None:
        """
        Handle the swarm engine decision.
        
        For demo: Reply to existing chat instead of creating group chat.
        In production, this would create a group chat with the intro message.
        """
        chat_id = intro_event.get("chat_id", "")
        candidate_name = intro_event.get("candidate_name", "")
        
        if result.approved:
            logger.info("✅ Intro APPROVED!")
            
            # Get the crafted intro message
            intro_message = result.intro_message or self._generate_intro_message(
                intro_event, result
            )
            
            # For demo: Send response back to requester in existing chat
            # In production, this would create a group chat
            if chat_id:
                try:
                    response_message = (
                        f"Great news! I'd be happy to connect you with {candidate_name or 'them'}.\n\n"
                        f"{intro_message}"
                    )
                    
                    await self.series_adapter.send_message(chat_id, response_message)
                    logger.info(f"✅ Sent intro response to chat {chat_id}")
                    
                    # Publish success audit
                    publish_audit(
                        intro_request_id=intro_event.get("message_id", ""),
                        action="intro_approved_response_sent",
                        actor="worker",
                        details={
                            "chat_id": chat_id,
                            "candidate_name": candidate_name,
                            "demo_mode": True
                        }
                    )
                except Exception as e:
                    logger.error(f"Failed to send intro response: {e}")
                    publish_audit(
                        intro_request_id=intro_event.get("message_id", ""),
                        action="intro_response_failed",
                        actor="worker",
                        details={"error": str(e)}
                    )
            else:
                logger.warning("No chat_id available to send response")
        else:
            logger.info("❌ Intro DENIED")
            
            # Send denial message to requester
            denial_reason = (
                result.reasoning.get("denial_reason") or 
                result.reasoning.get("summary") or 
                "I'm not able to make that introduction right now."
            )
            
            if chat_id:
                try:
                    await self.series_adapter.send_message(chat_id, denial_reason)
                    logger.info(f"Sent denial message to chat {chat_id}")
                except Exception as e:
                    logger.warning(f"Failed to send denial message: {e}")
    
    def _generate_intro_message(
        self,
        intro_event: dict[str, Any],
        result: SwarmEngineResult
    ) -> str:
        """Generate a default intro message if none was provided by the broker."""
        candidate_name = intro_event.get("candidate_name", "")
        requester_phone = intro_event.get("requester_phone", "")
        
        if candidate_name:
            return (
                f"Hi! I'm connecting you two. "
                f"{candidate_name}, someone would like to meet you. "
                f"Feel free to introduce yourselves!"
            )
        else:
            return (
                "Hi! I'm connecting you two based on a mutual interest. "
                "Feel free to introduce yourselves!"
            )
    
    async def start(self) -> None:
        """Start the worker asynchronously."""
        logger.info("=" * 60)
        logger.info("Starting Swarm Worker (Async)")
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
        
        logger.info("Worker started. Listening for Series events...")
        logger.info(f"  Topic: {settings.SERIES_KAFKA_TOPIC}")
        logger.info(f"  Consumer Group: {settings.SERIES_KAFKA_CONSUMER_GROUP}")
        logger.info(f"  Sender Phone: {settings.SERIES_SENDER_PHONE}")
        logger.info("Press Ctrl+C to stop")
        logger.info("")
        logger.info("Note: Run 'python -m src.match_worker' separately to handle match requests")
        
        try:
            # Start consuming asynchronously
            await self.consumer.start()
        finally:
            await self._cleanup()
    
    def stop(self) -> None:
        """Stop the worker gracefully."""
        logger.info("Stopping worker...")
        self._running = False
        
        if self.consumer:
            self.consumer.stop()
    
    async def _cleanup(self) -> None:
        """Clean up resources asynchronously."""
        logger.info("Cleaning up...")
        
        # Close Series adapter
        if self.series_adapter:
            try:
                await self.series_adapter.close()
            except Exception as e:
                logger.warning(f"Error closing Series adapter: {e}")
        
        logger.info("Worker stopped")
    
    def _validate_config(self) -> bool:
        """Validate required configuration."""
        errors = []
        
        if not settings.SERIES_KAFKA_BOOTSTRAP_SERVERS:
            errors.append("SERIES_KAFKA_BOOTSTRAP_SERVERS is required")
        if not settings.SERIES_KAFKA_TOPIC:
            errors.append("SERIES_KAFKA_TOPIC is required")
        if not settings.SERIES_KAFKA_CONSUMER_GROUP:
            errors.append("SERIES_KAFKA_CONSUMER_GROUP is required")
        if not settings.KAFKA_SASL_USERNAME:
            errors.append("KAFKA_SASL_USERNAME is required for Confluent Cloud")
        if not settings.KAFKA_SASL_PASSWORD:
            errors.append("KAFKA_SASL_PASSWORD is required for Confluent Cloud")
        if not settings.SERIES_API_KEY:
            errors.append("SERIES_API_KEY is required")
        if not settings.SERIES_SENDER_PHONE:
            errors.append("SERIES_SENDER_PHONE is required")
        if not settings.OPENAI_API_KEY:
            errors.append("OPENAI_API_KEY is required for intro detection")
        
        if errors:
            logger.error("Configuration errors:")
            for error in errors:
                logger.error(f"  - {error}")
            return False
        
        logger.info("Configuration validated successfully")
        return True


def main():
    """Main entry point."""
    worker = SwarmWorker()
    asyncio.run(worker.start())


if __name__ == "__main__":
    main()
