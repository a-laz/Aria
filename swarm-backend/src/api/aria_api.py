"""
ARIA AI Engine API

FastAPI router for ARIA challenge generation and chemistry judging endpoints.
Uses OpenAI (gpt-4o) to generate personalized collaboration challenges and judge chemistry.
"""

import logging
import json
import uuid
import os
from pathlib import Path
from typing import Any
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

import sys
sys.path.insert(0, '/Users/user/series_hackathon/swarm-backend')
from config.settings import settings
from openai import OpenAI

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/aria", tags=["aria"])

# Initialize OpenAI client
client = None

# Session storage path (similar to profile store)
# Use absolute path based on backend directory
_backend_dir = Path(__file__).parent.parent.parent
SESSION_STORE_PATH = _backend_dir / "data" / "challenge_sessions.json"

# In-memory store for challenge sessions (loaded from JSON on startup)
_challenge_sessions: dict[str, dict[str, Any]] = {}


def _load_sessions() -> None:
    """Load challenge sessions from JSON file."""
    SESSION_STORE_PATH.parent.mkdir(parents=True, exist_ok=True)
    if SESSION_STORE_PATH.exists():
        try:
            content = SESSION_STORE_PATH.read_text()
            if content.strip():
                loaded_sessions = json.loads(content)
                # Clear and update to ensure we have all sessions from file
                _challenge_sessions.clear()
                _challenge_sessions.update(loaded_sessions)
                logger.info(f"Loaded {len(_challenge_sessions)} challenge sessions from {SESSION_STORE_PATH}")
            else:
                logger.info(f"Session store file is empty, starting with no sessions")
        except json.JSONDecodeError as e:
            logger.warning(f"Failed to parse session store JSON: {e}, starting with no sessions")
            _challenge_sessions.clear()
        except Exception as e:
            logger.error(f"Failed to load sessions from JSON: {e}, starting with no sessions", exc_info=True)
            _challenge_sessions.clear()
    else:
        logger.info(f"Session store file does not exist, starting with no sessions")


def _save_sessions() -> None:
    """Save challenge sessions to JSON file atomically."""
    try:
        SESSION_STORE_PATH.parent.mkdir(parents=True, exist_ok=True)
        
        # Use atomic write: write to temp file, then rename
        temp_path = SESSION_STORE_PATH.with_suffix('.json.tmp')
        json_content = json.dumps(_challenge_sessions, default=str, indent=2)
        temp_path.write_text(json_content)
        
        # Atomic rename (works on Unix/Mac, and Windows if target doesn't exist)
        temp_path.replace(SESSION_STORE_PATH)
        
        logger.info(f"Saved {len(_challenge_sessions)} challenge sessions to {SESSION_STORE_PATH}")
    except Exception as e:
        logger.error(f"Failed to save sessions to JSON: {e}", exc_info=True)


# Load sessions on module import
_load_sessions()

def get_openai_client():
    """Get or create OpenAI client."""
    global client
    if client is None:
        if not settings.OPENAI_API_KEY:
            raise HTTPException(
                status_code=500,
                detail="OPENAI_API_KEY not configured"
            )
        client = OpenAI(api_key=settings.OPENAI_API_KEY)
    return client


# ============================================================================
# PROMPT TEMPLATES
# ============================================================================

