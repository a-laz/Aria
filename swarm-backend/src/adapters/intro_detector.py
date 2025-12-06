"""
Intro Request Detector

Detects introduction requests from inbound messages using:
1. Keyword pre-filtering for common intro phrases
2. OpenAI fallback for ambiguous messages
3. Extraction of candidate information (phone/name)
"""

import re
import json
import logging
from dataclasses import dataclass
from openai import OpenAI

import sys
sys.path.insert(0, '/Users/user/series_hackathon/swarm-backend')
from config.settings import settings

logger = logging.getLogger(__name__)


@dataclass
class IntroRequestResult:
    """Result of intro request detection."""
    is_intro_request: bool
    confidence: float  # 0.0 to 1.0
    candidate_phone: str | None = None
    candidate_name: str | None = None
    context: str | None = None
    detection_method: str = "none"  # "keyword", "openai", "none"


@dataclass
class MatchRequestResult:
    """Result of match request detection."""
    is_match_request: bool
    confidence: float  # 0.0 to 1.0
    match_criteria: str | None = None  # e.g., "product lead", "engineer"
    context: str | None = None
    detection_method: str = "none"  # "keyword", "openai", "none"


# Common intro request patterns
INTRO_KEYWORDS = [
    r"introduce me to",
    r"can you introduce",
    r"could you introduce",
    r"please introduce",
    r"connect me with",
    r"can you connect",
    r"could you connect",
    r"please connect",
    r"set up a meeting with",
    r"put me in touch with",
    r"intro to",
    r"intro me to",
    r"make an intro",
    r"make an introduction",
    r"@intro\b",
    r"want to meet",
    r"would like to meet",
    r"looking to connect with",
]

# Phone number patterns
PHONE_PATTERNS = [
    r'\+?1?[-.\s]?\(?(\d{3})\)?[-.\s]?(\d{3})[-.\s]?(\d{4})',  # US format
    r'\+(\d{1,3})[-.\s]?(\d{1,4})[-.\s]?(\d{1,4})[-.\s]?(\d{1,9})',  # International
]

# Compile patterns
_keyword_pattern = re.compile('|'.join(INTRO_KEYWORDS), re.IGNORECASE)
_phone_patterns = [re.compile(p) for p in PHONE_PATTERNS]


def _extract_phone_number(text: str) -> str | None:
    """Extract a phone number from text."""
    for pattern in _phone_patterns:
        match = pattern.search(text)
        if match:
            # Normalize the phone number
            digits = re.sub(r'\D', '', match.group())
            if len(digits) == 10:
                return f"+1{digits}"
            elif len(digits) == 11 and digits.startswith('1'):
                return f"+{digits}"
            elif len(digits) > 10:
                return f"+{digits}"
    return None


def _extract_name_from_text(text: str) -> str | None:
    """
    Try to extract a name from the text.
    Looks for patterns like "introduce me to John Smith" or "connect with @username"
    """
    # Pattern: "to [Name]" or "with [Name]"
    name_patterns = [
        r'(?:introduce|connect|intro)(?:\s+me)?\s+(?:to|with)\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)',
        r'meet\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)',
        r'@(\w+)',
    ]
    
    for pattern in name_patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            return match.group(1).strip()
    
    return None


def detect_intro_keyword(message_body: str) -> IntroRequestResult:
    """
    Detect intro request using keyword matching.
    
    Args:
        message_body: The message text to analyze
    
    Returns:
        IntroRequestResult with is_intro_request=True if keywords found
    """
    if _keyword_pattern.search(message_body):
        phone = _extract_phone_number(message_body)
        name = _extract_name_from_text(message_body)
        
        return IntroRequestResult(
            is_intro_request=True,
            confidence=0.9 if phone else 0.7,
            candidate_phone=phone,
            candidate_name=name,
            context=message_body,
            detection_method="keyword"
        )
    
    return IntroRequestResult(
        is_intro_request=False,
        confidence=0.0,
        detection_method="keyword"
    )


