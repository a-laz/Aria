#!/usr/bin/env python3
"""
Demo Flow Script - Standalone demo that works every time

This script creates a complete demo flow for video recordings:
1. Creates a challenge session with demo profiles
2. Sends the challenge link via iMessage
3. Works independently of Kafka/match worker

Usage:
    python tests/demo_flow.py --phone +13477919004 --ngrok-url https://add.ngrok.app

Or set environment variables:
    export NGROK_URL=https://add.ngrok.app
    export DEMO_PHONE=+13477919004
    python tests/demo_flow.py
"""

import os
import sys
import asyncio
import argparse
import logging
from pathlib import Path

# Add the backend to the path
backend_dir = Path(__file__).parent.parent
sys.path.insert(0, str(backend_dir))

from dotenv import load_dotenv
load_dotenv()

import httpx
from src.adapters.series_adapter import SeriesAdapter

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Demo profiles (always the same for consistent demos)
DEMO_PROFILE_A = {
    "phone": "+13477919004",
    "name": "Alex Lazarev",
    "bio": "Builder and hackathon enthusiast. Interested in AI, startups, and connecting with innovators.",
    "interests": ["AI", "startups", "hackathons", "product development", "technology"],
    "values": ["innovation", "collaboration", "learning", "building"],
    "intro_preferences": {
        "receive_intros": True,
        "preferred_topics": ["AI", "startups", "technology"],
        "max_intros_per_week": 10
    }
}

DEMO_PROFILE_B = {
    "phone": "+15163756114",
    "name": "Alice Chen",
    "bio": "Product manager at a Series B startup. Passionate about building user-centric products.",
    "interests": ["product management", "AI/ML", "startups", "user research", "design thinking"],
    "values": ["innovation", "collaboration", "user-centricity", "transparency"],
    "intro_preferences": {
        "receive_intros": True,
        "preferred_topics": ["product", "AI", "startups"],
        "max_intros_per_week": 5
    }
}


async def create_demo_challenge_session(
    base_url: str,
    requester_phone: str,
    ngrok_url: str
) -> dict:
    """
    Create a challenge session via the API.
    
    Args:
        base_url: Backend API base URL
        requester_phone: Phone number to send the challenge to
        ngrok_url: Ngrok URL for the frontend
        
    Returns:
        Session data with session_id and frontend_url
    """
    async with httpx.AsyncClient(timeout=90.0) as client:
        # Create challenge session request
        request_data = {
            "requester_phone": requester_phone,
            "matched_profile": DEMO_PROFILE_B,
            "context": "Demo flow - reliable challenge generation",
            "ai_mode_enabled": True,  # Disable AI mode for demo
            "ai_participant": "b"
        }
        
        logger.info(f"Creating challenge session via {base_url}/api/aria/create-challenge-session")
        logger.info(f"  Requester: {requester_phone}")
        logger.info(f"  Matched Profile: {DEMO_PROFILE_B['name']}")
        
        response = await client.post(
            f"{base_url}/api/aria/create-challenge-session",
            json=request_data,
            headers={"Content-Type": "application/json"}
        )
        
        if response.status_code != 200:
            logger.error(f"Failed to create challenge session: {response.status_code}")
            logger.error(f"Response: {response.text}")
            raise Exception(f"Failed to create challenge session: {response.status_code}")
        
        session_data = response.json()
        session_id = session_data["session_id"]
        
        # Replace frontend URL with ngrok URL if provided
        if ngrok_url:
            frontend_url = f"{ngrok_url.rstrip('/')}/challenge/{session_id}"
            logger.info(f"Using ngrok URL: {frontend_url}")
        else:
            frontend_url = session_data.get("frontend_url", f"http://localhost:5173/challenge/{session_id}")
        
        logger.info(f"✅ Created challenge session: {session_id}")
        logger.info(f"   Frontend URL: {frontend_url}")
        
        return {
            "session_id": session_id,
            "frontend_url": frontend_url,
            "challenge": session_data.get("challenge", {})
        }


