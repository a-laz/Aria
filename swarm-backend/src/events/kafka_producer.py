"""
Kafka Producer Module

Publishes events to Kafka topic for processing by the Swarm Engine.
Supports both local Docker Kafka and Confluent Cloud via settings.
"""

import json
import logging
from typing import Any
from kafka import KafkaProducer
from kafka.errors import KafkaError

import sys
sys.path.insert(0, '/Users/user/series_hackathon/swarm-backend')
from config.settings import settings

logger = logging.getLogger(__name__)

# Global producer instance (lazy initialization)
_producer: KafkaProducer | None = None
_producer_available: bool | None = None  # None = not yet checked


def _get_producer() -> KafkaProducer | None:
    """
    Get or create the Kafka producer instance.
    
    Uses Series Kafka (cloud) if available, otherwise falls back to internal Kafka.
    
    Returns None if Kafka is unavailable or disabled (graceful degradation).
    """
    global _producer, _producer_available
    
    # Skip if producer disabled via settings
    if not settings.KAFKA_PRODUCER_ENABLED:
        return None
    
    # If we already know Kafka is unavailable, don't retry
    if _producer_available is False:
        return None
    
    if _producer is None:
        try:
            # Use Series Kafka (cloud) if available, otherwise use internal Kafka
            use_series_kafka = bool(settings.SERIES_KAFKA_BOOTSTRAP_SERVERS)
            
            if use_series_kafka:
                kafka_config = settings.get_series_kafka_config()
                bootstrap_servers = settings.SERIES_KAFKA_BOOTSTRAP_SERVERS
                logger.info("Using Series Kafka (cloud) for producer")
            else:
                kafka_config = settings.get_kafka_config()
                bootstrap_servers = settings.KAFKA_BOOTSTRAP_SERVERS
                logger.info("Using internal Kafka for producer")
            
            _producer = KafkaProducer(
                **kafka_config,
                value_serializer=lambda v: json.dumps(v, default=str).encode('utf-8'),
                key_serializer=lambda k: k.encode('utf-8') if k else None,
                acks='all',  # Wait for all replicas
                retries=3,
                retry_backoff_ms=500,
            )
            _producer_available = True
            logger.info(f"Kafka producer initialized for {bootstrap_servers}")
        except Exception as e:
            _producer_available = False
            logger.warning(f"Kafka unavailable (this is OK if not using Kafka): {e}")
            return None
    
    return _producer


def publish_event(event: dict[str, Any], key: str | None = None) -> bool:
    """
    Publish an event to the Kafka topic.
    
    Args:
        event: Event dictionary to publish
        key: Optional partition key (e.g., requester_phone for ordering)
    
    Returns:
        True if successful, False otherwise (including when Kafka unavailable)
    """
    try:
        producer = _get_producer()
        
        # Gracefully handle when Kafka is unavailable
        if producer is None:
            logger.debug(f"Skipping event publish (Kafka unavailable): type={event.get('type')}")
            return False
        
        # Use SERIES_KAFKA_TOPIC for match events, otherwise use KAFKA_TOPIC
        event_type = event.get("type", "")
        topic = settings.SERIES_KAFKA_TOPIC if event_type in ("match_request", "match_found") else settings.KAFKA_TOPIC
        
        future = producer.send(
            topic,
            value=event,
            key=key
        )
        # Block until sent (with timeout)
        record_metadata = future.get(timeout=10)
        
        logger.info(
            f"Event published: type={event.get('type')}, "
            f"topic={record_metadata.topic}, "
            f"partition={record_metadata.partition}, "
            f"offset={record_metadata.offset}"
        )
        return True
        
    except KafkaError as e:
        logger.warning(f"Failed to publish event (non-critical): {e}")
        return False
    except Exception as e:
        logger.warning(f"Event publish error (non-critical): {e}")
        return False


async def publish_event_async(event: dict[str, Any], key: str | None = None) -> bool:
    """
    Async wrapper for publish_event.
    
    Note: kafka-python is synchronous, so this just wraps the sync call.
    For true async, consider using aiokafka in production.
    """
    return publish_event(event, key)


