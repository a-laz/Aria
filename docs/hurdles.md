# Development Hurdles & Solutions

This document captures technical challenges encountered during development and how they were resolved.

---

## 1. Multiple Kafka Authentications

### Problem
When starting the worker, we saw 8+ "Authenticated as ... via PLAIN" log messages:

```
2025-12-06 00:16:49,820 - aiokafka.conn - INFO - Authenticated as QRHNR6BCKVHD4M3U via PLAIN
2025-12-06 00:16:50,125 - aiokafka.conn - INFO - Authenticated as QRHNR6BCKVHD4M3U via PLAIN
2025-12-06 00:16:50,496 - aiokafka.conn - INFO - Authenticated as QRHNR6BCKVHD4M3U via PLAIN
... (8 times)
```

This looked like a bug - why authenticate multiple times?

### Root Cause
**This is normal Kafka behavior**, not a bug.

Kafka with SASL_SSL authenticates **per-connection**, and each broker requires its own connection:
- Bootstrap server (cluster metadata)
- Group coordinator (consumer group management)
- Partition leaders (one per partition - our topic has 3)

With 3 partitions across multiple brokers + coordinator + metadata = 8 connections = 8 authentications.

### Resolution
No code change needed. This is expected Confluent Cloud behavior.

---

## 2. Kafka Producer Not Needed

### Problem
We had an internal Kafka producer (`kafka_producer.py`) trying to connect to `localhost:9092` with SASL credentials meant for Confluent Cloud. It was also using synchronous `kafka-python` in an async context.

Questions arose:
- Do we need a Kafka producer to send messages?
- Should we have a "Series producer"?

### Root Cause
Misunderstanding of Series architecture:

| Direction | Method |
|-----------|--------|
| **Incoming** (receive iMessages) | Kafka Consumer |
| **Outgoing** (send iMessages) | REST API |

Series chose Kafka for high-volume event streaming (incoming) and REST for actions (outgoing). We're purely a **consumer** of Kafka, never a producer.

### Resolution
Disabled the internal Kafka producer via settings flag:

```python
# config/settings.py
KAFKA_PRODUCER_ENABLED: bool = False  # Set True only if internal Kafka needed

# kafka_producer.py
def _get_producer() -> KafkaProducer | None:
    if not settings.KAFKA_PRODUCER_ENABLED:
        return None
    # ... rest of initialization
```

The `publish_audit()`, `publish_decision()` calls now silently return `False` - no connection attempts.

**Architecture is now:**
```
Series Kafka ──► Consumer ──► Swarm Engine ──► REST API (send messages)
                                   │
                                   └──► UI (direct, in-memory)
```

---

## 3. CrewAI Blocking the Async Event Loop

### Problem
The worker uses async/await throughout, but AI agent processing would freeze the entire system for 10-30+ seconds. No other Kafka messages could be processed during this time.

### Root Cause
CrewAI's `crew.kickoff()` is **synchronous**. Even though our methods were `async def`, the actual call was blocking:

```python
async def _run_value_agent(self, context):
    crew = Crew(agents=[self.value_agent], tasks=[task], ...)
    raw_output = crew.kickoff()  # ← BLOCKING! Freezes event loop
```

The `async def` keyword doesn't magically make synchronous code async - it just allows the function to use `await`.

### Resolution
Wrap synchronous calls in `asyncio.to_thread()` to run them in a thread pool:

```python
import asyncio

async def _run_value_agent(self, context):
    crew = Crew(agents=[self.value_agent], tasks=[task], ...)
    raw_output = await asyncio.to_thread(crew.kickoff)  # ← Non-blocking!
```

Updated all 4 agent methods in `swarm_engine.py`:
- `_run_value_agent()`
- `_run_vibes_agent()`
- `_run_safety_agent()`
- `_run_broker_agent()`

Now the event loop stays responsive while AI agents process in background threads.

---

## 4. Series chat_handles Format Mismatch

### Problem
Messages were being filtered out even though our sender phone was in the chat:

```
FILTERED OUT: +16463769330 not in [{'display_name': 'You', 'identifier': '+16463769330', 'is_me': True}, ...]
```

The phone number IS there (`identifier` field), but it's being filtered out.

### Root Cause
We assumed `chat_handles` was a list of phone strings:
```python
["​+16463769330", "+13477919004"]
```

But Series actually sends a list of **objects**:
```python
[
    {"display_name": "You", "identifier": "+16463769330", "is_me": True},
    {"display_name": "+1 (347) 791-9004", "identifier": "+13477919004", "is_me": False}
]
```

The filter code was doing:
```python
if self.sender_phone in chat_handles:  # String in list of dicts = always False
```

### Resolution
Extract the `identifier` field from each handle object:

```python
phone_numbers = []
for handle in chat_handles:
    if isinstance(handle, dict):
        phone_numbers.append(handle.get("identifier", ""))
    else:
        phone_numbers.append(str(handle))  # Fallback for plain strings

if self.sender_phone in phone_numbers:
    return True
```

---

## 5. Consumer Group Offsets vs "Latest" Offset

### Problem
Worker wasn't receiving messages even though they existed in Kafka. Debug script showed 4 messages, but worker saw none.

### Root Cause
When using a consumer group, Kafka tracks committed offsets. If the group has previously committed offsets, the consumer **resumes from those offsets**, not from "latest".

The `auto_offset_reset: "latest"` setting only applies when there's **no committed offset** for the consumer group. Since our group `team-cg-272c8d347f5446b5a636c447d0a31f0e` had been used before, it had committed offsets pointing to old messages.

### Resolution
Explicitly seek to the end of all assigned partitions after starting:

```python
await self._consumer.start()
assignment = self._consumer.assignment()
if assignment:
    # Seek to end to only read NEW messages
    await self._consumer.seek_to_end()
```

This ensures we only process messages that arrive **after** the consumer starts, regardless of previous committed offsets.

---

## Summary

| Issue | Symptom | Solution |
|-------|---------|----------|
| Multiple Kafka auths | 8+ auth log messages | None needed - normal behavior |
| Unused Kafka producer | Connection errors to localhost | Disabled via `KAFKA_PRODUCER_ENABLED=False` |
| CrewAI blocking | System freezes during AI processing | `asyncio.to_thread(crew.kickoff)` |
| chat_handles format | Messages filtered out incorrectly | Extract `identifier` from handle objects |
| Consumer group offsets | Not receiving messages despite them existing | `await consumer.seek_to_end()` after start |

