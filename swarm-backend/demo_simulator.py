#!/usr/bin/env python3
"""
Demo Simulator - Publishes test messages to LOCAL Kafka.

This simulates what Series would publish when a user sends an iMessage,
allowing you to demo the full swarm agent flow without Series.

Usage:
    python demo_simulator.py                    # Send default intro request
    python demo_simulator.py "Custom message"   # Send custom message
"""

from dotenv import load_dotenv
load_dotenv()

import json
import sys
import uuid
from datetime import datetime
from kafka import KafkaProducer
from kafka.errors import KafkaError

# Local Kafka configuration
LOCAL_KAFKA_BOOTSTRAP = "localhost:9092"
LOCAL_KAFKA_TOPIC = "swarm-demo"

# Test data
TEST_SENDER_PHONE = "+13477919004"  # Alex Lazarev
BOT_PHONE = "+16463769330"


def create_series_event(text: str, from_phone: str = TEST_SENDER_PHONE) -> dict:
    """
    Create a message event in the exact Series Kafka format.
    """
    event_id = str(uuid.uuid4())
    message_id = str(int(datetime.now().timestamp() * 1000))
    chat_id = "demo-chat-001"
    
    return {
        "api_version": "v2",
        "created_at": datetime.now().isoformat(),
        "data": {
            "attachments": [],
            "chat_handles": [
                {"display_name": "You", "identifier": BOT_PHONE, "is_me": True},
                {"display_name": from_phone, "identifier": from_phone, "is_me": False}
            ],
            "chat_id": chat_id,
            "from_phone": from_phone,
            "id": message_id,
            "is_read": False,
            "reaction_id": None,
            "sent_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S %z"),
            "service": "iMessage",
            "text": text
        },
        "event_id": event_id,
        "event_type": "message.received"
    }


def publish_message(text: str):
    """Publish a test message to local Kafka."""
    print("=" * 60)
    print("Demo Simulator - Local Kafka")
    print("=" * 60)
    print()
    print(f"Kafka: {LOCAL_KAFKA_BOOTSTRAP}")
    print(f"Topic: {LOCAL_KAFKA_TOPIC}")
    print(f"From:  {TEST_SENDER_PHONE}")
    print(f"Text:  {text}")
    print()
    
    try:
        # Create producer for local Kafka (no auth needed)
        producer = KafkaProducer(
            bootstrap_servers=LOCAL_KAFKA_BOOTSTRAP,
            value_serializer=lambda v: json.dumps(v, default=str).encode('utf-8'),
            key_serializer=lambda k: k.encode('utf-8') if k else None,
        )
        print("✅ Connected to local Kafka")
        
        # Create the event
        event = create_series_event(text)
        
        # Publish
        future = producer.send(
            LOCAL_KAFKA_TOPIC,
            value=event,
            key=TEST_SENDER_PHONE
        )
        
        # Wait for confirmation
        record_metadata = future.get(timeout=10)
        
        print(f"✅ Message published!")
        print(f"   Partition: {record_metadata.partition}")
        print(f"   Offset: {record_metadata.offset}")
        print()
        print("Event payload:")
        print("-" * 40)
        print(json.dumps(event, indent=2, default=str))
        print("-" * 40)
        print()
        print("Now run the local worker to process this message:")
        print("  python demo_worker.py")
        
        producer.close()
        
    except KafkaError as e:
        print(f"❌ Kafka error: {e}")
        print()
        print("Make sure local Kafka is running:")
        print("  docker compose up -d")
        sys.exit(1)


def main():
    # Default test message or custom from args
    if len(sys.argv) > 1:
        text = " ".join(sys.argv[1:])
    else:
        text = "Can you introduce me to Alice Chen? I'd love to discuss AI and startups with her."
    
    publish_message(text)


if __name__ == "__main__":
    main()