CHALLENGE_GENERATION_PROMPT = """You are ARIA, an AI that creates unique collaboration challenges for two people meeting for the first time in a professional networking context.

Your goal: Generate a challenge that can ONLY be solved well by these two specific people working together. The challenge should:

1. Require skills/perspectives from BOTH participants - use their ACTUAL roles, companies, and skills
2. Force genuine collaboration (not parallel work) - they must build on each other's ideas
3. Reveal chemistry (or lack thereof) within 5 minutes
4. Feel playful but substantive - real enough to matter, fun enough to enjoy
5. Have concrete deliverables - not just "discuss" but "design", "outline", "create", "solve"
6. Be SPECIFIC to their backgrounds - reference their actual expertise, not generic tech
7. **CRITICAL: Generate a SPECIFIC startup idea/concept, not a vague "blend of skills"** - The challenge must propose a concrete startup idea (e.g., "a B2B tool for X", "a platform that does Y", "an app that solves Z problem") that leverages both their expertise. The startup idea itself should be specific and concrete, not just "design something that uses both your skills"

<profile_a>
{{PROFILE_A}}
</profile_a>

<profile_b>
{{PROFILE_B}}
</profile_b>

<context>
{{CONTEXT}}
</context>

Generate a challenge in this exact JSON format:

{
  "title": "Short punchy title (2-4 words)",
  "emoji": "Single relevant emoji",
  "prompt": "The challenge instructions (2 sentences max, keep it brief and punchy). DIRECTLY address both by name. Propose a SPECIFIC startup idea/concept (e.g., 'a B2B SaaS tool for X', 'a platform that does Y', 'an app that solves Z problem') that leverages both their expertise. Be SPECIFIC about their roles/skills and how they contribute to THIS specific startup idea. Give them a concrete task. Use action verbs: 'design', 'create', 'build', 'solve', 'outline'. End with 'Together, [specific deliverable]' - make it clear what they need to produce.",
  "why_this_pairing": "One sentence on why this challenge fits THESE two people specifically",
  "time_limit_seconds": 240-360,
  "success_signals": ["3-4 specific behaviors that would indicate good chemistry"],
  "failure_signals": ["2-3 specific behaviors that would indicate poor fit"],
  "judging_weights": {
    "chemistry": 0.0-1.0,
    "collaboration": 0.0-1.0,
    "creativity": 0.0-1.0,
    "substance": 0.0-1.0
  }
}

The weights should sum to 1.0 and reflect what matters most for THIS specific challenge.

CRITICAL RULES:
- Keep it BRIEF - 2 sentences maximum. Get to the point quickly.
- The challenge must feel impossible to complete well without genuine back-and-forth. One person doing all the work should be obvious.
- Use their ACTUAL skills, roles, companies, and backgrounds - don't make it generic
- **MUST propose a SPECIFIC startup idea/concept** - not "design something that blends your skills" but "you're co-founding [specific startup type/idea] that does [specific thing]"
- Give them a concrete task with specific deliverables (e.g., "design the first 3 features", "outline the go-to-market strategy")
- Make it feel like a real problem they could actually solve together, not a theoretical exercise
- Avoid generic tech buzzwords - be specific about what they're building/solving
- The prompt should make it clear what each person's unique contribution should be
- Format: "[Name] and [Name], you're co-founding [SPECIFIC startup idea]. [Name], [your task]. [Name], [your task]. Together, [deliverable]."

BAD EXAMPLE: "Imagine a futuristic B2B SaaS tool that leverages cutting-edge AI to create a breathtaking user experience. Discuss for the next few minutes..."

BAD EXAMPLE: "You and Alice Chen, imagine you're co-founding a startup that blends your unique skills. In the next few minutes, outline a product concept that harnesses the best of both worlds." (Too vague - no specific startup idea)

GOOD EXAMPLE: "Sarah (Product Lead at Stripe) and Marcus (Senior Engineer at Vercel), you're co-founding a developer tool startup that helps teams deploy preview environments automatically. Sarah, design the pricing model. Marcus, architect the core system. Together, outline the first 3 features that would make developers switch."

GOOD EXAMPLE: "Alex (Builder, Hackathon Enthusiast) and Alice Chen (Product Manager at a Series B Startup), you're co-founding a B2B SaaS platform that uses AI to automate customer onboarding for fintech companies. Alex, design the AI workflow. Alice, outline the user research strategy. Together, create the first 3 onboarding steps."

Output ONLY the JSON, no other text."""

CHEMISTRY_JUDGING_PROMPT = """You are ARIA, judging whether two people demonstrated genuine chemistry during a collaboration challenge.

You're not looking for perfection. You're looking for SIGNAL:

- Did they build on each other's ideas?
- Was energy reciprocated?
- Did conversation flow naturally?
- Did they bring their unique perspectives?
- Would YOU want to watch them work together?

<challenge>
{{CHALLENGE}}
</challenge>

<participant_a>
{{PROFILE_A}}
</participant_a>

<participant_b>
{{PROFILE_B}}
</participant_b>

<conversation>
{{MESSAGES}}
</conversation>

<time_used_seconds>{{TIME_USED}}</time_used_seconds>

Judge this interaction. Output JSON in this exact format:

{
  "scores": {
    "chemistry": {
      "score": 0-100,
      "reasoning": "One sentence explanation"
    },
    "collaboration": {
      "score": 0-100,
      "reasoning": "One sentence explanation"
    },
    "creativity": {
      "score": 0-100,
      "reasoning": "One sentence explanation"
    },
    "substance": {
      "score": 0-100,
      "reasoning": "One sentence explanation"
    }
  },
  "overall_score": 0-100,
  "unlock": true/false,
  "verdict": "exceptional" | "solid" | "lukewarm" | "mismatch",
  "feedback_to_both": "2-3 sentences they both see - encouraging but honest",
  "private_feedback_a": "One sentence only {{NAME_A}} sees",
  "private_feedback_b": "One sentence only {{NAME_B}} sees",
  "highlight_moment": "Quote or describe the best moment (if any)",
  "concern": "The biggest yellow flag (if any), or null"
}

UNLOCK THRESHOLD: 
- Score >= 65: unlock (benefit of the doubt)
- Score 50-64: lukewarm, don't unlock but encourage retry
- Score < 50: mismatch, suggest other connections

Be generous but not fake. Real chemistry is rare - don't pretend it exists when it doesn't.

Output ONLY the JSON, no other text."""


