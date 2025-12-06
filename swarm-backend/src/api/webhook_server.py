"""
FastAPI Webhook Server

Receives inbound webhooks from Series iMessage API, detects intro requests,
and publishes events to Kafka for processing by the Swarm Engine.

Note: For production, use the SeriesKafkaConsumer (src/events/series_consumer.py)
instead of webhooks. This server is primarily for local testing and development.
"""

import logging
from datetime import datetime
from typing import Any
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, HTTPException, Header
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware

import sys
sys.path.insert(0, '/Users/user/series_hackathon/swarm-backend')
from config.settings import settings
from src.adapters.intro_detector import detect_intro_request, IntroRequestResult
from src.events.kafka_producer import publish_intro_request, close_producer
from src.api.aria_api import router as aria_router

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Manage application lifecycle."""
    logger.info("Starting Swarm webhook server...")
    yield
    logger.info("Shutting down webhook server...")
    close_producer()


app = FastAPI(
    title="Swarm Backend Webhook Server",
    description="Receives iMessage webhooks and processes intro requests",
    version="1.0.0",
    lifespan=lifespan
)

# Add CORS middleware for React frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173", 
        "http://localhost:3000",
        "https://add.ngrok.app",  # Frontend ngrok URL
        "https://hi.ngrok.app",  # Backend ngrok URL (for direct API access)
    ],
    allow_origin_regex=r"https://.*\.ngrok\.(app|io)",  # Allow any ngrok domain
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount ARIA API router
app.include_router(aria_router)


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    from datetime import timezone
    return {
        "status": "healthy",
        "service": "swarm-webhook-server",
        "timestamp": datetime.now(timezone.utc).isoformat()
    }


@app.get("/")
async def root():
    """Root endpoint with API info."""
    return {
        "service": "Swarm Backend Webhook Server",
        "version": "1.0.0",
        "endpoints": {
            "webhook": "POST /webhooks/series",
            "health": "GET /health"
        }
    }


@app.post("/webhooks/series")
async def handle_series_webhook(request: Request):
    """
    Handle inbound webhooks from Series iMessage API.
    
    Note: Series uses Kafka for event delivery, not HTTP webhooks.
    This endpoint is for local testing and development.
    
    Supported events:
    - message.received: New inbound message
    - reaction.added: Reaction added to a message
    """
    # Parse payload
    try:
        payload = await request.json()
    except Exception as e:
        logger.error(f"Failed to parse webhook payload: {e}")
        raise HTTPException(status_code=400, detail="Invalid JSON payload")
    
    event_type = payload.get("event_type")
    logger.info(f"Received webhook event: {event_type}")
    
    # Route based on event type
    if event_type == "message.received":
        await process_inbound_message(payload)
    elif event_type == "reaction.added":
        await process_reaction(payload)
    elif event_type == "message.sent":
        # Acknowledge outbound message confirmations
        logger.debug(f"Message sent confirmation: {payload.get('message', {}).get('id')}")
    else:
        logger.warning(f"Unhandled event type: {event_type}")
    
    return {"status": "ok", "event_type": event_type}


async def process_inbound_message(payload: dict[str, Any]):
    """
    Process an inbound message and check if it's an intro request.
    
    Args:
        payload: Webhook payload containing message data
    """
    message = payload.get("message", {})
    chat_id = payload.get("chat_id")
    
    message_id = message.get("id")
    message_body = message.get("body", "")
    sender_phone = message.get("from")
    timestamp = message.get("created_at")
    
    logger.info(f"Processing message {message_id} from {sender_phone}")
    
    if not message_body:
        logger.debug("Empty message body, skipping")
        return
    
    # Check for YES response to challenge prompt
    message_upper = message_body.strip().upper()
    if message_upper in ["YES", "Y", "OK", "SURE", "LET'S DO IT", "START", "LET'S GO"]:
        # This might be a response to a challenge prompt
        logger.info(f"Potential YES response detected: {message_id}")
        
        # Look up pending match requests for this user
        from src.events.match_consumer import _pending_match_requests, clear_pending_match_request
        
        # Find most recent pending match request for this requester
        pending_request = None
        for req_id, req_data in _pending_match_requests.items():
            if req_data.get("requester_phone") == sender_phone:
                pending_request = (req_id, req_data)
                break
        
        if pending_request:
            req_id, req_data = pending_request
            logger.info(f"Found pending match request: {req_id}")
            
            try:
                # Create challenge session
                import httpx
                async with httpx.AsyncClient() as client:
                    response = await client.post(
                        f"http://localhost:8000/api/aria/create-challenge-session",
                        json={
                            "requester_phone": sender_phone,
                            "matched_profile": req_data["matched_profile"],
                            "context": f"Match request: {req_data.get('match_criteria', 'unknown')}"
                        }
                    )
                    response.raise_for_status()
                    session_data = response.json()
                    
                    # Send challenge link via iMessage
                    from src.adapters.series_adapter import get_series_adapter
                    adapter = get_series_adapter()
                    
                    chat = await adapter.find_chat(phone_number=sender_phone)
                    if chat:
                        chat_id = chat.get("id")
                        message = (
                            f"Great! Here's your collaboration challenge:\n\n"
                            f"{session_data['frontend_url']}\n\n"
                            f"Click the link to start!"
                        )
                        await adapter.send_message(chat_id=chat_id, message=message)
                        logger.info(f"Sent challenge link to {sender_phone}")
                    
                    # Clear pending request
                    clear_pending_match_request(req_id)
            except Exception as e:
                logger.error(f"Error creating challenge session: {e}", exc_info=True)
        else:
            logger.debug(f"No pending match request found for {sender_phone}")
    
    # Detect intro request
    detection_result = await detect_intro_request(
        message_body,
        use_openai_fallback=True
    )
    
    if detection_result.is_intro_request:
        logger.info(
            f"Intro request detected! "
            f"Method: {detection_result.detection_method}, "
            f"Confidence: {detection_result.confidence:.2f}, "
            f"Candidate: {detection_result.candidate_name or detection_result.candidate_phone}"
        )
        
        # Publish to Kafka
        success = publish_intro_request(
            requester_phone=sender_phone,
            candidate_phone=detection_result.candidate_phone or "",
            message_id=message_id,
            chat_id=chat_id,
            context=detection_result.context or message_body,
            timestamp=timestamp
        )
        
        if success:
            logger.info(f"Intro request published to Kafka: {message_id}")
        else:
            logger.error(f"Failed to publish intro request: {message_id}")
        return
    
    # Detect match request
    from src.adapters.intro_detector import detect_match_request
    from src.events.kafka_producer import publish_match_request
    
    match_result = await detect_match_request(
        message_body,
        use_openai_fallback=True
    )
    
    if match_result.is_match_request:
        logger.info(
            f"Match request detected! "
            f"Method: {match_result.detection_method}, "
            f"Confidence: {match_result.confidence:.2f}, "
            f"Criteria: {match_result.match_criteria}"
        )
        
        # Publish to Kafka
        success = publish_match_request(
            requester_phone=sender_phone,
            match_criteria=match_result.match_criteria or "someone",
            message_id=message_id,
            chat_id=chat_id,
            context=match_result.context or message_body,
            timestamp=timestamp
        )
        
        if success:
            logger.info(f"Match request published to Kafka: {message_id}")
        else:
            logger.error(f"Failed to publish match request: {message_id}")
    else:
        logger.debug(f"Not a match request: {message_id}")


async def process_reaction(payload: dict[str, Any]):
    """
    Process a reaction event.
    
    Could be used for opt-in confirmations (e.g., thumbs up to accept intro).
    
    Args:
        payload: Webhook payload containing reaction data
    """
    reaction = payload.get("reaction", {})
    message_id = payload.get("message_id")
    reaction_type = reaction.get("type")
    
    logger.info(f"Reaction received: {reaction_type} on message {message_id}")
    
    # TODO: Handle opt-in confirmations via reactions
    # For example, if a candidate gives a thumbs up to an intro proposal


# Error handler
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """Global exception handler."""
    logger.error(f"Unhandled exception: {exc}", exc_info=True)
    return JSONResponse(
        status_code=500,
        content={"error": "Internal server error", "detail": str(exc)}
    )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "webhook_server:app",
        host="0.0.0.0",
        port=8000,
        reload=True
    )