def publish_intro_request(
    requester_phone: str,
    candidate_phone: str,
    message_id: str,
    chat_id: str,
    context: str | None = None,
    timestamp: str | None = None
) -> bool:
    """
    Convenience method to publish an intro request event.
    
    Args:
        requester_phone: Phone number of person requesting intro
        candidate_phone: Phone number of person to be introduced
        message_id: Original message ID from Series
        chat_id: Chat ID from Series
        context: Optional context about the intro request
        timestamp: ISO timestamp of the request
    """
    from datetime import datetime, timezone
    
    event = {
        "type": "intro_request",
        "requester_phone": requester_phone,
        "candidate_phone": candidate_phone,
        "message_id": message_id,
        "chat_id": chat_id,
        "context": context,
        "timestamp": timestamp or datetime.now(timezone.utc).isoformat()
    }
    
    # Use requester phone as key for ordering
    return publish_event(event, key=requester_phone)


def publish_decision(
    intro_request_id: str,
    requester_phone: str,
    candidate_phone: str,
    approved: bool,
    reasoning: dict[str, Any] | None = None,
    suggested_message: str | None = None,
    agent_scores: dict[str, float] | None = None,
    timestamp: str | None = None
) -> bool:
    """
    Publish a decision event from the SwarmEngine.
    
    Args:
        intro_request_id: ID of the original intro request
        requester_phone: Phone number of requester
        candidate_phone: Phone number of candidate
        approved: Final decision: approved or denied
        reasoning: Aggregated reasoning from all agents
        suggested_message: Intro message to send if approved
        agent_scores: Scores from each agent
        timestamp: ISO timestamp of the decision
    
    Returns:
        True if successful, False otherwise
    """
    from datetime import datetime, timezone
    import uuid
    
    event = {
        "type": "decision",
        "event_id": str(uuid.uuid4()),
        "intro_request_id": intro_request_id,
        "requester_phone": requester_phone,
        "candidate_phone": candidate_phone,
        "approved": approved,
        "reasoning": reasoning or {},
        "suggested_message": suggested_message,
        "agent_scores": agent_scores or {},
        "timestamp": timestamp or datetime.now(timezone.utc).isoformat()
    }
    
    # Use intro_request_id as key for ordering related events
    return publish_event(event, key=intro_request_id)


def publish_audit(
    intro_request_id: str,
    action: str,
    actor: str,
    details: dict[str, Any] | None = None,
    intro_request: dict[str, Any] | None = None,
    agent_results: dict[str, Any] | None = None,
    final_decision: bool | None = None,
    timestamp: str | None = None
) -> bool:
    """
    Publish an audit event for the Swarm Council UI.
    
    Args:
        intro_request_id: ID of the related intro request
        action: Action being audited (e.g., 'request_received', 'agent_voted', 'decision_made')
        actor: Who performed the action (e.g., 'webhook', 'value_agent', 'broker')
        details: Additional details about the action
        intro_request: Full intro request data if relevant
        agent_results: Agent results if relevant
        final_decision: Final decision if this is a decision audit
        timestamp: ISO timestamp of the audit event
    
    Returns:
        True if successful, False otherwise
    """
    from datetime import datetime, timezone
    import uuid
    
    event = {
        "type": "audit",
        "event_id": str(uuid.uuid4()),
        "intro_request_id": intro_request_id,
        "action": action,
        "actor": actor,
        "details": details or {},
        "intro_request": intro_request,
        "agent_results": agent_results,
        "final_decision": final_decision,
        "timestamp": timestamp or datetime.now(timezone.utc).isoformat()
    }
    
    # Use intro_request_id as key for ordering related events
    return publish_event(event, key=intro_request_id)