async def detect_intro_openai(message_body: str) -> IntroRequestResult:
    """
    Use OpenAI to analyze if a message is an intro request.
    
    Args:
        message_body: The message text to analyze
    
    Returns:
        IntroRequestResult based on OpenAI's analysis
    """
    if not settings.OPENAI_API_KEY:
        logger.warning("No OpenAI API key configured, skipping OpenAI detection")
        return IntroRequestResult(
            is_intro_request=False,
            confidence=0.0,
            detection_method="openai"
        )
    
    client = OpenAI(api_key=settings.OPENAI_API_KEY)
    
    prompt = f"""Analyze this message and determine if it's a request for an introduction to another person.

Message: "{message_body}"

Respond in this exact JSON format:
{{
    "is_intro_request": true or false,
    "confidence": 0.0 to 1.0,
    "candidate_name": "name if mentioned, else null",
    "candidate_phone": "phone if mentioned, else null",
    "reasoning": "brief explanation"
}}

Only output the JSON, nothing else."""

    try:
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            max_tokens=256,
            messages=[{"role": "user", "content": prompt}]
        )
        
        import json
        result_text = response.choices[0].message.content.strip()
        result = json.loads(result_text)
        
        return IntroRequestResult(
            is_intro_request=result.get("is_intro_request", False),
            confidence=result.get("confidence", 0.5),
            candidate_phone=result.get("candidate_phone"),
            candidate_name=result.get("candidate_name"),
            context=result.get("reasoning"),
            detection_method="openai"
        )
        
    except Exception as e:
        logger.error(f"OpenAI detection failed: {e}")
        return IntroRequestResult(
            is_intro_request=False,
            confidence=0.0,
            detection_method="openai"
        )


async def detect_intro_request(
    message_body: str,
    use_openai_fallback: bool = True,
    openai_threshold: float = 0.3
) -> IntroRequestResult:
    """
    Main entry point for intro request detection.
    
    Uses keyword matching first, then falls back to OpenAI for ambiguous cases.
    
    Args:
        message_body: The message text to analyze
        use_openai_fallback: Whether to use OpenAI for ambiguous messages
        openai_threshold: If keyword confidence < this, use OpenAI
    
    Returns:
        IntroRequestResult with detection results
    """
    # First try keyword detection
    keyword_result = detect_intro_keyword(message_body)
    
    if keyword_result.is_intro_request and keyword_result.confidence >= 0.7:
        # High confidence keyword match
        logger.info(f"Intro detected via keywords: {keyword_result.candidate_name or keyword_result.candidate_phone}")
        return keyword_result
    
    # Check for potential intro indicators that might need OpenAI
    potential_indicators = [
        "meet", "connect", "know", "talk to", "reach out",
        "get in touch", "chat with", "speak to"
    ]
    
    has_potential = any(ind in message_body.lower() for ind in potential_indicators)
    
    if use_openai_fallback and has_potential:
        # Use OpenAI for ambiguous messages
        logger.info("Using OpenAI for ambiguous intro detection")
        openai_result = await detect_intro_openai(message_body)
        
        if openai_result.is_intro_request:
            # Merge phone extraction from keyword if OpenAI didn't find it
            if not openai_result.candidate_phone:
                openai_result.candidate_phone = _extract_phone_number(message_body)
            return openai_result
    
    # Not an intro request
    return IntroRequestResult(
        is_intro_request=False,
        confidence=1.0 - keyword_result.confidence,
        detection_method="keyword"
    )


# Match request patterns
MATCH_KEYWORDS = [
    r"i need to match with",
    r"find me a",
    r"match me with",
    r"looking for a",
    r"need a",
    r"want to match with",
    r"find a",
    r"match with",
    r"connect me to a",
    r"introduce me to a",
]

# Compile match patterns
_match_keyword_pattern = re.compile('|'.join(MATCH_KEYWORDS), re.IGNORECASE)