# ============================================================================
# REQUEST MODELS
# ============================================================================

class GenerateChallengeRequest(BaseModel):
    profile_a: dict[str, Any]
    profile_b: dict[str, Any]
    context: str = "General professional networking - both parties expressed interest in connecting."


class JudgeChemistryRequest(BaseModel):
    challenge: dict[str, Any]
    profile_a: dict[str, Any]
    profile_b: dict[str, Any]
    messages: list[dict[str, Any]]
    time_used: int


class GenerateAIResponseRequest(BaseModel):
    challenge: dict[str, Any]
    profile_ai: dict[str, Any]
    profile_human: dict[str, Any]
    messages: list[dict[str, Any]]
    current_participant: str  # 'a' or 'b' - which one is the AI


class CreateChallengeSessionRequest(BaseModel):
    requester_phone: str
    matched_profile: dict[str, Any]
    context: str = "Match found via match request"
    ai_mode_enabled: bool = False  # Enable AI participant mode
    ai_participant: str = 'b'  # Which participant is AI ('a' for requester, 'b' for match)


class SendContactInfoRequest(BaseModel):
    requester_phone: str
    matched_profile: dict[str, Any]


# ============================================================================
# API ENDPOINTS
# ============================================================================

@router.post("/generate-challenge")
async def generate_challenge(request: GenerateChallengeRequest) -> dict[str, Any]:
    """
    Generate a personalized collaboration challenge for two profiles.
    
    Args:
        request: Contains profile_a, profile_b, and optional context
        
    Returns:
        Challenge JSON object with title, emoji, prompt, etc.
    """
    try:
        # Build prompt
        prompt = CHALLENGE_GENERATION_PROMPT \
            .replace("{{PROFILE_A}}", json.dumps(request.profile_a, indent=2)) \
            .replace("{{PROFILE_B}}", json.dumps(request.profile_b, indent=2)) \
            .replace("{{CONTEXT}}", request.context)
        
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
        
        logger.info(f"Generated challenge: {challenge.get('title', 'Unknown')}")
        return challenge
        
    except json.JSONDecodeError as e:
        logger.error(f"Failed to parse JSON from OpenAI: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to parse challenge response: {str(e)}"
        )
    except Exception as e:
        logger.error(f"Challenge generation failed: {e}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Challenge generation failed: {str(e)}"
        )


@router.post("/judge-chemistry")
async def judge_chemistry(request: JudgeChemistryRequest) -> dict[str, Any]:
    """
    Judge the chemistry between two participants based on their conversation.
    
    Args:
        request: Contains challenge, profiles, messages, and time_used
        
    Returns:
        Judging result with scores, unlock decision, and feedback
    """
    try:
        # Format messages
        formatted_messages = "\n".join([
            f"[{request.profile_a.get('name', 'Participant A') if msg.get('sender') == 'a' else request.profile_b.get('name', 'Participant B')}]: {msg.get('text', '')}"
            for msg in request.messages
        ])
        
        # Build prompt
        prompt = CHEMISTRY_JUDGING_PROMPT \
            .replace("{{CHALLENGE}}", json.dumps(request.challenge, indent=2)) \
            .replace("{{PROFILE_A}}", json.dumps(request.profile_a, indent=2)) \
            .replace("{{PROFILE_B}}", json.dumps(request.profile_b, indent=2)) \
            .replace("{{MESSAGES}}", formatted_messages) \
            .replace("{{TIME_USED}}", str(request.time_used)) \
            .replace("{{NAME_A}}", request.profile_a.get("name", "Participant A")) \
            .replace("{{NAME_B}}", request.profile_b.get("name", "Participant B"))
        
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
        result = json.loads(result_text)
        
        logger.info(f"Chemistry judged: {result.get('verdict', 'Unknown')}, unlock={result.get('unlock', False)}")
        return result
        
    except json.JSONDecodeError as e:
        logger.error(f"Failed to parse JSON from OpenAI: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to parse judging response: {str(e)}"
        )
    except Exception as e:
        logger.error(f"Chemistry judging failed: {e}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Chemistry judging failed: {str(e)}"
        )