def publish_opt_in_reply(
    intro_request_id: str,
    candidate_phone: str,
    opted_in: bool,
    response_method: str = "message",
    response_content: str | None = None,
    timestamp: str | None = None
) -> bool:
    """
    Publish an opt-in reply event from a candidate.
    
    Args:
        intro_request_id: ID of the original intro request
        candidate_phone: Phone number of the candidate
        opted_in: Whether the candidate opted in
        response_method: How they responded: 'message' or 'reaction'
        response_content: The actual response text or reaction type
        timestamp: ISO timestamp of the reply
    
    Returns:
        True if successful, False otherwise
    """
    from datetime import datetime, timezone
    import uuid
    
    event = {
        "type": "opt_in_reply",
        "event_id": str(uuid.uuid4()),
        "intro_request_id": intro_request_id,
        "candidate_phone": candidate_phone,
        "opted_in": opted_in,
        "response_method": response_method,
        "response_content": response_content,
        "timestamp": timestamp or datetime.now(timezone.utc).isoformat()
    }
    
    # Use candidate phone as key for ordering
    return publish_event(event, key=candidate_phone)


def publish_vote(
    intro_request_id: str,
    agent_name: str,
    score: float,
    reasoning: str,
    approved: bool,
    timestamp: str | None = None
) -> bool:
    """
    Publish a vote event from an agent.
    
    Args:
        intro_request_id: ID of the intro request being evaluated
        agent_name: Name of the voting agent
        score: Score from 0-100
        reasoning: Reasoning for the vote
        approved: Whether the agent approves
        timestamp: ISO timestamp of the vote
    
    Returns:
        True if successful, False otherwise
    """
    from datetime import datetime, timezone
    import uuid
    
    event = {
        "type": "vote",
        "event_id": str(uuid.uuid4()),
        "intro_request_id": intro_request_id,
        "agent_name": agent_name,
        "score": score,
        "reasoning": reasoning,
        "approved": approved,
        "timestamp": timestamp or datetime.now(timezone.utc).isoformat()
    }
    
    # Use intro_request_id as key for ordering related events
    return publish_event(event, key=intro_request_id)


def publish_match_request(
    requester_phone: str,
    match_criteria: str,
    message_id: str,
    chat_id: str,
    context: str | None = None,
    timestamp: str | None = None
) -> bool:
    """
    Convenience method to publish a match request event.
    
    Args:
        requester_phone: Phone number of person requesting match
        match_criteria: What they're looking for (e.g., "product lead", "engineer")
        message_id: Original message ID from Series
        chat_id: Chat ID from Series
        context: Optional context about the match request
        timestamp: ISO timestamp of the request
    """
    from datetime import datetime, timezone
    
    event = {
        "type": "match_request",
        "requester_phone": requester_phone,
        "match_criteria": match_criteria,
        "message_id": message_id,
        "chat_id": chat_id,
        "context": context,
        "timestamp": timestamp or datetime.now(timezone.utc).isoformat()
    }
    
    # Use requester phone as key for ordering
    return publish_event(event, key=requester_phone)


def publish_match_found(
    match_request_id: str,
    requester_phone: str,
    matched_profile: dict[str, Any],
    match_score: float,
    challenge_ready: bool = True,
    timestamp: str | None = None
) -> bool:
    """
    Convenience method to publish a match found event.
    
    Args:
        match_request_id: ID of the original match request event
        requester_phone: Phone number of original requester
        matched_profile: Profile data of the matched user
        match_score: Relevance score (0-100)
        challenge_ready: Whether challenge can be generated
        timestamp: ISO timestamp of the match
    """
    from datetime import datetime, timezone
    
    event = {
        "type": "match_found",
        "match_request_id": match_request_id,
        "requester_phone": requester_phone,
        "matched_profile": matched_profile,
        "match_score": match_score,
        "challenge_ready": challenge_ready,
        "timestamp": timestamp or datetime.now(timezone.utc).isoformat()
    }
    
    # Use match_request_id as key for ordering related events
    return publish_event(event, key=match_request_id)


def close_producer():
    """Close the producer connection gracefully."""
    global _producer, _producer_available
    if _producer is not None:
        try:
            _producer.flush()
            _producer.close()
        except Exception as e:
            logger.warning(f"Error closing Kafka producer: {e}")
        finally:
            _producer = None
            _producer_available = None
            logger.info("Kafka producer closed")