def detect_match_request_keyword(message_body: str) -> MatchRequestResult:
    """
    Detect match requests using keyword matching.
    
    Args:
        message_body: The message text to analyze
        
    Returns:
        MatchRequestResult with detection results
    """
    message_lower = message_body.lower().strip()
    
    # Check for match keywords
    match = _match_keyword_pattern.search(message_lower)
    
    if not match:
        return MatchRequestResult(
            is_match_request=False,
            confidence=0.0,
            detection_method="keyword"
        )
    
    # Extract match criteria (what they're looking for)
    # Look for text after match keywords
    match_criteria = None
    
    # Try to extract role/title after keywords
    # Pattern: "match with [role]" or "find me a [role]"
    role_patterns = [
        r"(?:match with|find me a|need to match with|looking for a|need a|match me with|find a|connect me to a|introduce me to a)\s+([a-z\s]+?)(?:\s|$|\.|,|!)",
    ]
    
    for pattern in role_patterns:
        role_match = re.search(pattern, message_lower, re.IGNORECASE)
        if role_match:
            match_criteria = role_match.group(1).strip()
            # Clean up common words
            match_criteria = re.sub(r'\b(a|an|the|with|to|me)\b', '', match_criteria, flags=re.IGNORECASE).strip()
            if match_criteria:
                break
    
    # If no specific criteria found, use a default
    if not match_criteria:
        # Try to extract any noun phrase after the keyword
        after_keyword = message_lower[match.end():].strip()
        # Take first few words as criteria
        words = after_keyword.split()[:3]
        match_criteria = ' '.join(words) if words else "someone"
    
    confidence = 0.7 if match_criteria and len(match_criteria) > 2 else 0.5
    
    return MatchRequestResult(
        is_match_request=True,
        confidence=confidence,
        match_criteria=match_criteria,
        context=message_body,
        detection_method="keyword"
    )


async def detect_match_request_openai(message_body: str) -> MatchRequestResult:
    """
    Detect match requests using OpenAI.
    
    Args:
        message_body: The message text to analyze
        
    Returns:
        MatchRequestResult with detection results
    """
    try:
        client = OpenAI(api_key=settings.OPENAI_API_KEY)
        
        prompt = f"""Analyze this message and determine if it's a request to find/match with someone (like "I need to match with a product lead" or "Find me an engineer").

Message: "{message_body}"

Respond with JSON only:
{{
    "is_match_request": true/false,
    "confidence": 0.0-1.0,
    "match_criteria": "what they're looking for (e.g., 'product lead', 'engineer', 'designer')" or null
}}"""

        response = client.chat.completions.create(
            model="gpt-4o",
            messages=[{"role": "user", "content": prompt}],
            response_format={"type": "json_object"},
            max_tokens=200
        )
        
        result_json = json.loads(response.choices[0].message.content)
        
        return MatchRequestResult(
            is_match_request=result_json.get("is_match_request", False),
            confidence=result_json.get("confidence", 0.0),
            match_criteria=result_json.get("match_criteria"),
            context=message_body,
            detection_method="openai"
        )
    except Exception as e:
        logger.warning(f"OpenAI match detection failed: {e}")
        return MatchRequestResult(
            is_match_request=False,
            confidence=0.0,
            detection_method="openai"
        )


async def detect_match_request(
    message_body: str,
    use_openai_fallback: bool = True,
    openai_threshold: float = 0.3
) -> MatchRequestResult:
    """
    Main entry point for match request detection.
    
    Uses keyword matching first, then falls back to OpenAI for ambiguous cases.
    
    Args:
        message_body: The message text to analyze
        use_openai_fallback: Whether to use OpenAI for ambiguous messages
        openai_threshold: If keyword confidence < this, use OpenAI
    
    Returns:
        MatchRequestResult with detection results
    """
    # First try keyword detection
    keyword_result = detect_match_request_keyword(message_body)
    
    if keyword_result.is_match_request and keyword_result.confidence >= 0.7:
        # High confidence keyword match
        logger.info(f"Match request detected via keywords: {keyword_result.match_criteria}")
        return keyword_result
    
    # Check for potential match indicators that might need OpenAI
    potential_indicators = [
        "match", "find", "looking for", "need", "want"
    ]
    
    has_potential = any(ind in message_body.lower() for ind in potential_indicators)
    
    if use_openai_fallback and has_potential:
        # Use OpenAI for ambiguous messages
        logger.info("Using OpenAI for ambiguous match request detection")
        openai_result = await detect_match_request_openai(message_body)
        
        if openai_result.is_match_request:
            # Merge criteria from keyword if OpenAI didn't find it
            if not openai_result.match_criteria:
                openai_result.match_criteria = keyword_result.match_criteria
            return openai_result
    
    # Not a match request
    return MatchRequestResult(
        is_match_request=False,
        confidence=1.0 - keyword_result.confidence,
        detection_method="keyword"
    )