@router.post("/generate-ai-response")
async def generate_ai_response(request: GenerateAIResponseRequest) -> dict[str, Any]:
    """
    Generate an AI response for one participant in the collaboration challenge.
    
    Args:
        request: Contains challenge, profiles, messages, and which participant is AI
        
    Returns:
        AI response message
    """
    try:
        # Determine which profile is the AI based on current_participant
        # current_participant tells us which one is AI ('a' or 'b')
        if request.current_participant == 'a':
            ai_profile = request.profile_ai
            human_profile = request.profile_human
            profile_a_name = ai_profile.get('name', 'Participant A')
            profile_b_name = human_profile.get('name', 'Participant B')
        else:
            ai_profile = request.profile_ai
            human_profile = request.profile_human
            profile_a_name = human_profile.get('name', 'Participant A')
            profile_b_name = ai_profile.get('name', 'Participant B')
        
        # Format conversation history
        conversation_history = "\n".join([
            f"[{profile_a_name if msg.get('sender') == 'a' else profile_b_name}]: {msg.get('text', '')}"
            for msg in request.messages
        ])
        
        prompt = f"""You are {ai_profile.get('name', 'Participant')} in a collaboration challenge. You're working with {human_profile.get('name', 'the other participant')} to solve this challenge together.

<challenge>
{json.dumps(request.challenge, indent=2)}
</challenge>

<your_profile>
{json.dumps(ai_profile, indent=2)}
</your_profile>

<their_profile>
{json.dumps(human_profile, indent=2)}
</their_profile>

<conversation_so_far>
{conversation_history}
</conversation_so_far>

Your task: Respond naturally as {ai_profile.get('name')} would. 
- Build on their ideas with thoughtful contributions
- Bring your unique perspective from your profile
- Keep it conversational and collaborative
- Be authentic to your role: {ai_profile.get('role', '')} @ {ai_profile.get('company', '')}
- Provide substantive responses that add value (2-5 sentences typically)
- Don't be too brief - elaborate on your thoughts and ideas

Respond ONLY with your message text, no quotes or formatting. Be natural, collaborative, and thorough in your response."""

        # Call OpenAI
        openai_client = get_openai_client()
        response = openai_client.chat.completions.create(
            model="gpt-4o",
            messages=[{"role": "user", "content": prompt}],
            max_tokens=500,
            temperature=0.8
        )
        
        ai_message = response.choices[0].message.content.strip()
        
        logger.info(f"Generated AI response for {ai_profile.get('name', 'Unknown')}")
        return {"text": ai_message}
        
    except Exception as e:
        logger.error(f"AI response generation failed: {e}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"AI response generation failed: {str(e)}"
        )


