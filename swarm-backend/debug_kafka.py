#!/usr/bin/env python3
"""
Debug script to check for messages in the Series Kafka topic.

This reads from the EARLIEST offset to see ALL messages ever published,
helping diagnose if Series is actually publishing to Kafka.

Usage:
    python debug_kafka.py
"""

from dotenv import load_dotenv
load_dotenv()

import json
import sys
from datetime import datetime

sys.path.insert(0, '/Users/user/series_hackathon/swarm-backend')

from kafka import KafkaConsumer, TopicPartition
from kafka.errors import KafkaError
from config.settings import settings


def main():
    print("=" * 60)
    print("Series Kafka Debug Script")
    print("=" * 60)
    print()
    
    # Show configuration
    print("Configuration:")
    print(f"  Bootstrap Servers: {settings.SERIES_KAFKA_BOOTSTRAP_SERVERS}")
    print(f"  Topic: {settings.SERIES_KAFKA_TOPIC}")
    print(f"  Consumer Group: {settings.SERIES_KAFKA_CONSUMER_GROUP}-debug")
    print(f"  Client ID: {settings.SERIES_KAFKA_CLIENT_ID}-debug")
    print()
    
    # Build Kafka config
    kafka_config = settings.get_series_kafka_config()
    
    print("Connecting to Kafka...")
    
    try:
        # Create consumer with 'earliest' offset to see ALL messages
        consumer = KafkaConsumer(
            settings.SERIES_KAFKA_TOPIC,
            **kafka_config,
            group_id=f"{settings.SERIES_KAFKA_CONSUMER_GROUP}-debug-{datetime.now().strftime('%H%M%S')}",
            value_deserializer=lambda m: json.loads(m.decode('utf-8')),
            auto_offset_reset='earliest',  # READ FROM BEGINNING
            enable_auto_commit=False,  # Don't commit offsets
            consumer_timeout_ms=10000,  # 10 second timeout
        )
        
        print("✅ Connected to Kafka!")
        print()
        
        # Get topic partitions and their offsets
        partitions = consumer.partitions_for_topic(settings.SERIES_KAFKA_TOPIC)
        if partitions:
            print(f"Topic has {len(partitions)} partition(s): {partitions}")
            
            # Check beginning and end offsets
            topic_partitions = [TopicPartition(settings.SERIES_KAFKA_TOPIC, p) for p in partitions]
            beginning = consumer.beginning_offsets(topic_partitions)
            end = consumer.end_offsets(topic_partitions)
            
            total_messages = 0
            for tp in topic_partitions:
                begin_offset = beginning.get(tp, 0)
                end_offset = end.get(tp, 0)
                partition_messages = end_offset - begin_offset
                total_messages += partition_messages
                print(f"  Partition {tp.partition}: offsets {begin_offset} -> {end_offset} ({partition_messages} messages)")
            
            print()
            print(f"📊 Total messages in topic: {total_messages}")
            print()
        else:
            print("⚠️ No partitions found for topic!")
            print("This could mean the topic doesn't exist or credentials are wrong.")
            consumer.close()
            return
        
        if total_messages == 0:
            print("❌ No messages in topic!")
            print()
            print("This means Series is NOT publishing messages to this Kafka topic.")
            print("Possible causes:")
            print("  1. Your phone number isn't registered as a participant")
            print("  2. Series Kafka credentials don't match your team")
            print("  3. Series isn't configured to publish to Kafka for your team")
            print()
            print("Check your Series dashboard or contact Series support.")
            consumer.close()
            return
        
        # Read messages
        print("Reading messages (newest 10 shown)...")
        print("-" * 60)
        
        messages = []
        try:
            for message in consumer:
                messages.append(message)
                # Only keep last 100 to avoid memory issues
                if len(messages) > 100:
                    messages = messages[-100:]
        except StopIteration:
            pass  # Timeout reached
        
        # Show newest messages
        recent_messages = messages[-10:] if len(messages) > 10 else messages
        
        for msg in recent_messages:
            print()
            print(f"📨 Message at partition={msg.partition}, offset={msg.offset}")
            print(f"   Timestamp: {datetime.fromtimestamp(msg.timestamp/1000) if msg.timestamp else 'N/A'}")
            
            value = msg.value
            event_type = value.get('event_type', 'unknown')
            print(f"   Event Type: {event_type}")
            
            if event_type == 'message.received':
                data = value.get('data', {})
                print(f"   From: {data.get('from_phone', 'N/A')}")
                print(f"   Text: {data.get('text', 'N/A')[:50]}...")
            elif event_type in ('typing_indicator.received', 'typing_indicator.removed'):
                data = value.get('data', {})
                print(f"   Chat: {data.get('chat_id', 'N/A')}")
            else:
                # Show raw for unknown events
                print(f"   Raw: {json.dumps(value)[:200]}...")
        
        print()
        print("-" * 60)
        print(f"✅ Found {len(messages)} message(s) in topic")
        
        if messages:
            print()
            print("Messages ARE being published to Kafka!")
            print("If the worker isn't seeing them, try:")
            print("  1. Restart the worker and send a NEW message")
            print("  2. The worker uses 'latest' offset, so it only sees new messages")
        
        consumer.close()
        
    except KafkaError as e:
        print(f"❌ Kafka Error: {e}")
        print()
        print("Check your Kafka credentials and network connectivity.")
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()

