#!/usr/bin/env python3
"""
Test script to send a challenge link to our number via iMessage.

This creates a challenge session and actually sends the link through Series.

Usage:
    python test_send_link.py
    python test_send_link.py --ngrok-url https://abc123.ngrok.io
    NGROK_URL=https://abc123.ngrok.io python test_send_link.py
"""

import asyncio
import sys
import os
import json
import argparse
from urllib.parse import urlparse

# Add the backend to the path
backend_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, backend_dir)

# Try to load dotenv if available
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

from src.store.profile_store import ProfileStore
from config.settings import settings
from src.adapters.series_adapter import SeriesAdapter

# Note: This script requires the backend server to be running on localhost:8000
# Make sure to start it with: uvicorn src.api.webhook_server:app --reload


def replace_url_with_ngrok(original_url: str, ngrok_url: str) -> str:
    """
    Replace localhost URL with ngrok URL.
    
    Example:
        http://localhost:5173/challenge/abc123 -> https://abc123.ngrok.io/challenge/abc123
    """
    # Parse the original URL
    parsed = urlparse(original_url)
    
    # Extract the path (e.g., /challenge/abc123)
    path = parsed.path
    
    # Ensure ngrok URL doesn't have trailing slash
    ngrok_base = ngrok_url.rstrip('/')
    
    # Construct new URL
    new_url = f"{ngrok_base}{path}"
    
    return new_url


async def test_send_link_to_our_number(ngrok_url: str | None = None):
    """Create a challenge session and send the link to our number via iMessage."""
    print("=" * 60)
    print("Testing Send Link to Our Number")
    print("=" * 60)
    
    # Step 1: Get profiles
    print("\n1️⃣ Loading profiles...")
    
    profile_store = ProfileStore(settings)
    
    # Our number (Alex Lazarev)
    our_phone = "+13477919004"
    our_profile = profile_store.get(our_phone)
    if not our_profile:
        print(f"❌ Our profile not found: {our_phone}")
        return
    
    # Alice Chen is the match
    match_phone = "+15551234567"
    matched_profile_obj = profile_store.get(match_phone)
    if not matched_profile_obj:
        print(f"❌ Match profile not found: {match_phone}")
        print(f"   Available profiles: {[p.phone for p in profile_store.list_all()]}")
        return
    
    matched_profile = matched_profile_obj.to_store_dict()
    
    print(f"   ✅ Using profiles:")
    print(f"   Our Number: {our_profile.name} ({our_phone})")
    print(f"   Match: {matched_profile_obj.name} ({match_phone})")
    
    # Step 2: Create challenge session
    print("\n2️⃣ Creating challenge session...")
    
    try:
        import httpx
        print("   📡 Calling backend API: POST /api/aria/create-challenge-session")
        print("   🤖 Enabling AI mode: Alice Chen (match) will be controlled by AI")
        async with httpx.AsyncClient(base_url="https://hi.ngrok.app", timeout=30.0) as client:
            response = await client.post(
                "/api/aria/create-challenge-session",
                json={
                    "requester_phone": our_phone,
                    "matched_profile": matched_profile,
                    "context": "Test: Sending challenge link to our number",
                    "ai_mode_enabled": True,  # Enable AI mode for demo
                    "ai_participant": "b"  # Alice Chen (match) is the AI participant
                }
            )
            response.raise_for_status()
            session_data = response.json()
        
        session_id = session_data["session_id"]
        challenge_url = session_data["frontend_url"]
        challenge = session_data["challenge"]
        
        # Replace with ngrok URL if provided
        if ngrok_url:
            challenge_url = replace_url_with_ngrok(challenge_url, ngrok_url)
            print(f"   🔗 Using ngrok URL: {ngrok_url}")
        
        print(f"   ✅ Challenge session created!")
        print(f"   Session ID: {session_id}")
        print(f"   Challenge URL: {challenge_url}")
        print(f"   Challenge Title: {challenge.get('title', 'N/A')}")
        print(f"   Time Limit: {challenge.get('time_limit_seconds', 'N/A')} seconds")
        
    except Exception as e:
        print(f"   ❌ Error creating challenge session: {e}")
        import traceback
        traceback.print_exc()
        return
    
    # Step 3: Send the link via iMessage
    print("\n3️⃣ Sending challenge link via iMessage...")
    
    try:
        adapter = SeriesAdapter()
        
        # Find or create chat with our number
        chat = await adapter.find_chat(phone_number=our_phone)
        
        if not chat or not chat.get("id"):
            # Create new chat
            print(f"   📱 Creating new chat with {our_phone}")
            message = (
                f"🎯 Collaboration Challenge Ready!\n\n"
                f"Challenge: {challenge.get('title', 'Collaboration Challenge')}\n"
                f"Time Limit: {challenge.get('time_limit_seconds', 300)} seconds\n\n"
                f"👉 Start here: {challenge_url}\n\n"
                f"💡 Tip: Open the link to begin collaborating in real-time!"
            )
            chat = await adapter.create_chat(
                phone_numbers=[our_phone],
                message=message
            )
            chat_id = chat.get("data", {}).get("id") if chat.get("data") else chat.get("id")
            print(f"   ✅ Created new chat (ID: {chat_id})")
        else:
            chat_id = chat.get("id")
            # Send message to existing chat
            print(f"   📱 Found existing chat (ID: {chat_id})")
            message = (
                f"🎯 Collaboration Challenge Ready!\n\n"
                f"Challenge: {challenge.get('title', 'Collaboration Challenge')}\n"
                f"Time Limit: {challenge.get('time_limit_seconds', 300)} seconds\n\n"
                f"👉 Start here: {challenge_url}\n\n"
                f"💡 Tip: Open the link to begin collaborating in real-time!"
            )
            await adapter.send_message(chat_id=chat_id, message=message)
            print(f"   ✅ Sent message to existing chat")
        
        print(f"   ✅ Successfully sent challenge link to {our_phone} via iMessage!")
        
        # Close adapter
        await adapter.close()
        
    except Exception as e:
        print(f"   ❌ Error sending message via iMessage: {e}")
        import traceback
        traceback.print_exc()
        return
    
    # Step 4: Show summary
    print("\n4️⃣ Summary:")
    print("-" * 60)
    print(f"Session ID: {session_id}")
    print(f"Challenge URL: {challenge_url}")
    print(f"Sent to: {our_phone} ({our_profile.name})")
    print(f"Match: {matched_profile_obj.name}")
    print(f"Challenge: {challenge.get('title', 'N/A')}")
    print("-" * 60)
    
    print("\n" + "=" * 60)
    print("✅ Test Complete! Check your iMessage!")
    print("=" * 60)
    print(f"\nTo test the frontend, open: {challenge_url}")
    print(f"Or navigate to: http://localhost:5173/challenge/{session_id}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Send challenge link to our number via iMessage")
    parser.add_argument(
        "--ngrok-url",
        type=str,
        help="Ngrok URL to use for frontend (e.g., https://abc123.ngrok.io). Can also be set via NGROK_URL env var.",
        default=None
    )
    args = parser.parse_args()
    
    # Get ngrok URL from command line arg, environment variable, or use default
    ngrok_url = args.ngrok_url or os.getenv("NGROK_URL") or "https://add.ngrok.app"
    
    if ngrok_url:
        print(f"🔗 Using ngrok URL: {ngrok_url}")
    
    asyncio.run(test_send_link_to_our_number(ngrok_url=ngrok_url))