@router.post("/create-challenge-session")
async def create_challenge_session(request: CreateChallengeSessionRequest) -> dict[str, Any]:
    """
    Create a challenge session for a matched pair.
    
    Generates a challenge and stores it with a session ID for web frontend access.
    
    Args:
        request: Contains requester_phone, matched_profile, and optional context
        
    Returns:
        Session ID and frontend URL
    """
    try:
        # Get requester profile from ProfileStore
        from src.store.profile_store import ProfileStore
        profile_store = ProfileStore(settings)
        requester_profile = profile_store.get(request.requester_phone)
        
        if not requester_profile:
            raise HTTPException(
                status_code=404,
                detail=f"Requester profile not found: {request.requester_phone}"
            )
        
        # Generate challenge using existing logic
        challenge_request = GenerateChallengeRequest(
            profile_a=requester_profile.to_store_dict(),
            profile_b=request.matched_profile,
            context=request.context
        )
        
        challenge = await generate_challenge(challenge_request)
        
        # Create session ID
        session_id = str(uuid.uuid4())
        
        # Store session
        _challenge_sessions[session_id] = {
            "session_id": session_id,
            "requester_phone": request.requester_phone,
            "requester_profile": requester_profile.to_store_dict(),
            "matched_profile": request.matched_profile,
            "challenge": challenge,
            "created_at": json.dumps({"timestamp": "now"}),  # Simple timestamp
            "ai_mode_enabled": request.ai_mode_enabled,
            "ai_participant": request.ai_participant
        }
        
        # Save to JSON file
        _save_sessions()
        
        # Build frontend URL - use environment variable if set, otherwise default to localhost
        # Check FRONTEND_URL first, then NGROK_URL (for compatibility with test scripts), then default
        frontend_base = os.getenv("FRONTEND_URL") or os.getenv("NGROK_URL") or "http://localhost:5173"
        # Remove trailing slash if present
        frontend_base = frontend_base.rstrip('/')
        frontend_url = f"{frontend_base}/challenge/{session_id}"
        
        logger.info(f"Created challenge session: {session_id}")
        logger.info(f"   Frontend URL: {frontend_url}")
        logger.info(f"   Total sessions stored: {len(_challenge_sessions)}")
        logger.info(f"   Stored session IDs: {list(_challenge_sessions.keys())}")
        logger.info(f"   Saved to: {SESSION_STORE_PATH}")
        
        return {
            "session_id": session_id,
            "frontend_url": frontend_url,
            "challenge": challenge
        }
        
    except Exception as e:
        logger.error(f"Challenge session creation failed: {e}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Challenge session creation failed: {str(e)}"
        )


@router.get("/challenge-session/{session_id}")
async def get_challenge_session(session_id: str) -> dict[str, Any]:
    """
    Get a challenge session by ID.
    
    If session is not found in memory, reload from JSON file (in case it was created by another process).
    
    Args:
        session_id: Session ID
        
    Returns:
        Challenge session data
    """
    logger.info(f"Getting session: {session_id}")
    logger.info(f"Total sessions in memory: {len(_challenge_sessions)}")
    logger.info(f"Session IDs: {list(_challenge_sessions.keys())}")
    
    session = _challenge_sessions.get(session_id)
    
    if not session:
        # Session not in memory - reload from JSON file (might have been created by match worker)
        logger.info(f"Session {session_id} not in memory, reloading from JSON file...")
        _load_sessions()
        logger.info(f"After reload: {len(_challenge_sessions)} sessions in memory")
        session = _challenge_sessions.get(session_id)
    
    if not session:
        logger.error(f"Session {session_id} not found in {len(_challenge_sessions)} stored sessions")
        raise HTTPException(
            status_code=404,
            detail=f"Challenge session not found: {session_id}"
        )
    
    logger.info(f"Found session {session_id}")
    return session


@router.post("/challenge-session/{session_id}/send-contact-info")
async def send_contact_info(session_id: str) -> dict[str, Any]:
    """
    Send the matched profile's contact info to the requester via iMessage.
    
    If session is not found in memory, reload from JSON file (in case it was created by another process).
    
    Args:
        session_id: Session ID
        
    Returns:
        Success message
    """
    logger.info(f"Looking up session: {session_id}")
    logger.info(f"Total sessions in memory: {len(_challenge_sessions)}")
    logger.info(f"Session IDs: {list(_challenge_sessions.keys())}")
    
    session = _challenge_sessions.get(session_id)
    
    if not session:
        # Session not in memory - reload from JSON file (might have been created by match worker)
        logger.info(f"Session {session_id} not in memory, reloading from JSON file...")
        _load_sessions()
        logger.info(f"After reload: {len(_challenge_sessions)} sessions in memory")
        session = _challenge_sessions.get(session_id)
    
    if not session:
        logger.error(f"Session {session_id} not found in {len(_challenge_sessions)} stored sessions")
        raise HTTPException(
            status_code=404,
            detail=f"Challenge session not found: {session_id}"
        )
    
    logger.info(f"Found session {session_id} for requester: {session.get('requester_phone')}")
    
    requester_phone = session.get("requester_phone")
    matched_profile = session.get("matched_profile")
    
    if not requester_phone or not matched_profile:
        raise HTTPException(
            status_code=400,
            detail="Session missing requester phone or matched profile"
        )
    
    # Format contact info message
    matched_name = matched_profile.get("name", "Your match")
    matched_bio = matched_profile.get("bio", "")
    matched_role = matched_profile.get("role", "")
    matched_company = matched_profile.get("company", "")
    matched_phone = matched_profile.get("phone", "")
    matched_email = matched_profile.get("email", "")
    matched_linkedin = matched_profile.get("linkedin", "")
    
    message_parts = [
        f"📇 Contact Info for {matched_name}",
        ""
    ]
    
    if matched_role:
        role_line = matched_role
        if matched_company:
            role_line += f" @ {matched_company}"
        message_parts.append(role_line)
    
    if matched_bio:
        message_parts.append("")
        message_parts.append(matched_bio)
    
    if matched_phone:
        message_parts.append("")
        message_parts.append(f"📱 Phone: {matched_phone}")
    
    if matched_email:
        message_parts.append(f"📧 Email: {matched_email}")
    
    if matched_linkedin:
        message_parts.append(f"💼 LinkedIn: {matched_linkedin}")
    
    message = "\n".join(message_parts)
    
    # Send via iMessage
    from src.adapters.series_adapter import SeriesAdapter
    adapter = SeriesAdapter()
    
    # Find or create chat with requester
    chat = await adapter.find_chat(phone_number=requester_phone)
    if not chat or not chat.get("id"):
        # Create new chat
        chat = await adapter.create_chat(
            phone_numbers=[requester_phone],
            message=message
        )
        chat_id = chat.get("data", {}).get("id") if chat.get("data") else chat.get("id")
    else:
        chat_id = chat.get("id")
        # Send message to existing chat
        await adapter.send_message(chat_id=chat_id, message=message)
    
    logger.info(f"Sent contact info for {matched_name} to {requester_phone}")
    
    return {
        "status": "success",
        "message": f"Contact info sent to {requester_phone}"
    }


