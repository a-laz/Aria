#!/usr/bin/env python3
"""
Test script to simulate what happens when a user sends "Yes" with a pending match.

This simulates the full flow without actually sending messages through Series.
"""

import asyncio
import sys
import os
import json
import uuid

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
from openai import OpenAI

# Note: This script requires the backend server to be running on localhost:8000
# Make sure to start it with: uvicorn src.api.webhook_server:app --reload


async def generate_challenge_direct(profile_a: dict, profile_b: dict, context: str) -> dict:
    """Generate a challenge directly without FastAPI."""
    from src.api.aria_api import CHALLENGE_GENERATION_PROMPT, get_openai_client
    
    # Build prompt
    prompt = CHALLENGE_GENERATION_PROMPT \
        .replace("{{PROFILE_A}}", json.dumps(profile_a, indent=2)) \
        .replace("{{PROFILE_B}}", json.dumps(profile_b, indent=2)) \
        .replace("{{CONTEXT}}", context)
    
    # Call OpenAI
    openai_client = get_openai_client()
    response = openai_client.chat.completions.create(
        model="gpt-4o",
        messages=[{"role": "user", "content": prompt}],
        max_tokens=1500,
        response_format={"type": "json_object"}
    )
    
    # Parse JSON response
    result_text = response.choices[0].message.content.strip()
    challenge = json.loads(result_text)
    
    return challenge


async def test_yes_response_flow():
    """Simulate the full YES response flow."""
    print("=" * 60)
    print("Testing YES Response Flow")
    print("=" * 60)
    
    # Step 1: Create a mock pending match request
    print("\n1️⃣ Creating mock pending match request...")
    
    # Get profiles from ProfileStore
    profile_store = ProfileStore(settings)
    
    # Alex Lazarev is the requester (You)
    requester_phone = "+13477919004"
    requester_profile = profile_store.get(requester_phone)
    if not requester_profile:
        print(f"❌ Requester profile not found: {requester_phone}")
        return
    
    # Alice Chen is the match
    # Note: In profiles.json, Alice Chen is stored under key "+15551234567" (the JSON key is the lookup key)
    match_phone = "+15551234567"  # Use the JSON key from profiles.json
    matched_profile_obj = profile_store.get(match_phone)
    if not matched_profile_obj:
        print(f"❌ Match profile not found: {match_phone}")
        print(f"   Available profiles: {[p.phone for p in profile_store.list_all()]}")
        return
    
    matched_profile = matched_profile_obj.to_store_dict()
    
    print(f"   ✅ Using profiles:")
    print(f"   Requester (You): {requester_profile.name} ({requester_phone})")
    print(f"   Match: {matched_profile_obj.name} ({match_phone})")
    
    # Create a mock match request (simulating what would be in _pending_match_requests)
    match_request_id = "test-match-request-123"
    
    pending_request_data = {
        "requester_phone": requester_phone,
        "matched_profile": matched_profile,
        "match_criteria": "product lead",
        "challenge_ready": True,
        "match_score": 85.0
    }
    
    print(f"   ✅ Mock pending match request created: {match_request_id}")
    print(f"   Match criteria: {pending_request_data['match_criteria']}")
    
    # Step 2: Simulate YES response handling
    print("\n2️⃣ Simulating YES response...")
    print(f"   User sends: 'Yes'")
    print(f"   ✅ Found pending match request: {match_request_id}")
    
    # Step 3: Create challenge session
    print("\n3️⃣ Creating challenge session...")
    
    try:
        # Requester profile already loaded above
        
        # Create challenge session via API (so it's stored in backend)
        import httpx
        print("   📡 Calling backend API: POST /api/aria/create-challenge-session")
        print("   🤖 Enabling AI mode: Alice Chen (match) will be controlled by AI")
        async with httpx.AsyncClient(base_url="http://localhost:8000", timeout=30.0) as client:
            response = await client.post(
                "/api/aria/create-challenge-session",
                json={
                    "requester_phone": requester_phone,
                    "matched_profile": pending_request_data["matched_profile"],
                    "context": f"Match request: {pending_request_data.get('match_criteria', 'unknown')}",
                    "ai_mode_enabled": True,  # Enable AI mode for demo
                    "ai_participant": "b"  # Alice Chen (match) is the AI participant
                }
            )
            response.raise_for_status()
            session_data = response.json()
        
        session_id = session_data["session_id"]
        challenge_url = session_data["frontend_url"]
        challenge = session_data["challenge"]
        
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
    
    # Step 4: Show what message would be sent
    print("\n4️⃣ Message that would be sent via iMessage:")
    print("-" * 60)
    
    message = (
        f"Great! Here's your collaboration challenge:\n\n"
        f"{challenge_url}\n\n"
        f"Click the link to start!"
    )
    
    print(message)
    print("-" * 60)
    
    # Step 5: Show the full message with more details
    print("\n5️⃣ Enhanced message (with challenge details):")
    print("-" * 60)
    
    enhanced_message = (
        f"🎯 Collaboration Challenge Ready!\n\n"
        f"Challenge: {challenge.get('title', 'Collaboration Challenge')}\n"
        f"Time Limit: {challenge.get('time_limit_seconds', 300)} seconds\n\n"
        f"👉 Start here: {challenge_url}\n\n"
        f"💡 Tip: Open the link to begin collaborating in real-time!"
    )
    
    print(enhanced_message)
    print("-" * 60)
    
    # Step 6: Show session details
    print("\n6️⃣ Full Session Details:")
    print("-" * 60)
    print(f"Session ID: {session_id}")
    print(f"Frontend URL: {challenge_url}")
    print(f"Requester Phone: {requester_phone}")
    print(f"Matched Profile: {matched_profile.get('name', 'Unknown')}")
    print(f"Challenge Description: {challenge.get('description', 'N/A')[:100]}...")
    print("-" * 60)
    
    # Step 7: Show session storage info
    print("\n7️⃣ Session Storage Info:")
    print("-" * 60)
    print(f"   Session ID: {session_id}")
    print(f"   Note: In production, this would be stored in _challenge_sessions dict")
    print(f"   The frontend would fetch it from: /api/aria/challenge-session/{session_id}")
    print("-" * 60)
    
    print("\n" + "=" * 60)
    print("✅ Test Complete!")
    print("=" * 60)
    print(f"\nTo test the frontend, open: {challenge_url}")
    print(f"Or navigate to: http://localhost:5173/challenge/{session_id}")


if __name__ == "__main__":
    asyncio.run(test_yes_response_flow())