async def send_challenge_link(
    phone_number: str,
    challenge_url: str,
    matched_profile: dict
) -> None:
    """
    Send the challenge link via iMessage using SeriesAdapter.
    
    Args:
        phone_number: Phone number to send to
        challenge_url: Full URL to the challenge
        matched_profile: Profile of the matched person
    """
    logger.info(f"Sending challenge link to {phone_number} via iMessage...")
    
    adapter = SeriesAdapter()
    
    # Find or create chat
    chat = await adapter.find_chat(phone_number=phone_number)
    chat_id = None
    
    # Format the initial match message first
    matched_name = matched_profile.get("name", "Your match")
    matched_bio = matched_profile.get("bio", "")
    matched_role = matched_profile.get("role", "")
    matched_company = matched_profile.get("company", "")
    
    message_parts = [
        f"Found a match! {matched_name}",
    ]
    
    if matched_role:
        if matched_company:
            message_parts.append(f"{matched_role} at {matched_company}")
        else:
            message_parts.append(matched_role)
    
    if matched_bio:
        message_parts.append("")
        message_parts.append(matched_bio)
    
    message_parts.extend([
        "",
        "Would you like to start a collaboration challenge? Reply YES to begin."
    ])
    
    initial_message = "\n".join(message_parts)
    
    if chat and chat.get("id"):
        chat_id = chat["id"]
        logger.info(f"Found existing chat: {chat_id}")
        # Send initial match message to existing chat
        await adapter.send_message(chat_id=chat_id, message=initial_message)
    else:
        # Create new chat with the initial message
        chat = await adapter.create_chat(
            phone_numbers=[phone_number],
            message=initial_message
        )
        if chat and chat.get("id"):
            chat_id = chat["id"]
            logger.info(f"Created new chat: {chat_id}")
        elif chat and chat.get("data") and chat["data"].get("id"):
            chat_id = chat["data"]["id"]
            logger.info(f"Created new chat: {chat_id}")
        else:
            raise Exception("Could not find or create chat")
    
    if not chat_id:
        raise Exception("Could not find or create chat")
    logger.info(f"✅ Sent match notification to {phone_number}")
    
    # Wait a moment (simulate user responding YES)
    logger.info("⏳ Waiting 4 seconds before sending challenge link...")
    await asyncio.sleep(4)
    
    # Send challenge link
    challenge_message = (
        f"Great! Here's your collaboration challenge:\n\n"
        f"{challenge_url}\n\n"
        f"Click the link to start!"
    )
    
    await adapter.send_message(chat_id=chat_id, message=challenge_message)
    logger.info(f"✅ Sent challenge link to {phone_number}")
    logger.info(f"   Challenge URL: {challenge_url}")


async def main():
    """Main demo flow."""
    parser = argparse.ArgumentParser(description="Demo flow script for video recordings")
    parser.add_argument(
        "--phone",
        type=str,
        default=os.getenv("DEMO_PHONE", "+13477919004"),
        help="Phone number to send challenge to (default: from DEMO_PHONE env var or +13477919004)"
    )
    parser.add_argument(
        "--ngrok-url",
        type=str,
        default=os.getenv("NGROK_URL", "https://add.ngrok.app"),
        help="Ngrok URL for frontend (default: from NGROK_URL env var or https://add.ngrok.app)"
    )
    parser.add_argument(
        "--backend-url",
        type=str,
        default=os.getenv("BACKEND_URL", "http://localhost:8000"),
        help="Backend API URL (default: from BACKEND_URL env var or http://localhost:8000)"
    )
    parser.add_argument(
        "--skip-match-message",
        action="store_true",
        help="Skip sending the initial match message (just send challenge link)"
    )
    
    args = parser.parse_args()
    
    logger.info("=" * 60)
    logger.info("DEMO FLOW - Standalone Challenge Generation")
    logger.info("=" * 60)
    logger.info(f"Phone: {args.phone}")
    logger.info(f"Ngrok URL: {args.ngrok_url}")
    logger.info(f"Backend URL: {args.backend_url}")
    logger.info("=" * 60)
    
    try:
        # Step 1: Create challenge session
        logger.info("\n📝 Step 1: Creating challenge session...")
        session_data = await create_demo_challenge_session(
            base_url=args.backend_url,
            requester_phone=args.phone,
            ngrok_url=args.ngrok_url
        )
        
        # Step 2: Send challenge link via iMessage
        logger.info("\n📱 Step 2: Sending challenge link via iMessage...")
        if args.skip_match_message:
            # Just send the challenge link directly
            adapter = SeriesAdapter()
            chat = await adapter.find_chat(phone_number=args.phone)
            chat_id = chat.get("id") if chat else None
            
            challenge_message = (
                f"Great! Here's your collaboration challenge:\n\n"
                f"{session_data['frontend_url']}\n\n"
                f"Click the link to start!"
            )
            
            if chat_id:
                await adapter.send_message(chat_id=chat_id, message=challenge_message)
                logger.info(f"✅ Sent challenge link directly to {args.phone}")
            else:
                # Create new chat with the challenge message
                chat = await adapter.create_chat(
                    phone_numbers=[args.phone],
                    message=challenge_message
                )
                chat_id = chat.get("id") if chat else (chat.get("data", {}).get("id") if chat.get("data") else None)
                if chat_id:
                    logger.info(f"✅ Created chat and sent challenge link to {args.phone}")
                else:
                    raise Exception("Could not create chat or send message")
        else:
            await send_challenge_link(
                phone_number=args.phone,
                challenge_url=session_data["frontend_url"],
                matched_profile=DEMO_PROFILE_B
            )
        
        # Summary
        logger.info("\n" + "=" * 60)
        logger.info("✅ DEMO FLOW COMPLETE")
        logger.info("=" * 60)
        logger.info(f"Session ID: {session_data['session_id']}")
        logger.info(f"Challenge URL: {session_data['frontend_url']}")
        logger.info(f"Challenge Title: {session_data['challenge'].get('title', 'N/A')}")
        logger.info(f"Sent to: {args.phone}")
        logger.info("=" * 60)
        logger.info("\n📹 For your demo video:")
        logger.info(f"   1. Show the iMessage conversation on your phone")
        logger.info(f"   2. Click the challenge link: {session_data['frontend_url']}")
        logger.info(f"   3. The challenge will load in the browser")
        logger.info(f"   4. Complete the challenge to show the full flow")
        logger.info("=" * 60)
        
    except Exception as e:
        logger.error(f"❌ Demo flow failed: {e}", exc_info=True)
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())