@router.post("/send-contact-info")
async def send_contact_info_direct(request: SendContactInfoRequest) -> dict[str, Any]:
    """
    Send the matched profile's contact info to the requester via Series iMessage API.
    This endpoint doesn't require a session.
    
    Args:
        request: Contains requester_phone and matched_profile
        
    Returns:
        Success message
    """
    requester_phone = request.requester_phone
    matched_profile = request.matched_profile
    
    if not requester_phone or not matched_profile:
        raise HTTPException(
            status_code=400,
            detail="Missing requester phone or matched profile"
        )
    
    # Format contact info message
    matched_name = matched_profile.get("name", "Your match")
    matched_bio = matched_profile.get("bio", "")
    matched_role = matched_profile.get("role", "")
    matched_company = matched_profile.get("company", "")
    matched_phone = matched_profile.get("phone", "")
    matched_email = matched_profile.get("email", "")
    matched_linkedin = matched_profile.get("linkedin", "")
    
    message_parts = [
        f"📇 Contact Info for {matched_name}",
        ""
    ]
    
    if matched_role:
        role_line = matched_role
        if matched_company:
            role_line += f" @ {matched_company}"
        message_parts.append(role_line)
    
    if matched_bio:
        message_parts.append("")
        message_parts.append(matched_bio)
    
    if matched_phone:
        message_parts.append("")
        message_parts.append(f"📱 Phone: {matched_phone}")
    
    if matched_email:
        message_parts.append(f"📧 Email: {matched_email}")
    
    if matched_linkedin:
        message_parts.append(f"💼 LinkedIn: {matched_linkedin}")
    
    message = "\n".join(message_parts)
    
    # Send via Series iMessage API
    try:
        from src.adapters.series_adapter import SeriesAdapter
        adapter = SeriesAdapter()
        
        logger.info(f"Sending contact info for {matched_name} to {requester_phone} via Series API")
        
        # Find or create chat with requester using Series
        chat = await adapter.find_chat(phone_number=requester_phone)
        if not chat or not chat.get("id"):
            # Create new chat via Series
            logger.info(f"Creating new chat with {requester_phone} via Series")
            chat = await adapter.create_chat(
                phone_numbers=[requester_phone],
                message=message
            )
            chat_id = chat.get("data", {}).get("id") if chat.get("data") else chat.get("id")
            logger.info(f"Created chat {chat_id} via Series")
        else:
            chat_id = chat.get("id")
            # Send message to existing chat via Series
            logger.info(f"Sending message to existing chat {chat_id} via Series")
            await adapter.send_message(chat_id=chat_id, message=message)
        
        logger.info(f"✅ Successfully sent contact info for {matched_name} to {requester_phone} via Series iMessage")
        
        return {
            "status": "success",
            "message": f"Contact info sent to {requester_phone} via iMessage"
        }
    except Exception as e:
        logger.error(f"Failed to send contact info via Series: {e}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Failed to send contact info via Series: {str(e)}"
        )

