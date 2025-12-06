#!/usr/bin/env python3
"""
Demo Worker - Consumes from LOCAL Kafka and runs the full swarm flow.

This processes messages from local Kafka through:
1. Intro detection
2. All 4 swarm agents (Value, Vibes, Safety, Broker)
3. Decision output

Usage:
    python demo_worker.py
"""

from dotenv import load_dotenv
load_dotenv()

import asyncio
import json
import logging
import signal
import sys

sys.path.insert(0, '/Users/user/series_hackathon/swarm-backend')

from kafka import KafkaConsumer
from kafka.errors import KafkaError

from config.settings import settings
from src.adapters.intro_detector import detect_intro_request
from src.engine.swarm_engine import SwarmEngine
from src.store.profile_store import ProfileStore

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Local Kafka configuration
LOCAL_KAFKA_BOOTSTRAP = "localhost:9092"
LOCAL_KAFKA_TOPIC = "swarm-demo"
LOCAL_CONSUMER_GROUP = "swarm-demo-worker"


class DemoWorker:
    """
    Demo worker that consumes from local Kafka and processes through swarm agents.
    """
    
    def __init__(self):
        self.consumer = None
        self.engine = None
        self.profile_store = None
        self._running = False
        self._event_loop = None
    
    def _init_components(self):
        """Initialize components."""
        logger.info("Initializing demo worker...")
        
        # Profile store
        self.profile_store = ProfileStore(settings)
        logger.info(f"Profile store loaded: {len(self.profile_store._profiles)} profiles")
        
        # Swarm engine
        self.engine = SwarmEngine(
            settings=settings,
            profile_store=self.profile_store,
            publish_events=False  # Don't need internal Kafka for demo
        )
        logger.info("Swarm engine initialized")
        
        # Local Kafka consumer
        self.consumer = KafkaConsumer(
            LOCAL_KAFKA_TOPIC,
            bootstrap_servers=LOCAL_KAFKA_BOOTSTRAP,
            group_id=LOCAL_CONSUMER_GROUP,
            value_deserializer=lambda m: json.loads(m.decode('utf-8')),
            auto_offset_reset='earliest',  # Read all messages for demo
            enable_auto_commit=True,
        )
        logger.info(f"Connected to local Kafka: {LOCAL_KAFKA_BOOTSTRAP}")
        logger.info(f"Consuming from topic: {LOCAL_KAFKA_TOPIC}")
    
    async def _process_message(self, event: dict):
        """
        Process a message through the full swarm flow.
        """
        # Extract message data (Series format)
        data = event.get("data", event)
        text = data.get("text", "")
        from_phone = data.get("from_phone", "")
        message_id = data.get("id", "unknown")
        chat_id = data.get("chat_id", "")
        
        logger.info("=" * 60)
        logger.info("📨 MESSAGE RECEIVED")
        logger.info("=" * 60)
        logger.info(f"From: {from_phone}")
        logger.info(f"Text: {text}")
        logger.info(f"ID: {message_id}")
        
        if not text:
            logger.info("Empty message, skipping")
            return
        
        # Step 1: Detect intro request
        logger.info("")
        logger.info("🔍 STEP 1: Intro Detection")
        logger.info("-" * 40)
        
        detection_result = await detect_intro_request(text, use_openai_fallback=True)
        
        logger.info(f"Is intro request: {detection_result.is_intro_request}")
        logger.info(f"Confidence: {detection_result.confidence:.2f}")
        logger.info(f"Method: {detection_result.detection_method}")
        logger.info(f"Candidate: {detection_result.candidate_name or detection_result.candidate_phone or 'N/A'}")
        
        if not detection_result.is_intro_request:
            logger.info("")
            logger.info("❌ Not an intro request - skipping swarm agents")
            return
        
        # Step 2: Build intro event
        intro_event = {
            "type": "intro_request",
            "requester_phone": from_phone,
            "candidate_phone": detection_result.candidate_phone or "",
            "candidate_name": detection_result.candidate_name,
            "message_id": message_id,
            "chat_id": chat_id,
            "context": detection_result.context or text,
            "timestamp": event.get("created_at"),
        }
        
        # Step 3: Run swarm agents
        logger.info("")
        logger.info("🤖 STEP 2: Swarm Agent Evaluation")
        logger.info("-" * 40)
        logger.info("Running 4 agents: Value, Vibes, Safety, Broker...")
        logger.info("")
        
        result = await self.engine.process_intro_request(intro_event)
        
        # Step 4: Display results
        logger.info("")
        logger.info("📊 STEP 3: Agent Results")
        logger.info("-" * 40)
        
        for agent, score in result.agent_scores.items():
            emoji = "✅" if score >= 60 else "⚠️" if score >= 40 else "❌"
            logger.info(f"  {emoji} {agent.upper()}: {score}/100")
        
        logger.info("")
        logger.info("🎯 FINAL DECISION")
        logger.info("-" * 40)
        
        if result.approved:
            logger.info("✅ APPROVED - Introduction would be made!")
        else:
            logger.info("❌ DENIED - Introduction blocked")
        
        logger.info(f"Overall Score: {result.overall_score}/100")
        
        if result.intro_message:
            logger.info("")
            logger.info("📝 Generated Intro Message:")
            logger.info(f"   \"{result.intro_message}\"")
        
        if result.reasoning:
            logger.info("")
            logger.info("💭 Reasoning:")
            for key, value in result.reasoning.items():
                if value:
                    logger.info(f"   {key}: {value}")
        
        logger.info("")
        logger.info("=" * 60)
    
    def start(self):
        """Start the demo worker."""
        logger.info("=" * 60)
        logger.info("🚀 Starting Demo Worker (Local Kafka)")
        logger.info("=" * 60)
        
        self._init_components()
        self._running = True
        
        # Create event loop for async processing
        self._event_loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self._event_loop)
        
        # Signal handlers
        def signal_handler(signum, frame):
            logger.info(f"Received signal {signum}, shutting down...")
            self._running = False
        
        signal.signal(signal.SIGINT, signal_handler)
        signal.signal(signal.SIGTERM, signal_handler)
        
        logger.info("")
        logger.info("Waiting for messages...")
        logger.info("Run 'python demo_simulator.py' in another terminal to send test messages")
        logger.info("Press Ctrl+C to stop")
        logger.info("")
        
        try:
            for message in self.consumer:
                if not self._running:
                    break
                
                try:
                    event = message.value
                    self._event_loop.run_until_complete(
                        self._process_message(event)
                    )
                except Exception as e:
                    logger.exception(f"Error processing message: {e}")
                    
        except KeyboardInterrupt:
            pass
        finally:
            self._cleanup()
    
    def _cleanup(self):
        """Clean up resources."""
        logger.info("Cleaning up...")
        if self.consumer:
            self.consumer.close()
        if self._event_loop:
            self._event_loop.close()
        logger.info("Demo worker stopped")


def main():
    worker = DemoWorker()
    worker.start()


if __name__ == "__main__":
    main()

