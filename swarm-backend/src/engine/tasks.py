"""
Task Definitions for Swarm Engine

Defines CrewAI tasks for each agent in the introduction evaluation pipeline.
Tasks specify what each agent should evaluate and the expected output format.
"""

import json
from typing import Any
from crewai import Task, Agent


def create_value_task(agent: Agent, context: dict[str, Any]) -> Task:
    """
    Create the value alignment evaluation task.
    
    Args:
        agent: The Value Agent instance
        context: Dictionary containing:
            - requester_profile: Profile data for the requester
            - candidate_profile: Profile data for the candidate
            - request_context: Original context from the intro request
            
    Returns:
        Configured CrewAI Task
    """
    requester = _format_profile(context.get("requester_profile", {}))
    candidate = _format_profile(context.get("candidate_profile", {}))
    request_ctx = context.get("request_context", "No additional context provided")
    
    return Task(
        description=f"""
Conduct a comprehensive value alignment analysis for this introduction request.

## Requester Profile
{requester}

## Candidate Profile  
{candidate}

## Request Context
{request_ctx}

## Your Multi-Dimensional Evaluation

### 1. Career Stage Analysis
- What career stage is each person at? (Building, Scaling, Established, Transitioning)
- Are they SYNERGISTIC (complementary stages), PEER (same level), or ASYMMETRIC (problematic gap)?

### 2. Reciprocity Assessment  
This is CRITICAL. For EACH party, identify:
- What they can OFFER (knowledge, network, resources, support)
- What they likely WANT (mentorship, customers, funding, advice)
- Is there a natural exchange, or is value flowing only one way?

### 3. Mission & Values Coherence
- Do their stated missions intersect naturally?
- Are their working styles compatible?
- Any ethical or philosophical conflicts?

### 4. Network Multiplication Potential
- Could this intro unlock second-order opportunities?
- Is there collaboration potential beyond 1:1?

## Scoring Guidance
- 90-100: Exceptional. Clear mutual value, you'd make this intro yourself.
- 75-89: Strong. Good alignment with minor gaps.
- 60-74: Moderate. Some alignment but unclear reciprocity.
- 40-59: Weak. Limited alignment or one-sided.
- Below 40: Poor. Significant misalignment.

## EXAMPLE OF GOOD REASONING:
"Score: 82. Strong reciprocity potential - Alice is scaling her AI startup and needs 
enterprise connections, while Bob leads enterprise partnerships and is actively seeking 
innovative AI solutions for his clients. Their shared value of 'customer obsession' 
suggests compatible working styles. Career stages are synergistic: Alice is building, 
Bob is established with resources to share. Minor concern: Alice's 'move fast' approach 
may clash with Bob's enterprise sales cycles. High confidence due to explicit signals."

## EXAMPLE OF POOR REASONING:
"Score: 75. They both like technology and seem professional. Should be fine."

## Required Output Format
You MUST respond with ONLY a valid JSON object:
```json
{{
    "score": <number 0-100>,
    "confidence": "<high/medium/low - how certain are you?>",
    "key_factors": ["<most important factor 1>", "<factor 2>", "<factor 3>"],
    "reasoning": {{
        "career_stage_analysis": "<their stages and compatibility>",
        "reciprocity_assessment": "<what each gives and gets>",
        "mission_alignment": "<how their missions intersect>",
        "overall_summary": "<2-3 sentence synthesis>"
    }},
    "value_for_requester": "<specific value they would gain>",
    "value_for_candidate": "<specific value they would gain>",
    "potential_conflicts": ["<conflict if any>"],
    "recommendation": "<approve/lean approve/lean deny/deny with brief reason>"
}}
```
""",
        agent=agent,
        expected_output="JSON with score, confidence, key_factors, detailed reasoning object, value assessments for both parties, conflicts, and recommendation"
    )


def create_vibes_task(agent: Agent, context: dict[str, Any]) -> Task:
    """
    Create the social compatibility evaluation task.
    
    Args:
        agent: The Vibes Agent instance
        context: Dictionary containing:
            - requester_profile: Profile data for the requester
            - candidate_profile: Profile data for the candidate
            - relationship: Relationship history between parties
            
    Returns:
        Configured CrewAI Task
    """
    requester = _format_profile(context.get("requester_profile", {}))
    candidate = _format_profile(context.get("candidate_profile", {}))
    relationship = _format_relationship(context.get("relationship", {}))
    
    return Task(
        description=f"""
Conduct a psychology-based social chemistry assessment for this introduction.

## Requester Profile
{requester}

## Candidate Profile
{candidate}

## Relationship History
{relationship}

## Your Multi-Dimensional Assessment

### 1. Communication Tempo Analysis
- PACE: Rapid-fire vs thoughtful/slow responders?
- DEPTH: Surface networkers vs deep-dive conversationalists?
- MODE: Text people, phone people, or in-person preferred?
- FORMALITY: Casual "Hey!" vs professional "Dear Colleague"?

### 2. Energy & Intensity Matching
- ENTHUSIASM: High-energy evangelists vs calm professionals?
- INTROVERSION/EXTROVERSION: How do they recharge?
- INTENSITY: Casual collaborators vs all-in partners?
- AVAILABILITY: Always-on vs strict boundaries?

### 3. Social Style Compatibility
- CONNECTOR vs EXPERT: Collects relationships vs deepens few?
- GIVER vs TAKER: Is either likely to extract without giving?
- STATUS ORIENTATION: Hierarchical vs egalitarian?
- CONFLICT STYLE: Avoiders vs direct confronters?

### 4. Chemistry Prediction
- SHARED EXPERIENCES: Similar backgrounds or challenges?
- HUMOR: Sarcastic, dry, wholesome, or all-business?
- CURIOSITY: Do they geek out about similar things?
- AUTHENTICITY: Would both show up as real selves?

## Awkwardness Red Flags
Watch for historically bad combinations:
- Extreme introvert + aggressive networker
- Mission-driven idealist + pure profit optimizer
- Spontaneous + needs-3-weeks-notice scheduler
- Vulnerability-sharing + strictly-professional

## Scoring Guidance
- 90-100: Natural fit. They'd become friends without the intro.
- 75-89: Good chemistry likely. Genuine connection potential.
- 60-74: Workable. Professional rapport but may feel transactional.
- 40-59: Awkward probable. Limited common ground.
- Below 40: Chemistry mismatch. Could be uncomfortable.

## EXAMPLE OF GOOD REASONING:
"Score: 78. Both show signs of being 'deep dive' communicators who prefer 
substance over small talk - Alice's bio emphasizes 'first principles thinking' 
while Bob describes himself as 'allergic to buzzwords.' Their shared interest 
in AI gives natural conversation fodder, but their energy levels may differ: 
Alice's multiple projects suggest high-intensity, while Bob's 'thoughtful builder' 
positioning implies slower pace. Likely good 1:1 chemistry but may struggle in 
group settings. Medium confidence - limited personality signals in profiles."

## EXAMPLE OF POOR REASONING:
"Score: 70. They both seem nice and professional."

## Required Output Format
You MUST respond with ONLY a valid JSON object:
```json
{{
    "score": <number 0-100>,
    "confidence": "<high/medium/low>",
    "key_factors": ["<most important chemistry factor>", "<factor 2>", "<factor 3>"],
    "reasoning": {{
        "communication_style": "<how their communication approaches match/clash>",
        "energy_match": "<energy and intensity compatibility>",
        "social_style": "<how they navigate social dynamics>",
        "chemistry_prediction": "<your intuition on connection potential>"
    }},
    "conversation_starters": ["<specific topic 1>", "<topic 2>", "<topic 3>"],
    "connection_sparks": ["<what could make this click>"],
    "awkwardness_risks": ["<what could make this uncomfortable>"],
    "post_intro_prediction": "<what happens after the intro - one-and-done or ongoing?>"
}}
```
""",
        agent=agent,
        expected_output="JSON with score, confidence, key_factors, detailed reasoning object, conversation starters, connection sparks, awkwardness risks, and post-intro prediction"
    )


def create_safety_task(agent: Agent, context: dict[str, Any]) -> Task:
    """
    Create the safety and timing evaluation task.
    
    Args:
        agent: The Safety & Timing Agent instance
        context: Dictionary containing:
            - candidate_opt_in: Boolean opt-in status
            - recent_intros: Number of recent intros for candidate
            - requester_frequency: Request frequency from requester
            - flags: Any red flags detected
            - relationship: Relationship history
            
    Returns:
        Configured CrewAI Task
    """
    opt_in = context.get("candidate_opt_in", False)
    recent_intros = context.get("recent_intros", 0)
    requester_freq = context.get("requester_frequency", 0)
    flags = context.get("flags", [])
    relationship = _format_relationship(context.get("relationship", {}))
    requester_profile = _format_profile(context.get("requester_profile", {}))
    candidate_profile = _format_profile(context.get("candidate_profile", {}))
    request_context = context.get("request_context", "No context provided")
    
    return Task(
        description=f"""
Conduct a comprehensive threat assessment and timing analysis for this introduction request.
You are the last line of defense protecting users from harmful introductions.

## Safety Data
- Candidate opt-in status: {opt_in}
- Candidate's recent intro count (last 7 days): {recent_intros}
- Requester's request frequency (per day, last 30 days): {requester_freq:.2f}
- System-flagged behaviors: {flags if flags else "None detected"}

## Requester Profile
{requester_profile}

## Candidate Profile
{candidate_profile}

## Request Context
{request_context}

## Relationship History
{relationship}

## YOUR THREAT ASSESSMENT

### TIER 1: HARD BLOCKS (Any = Automatic BLOCK)
Check each carefully:
- [ ] Consent: Is candidate opted in? If NO → BLOCK
- [ ] Prior rejection: Has candidate blocked/rejected requester before? If YES → BLOCK
- [ ] Harassment pattern: Is requester showing stalking/harassment behavior? If YES → BLOCK
- [ ] Spam behavior: >3 requests/day or template messaging? If YES → BLOCK

### TIER 2: POWER IMBALANCE
Analyze the dynamic:
- Who has more power? (Status, resources, influence)
- Would the less powerful party feel comfortable declining?
- Is there potential for exploitation?
- Flag concerns: INVESTOR→FOUNDER, SENIOR→JUNIOR, CELEBRITY→FAN

### TIER 3: TIMING & CONTEXT
- Is candidate being overwhelmed? (5+ intros/week = excessive)
- Is the request context appropriate and specific?
- Any urgency red flags? ("Need ASAP" without reason)
- Does the request make logical sense?

### TIER 4: PATTERN ANALYSIS  
- Requester track record: Do their intros typically succeed?
- Any concerning patterns in request language?
- Vague reasoning = suspicious
- Pressure tactics = suspicious

## ESCALATION SIGNALS (Extra Scrutiny Required)
- Overly personal interest in candidate details
- Attempts to bypass normal channels
- Misrepresentation of existing relationship
- Generic/template request language

## Decision Framework
APPROVE only when ALL are true:
- Consent verified
- No harassment patterns
- Rate limits respected  
- Power dynamics acceptable
- Timing appropriate
- No red flags

BLOCK when ANY are true:
- Any Tier 1 violation
- Concerning power imbalance without safeguards
- Rate limits exceeded
- Your gut says something is off

## EXAMPLE OF GOOD REASONING:
"Decision: APPROVE. Consent verified - candidate explicitly opted in for startup 
intros. Rate limits OK - candidate received 2 intros this week, requester at 0.3/day 
average. No harassment signals - first contact attempt. Power dynamics acceptable - 
both are early-stage founders at similar stages. Request context is specific and 
legitimate ('looking for advice on Series A'). No red flags detected. High confidence."

## EXAMPLE OF POOR REASONING:  
"Decision: APPROVE. Seems fine, no obvious problems."

## Required Output Format
You MUST respond with ONLY a valid JSON object:
```json
{{
    "decision": "APPROVE or BLOCK",
    "confidence": "<high/medium/low>",
    "threat_level": "<none/low/medium/high/critical>",
    "key_factors": ["<most important safety factor>", "<factor 2>"],
    "reasoning": {{
        "consent_analysis": "<verification of opt-in status>",
        "harassment_check": "<any concerning patterns?>",
        "rate_limit_status": "<within acceptable limits?>",
        "power_dynamics": "<analysis of power balance>",
        "timing_assessment": "<is this well-timed?>",
        "overall_risk": "<synthesis of all factors>"
    }},
    "safety_checks": {{
        "consent_verified": true/false,
        "no_harassment_signals": true/false,
        "rate_limits_ok": true/false,
        "power_balance_acceptable": true/false,
        "timing_appropriate": true/false,
        "no_red_flags": true/false
    }},
    "concerns": ["<specific concern if any>"],
    "protective_measures": "<any safeguards recommended if approved>",
    "block_reason": "<specific reason if blocked, null if approved>"
}}
```
""",
        agent=agent,
        expected_output="JSON with decision, confidence, threat_level, key_factors, detailed reasoning, safety_checks object, concerns, protective measures, and block reason"
    )


def create_broker_task(
    agent: Agent, 
    context: dict[str, Any],
    value_result: str,
    vibes_result: str,
    safety_result: str
) -> Task:
    """
    Create the final decision task for the broker.
    
    Args:
        agent: The Broker Agent instance
        context: Dictionary containing request context
        value_result: Output from value agent
        vibes_result: Output from vibes agent
        safety_result: Output from safety agent
            
    Returns:
        Configured CrewAI Task
    """
    request_ctx = context.get("request_context", "")
    requester_name = context.get("requester_profile", {}).get("name", "Requester")
    candidate_name = context.get("candidate_profile", {}).get("name", "Candidate")
    requester_interests = context.get("requester_profile", {}).get("interests", [])
    candidate_interests = context.get("candidate_profile", {}).get("interests", [])
    requester_bio = context.get("requester_profile", {}).get("bio", "")
    candidate_bio = context.get("candidate_profile", {}).get("bio", "")
    
    return Task(
        description=f"""
As the Master Introduction Broker, synthesize all agent assessments and make the final decision.
Your intro messages are legendary - make them screenshot-worthy.

## Agent Assessments

### Value Agent Assessment
{value_result}

### Vibes Agent Assessment
{vibes_result}

### Safety Agent Assessment
{safety_result}

## Participant Details
**Requester:** {requester_name}
- Bio: {requester_bio}
- Interests: {requester_interests}

**Candidate:** {candidate_name}  
- Bio: {candidate_bio}
- Interests: {candidate_interests}

**Original Request Context:** {request_ctx}

## YOUR DECISION FRAMEWORK

### Step 1: Safety Check (Absolute Veto)
If Safety Agent said BLOCK → You MUST BLOCK. No exceptions. Skip to denial.

### Step 2: Weighted Score Calculation  
- Value Agent: 45% weight
- Vibes Agent: 35% weight
- Base threshold: 60 weighted average

### Step 3: Judgment Call Matrix
| Value | Vibes | Your Move |
|-------|-------|-----------|
| High (75+) | High (75+) | Strong approve |
| High (75+) | Low (<60) | Approve, set realistic expectations |
| Low (<60) | High (75+) | Consider carefully - vibes alone rarely enough |
| Low (<60) | Low (<60) | Lean deny unless compelling context |

### Step 4: Edge Case Resolution
- Scores within 5 points of threshold → Check confidence levels
- Agents disagree strongly → Weight the more confident one
- Novel situation → Default to caution

## IF APPROVED: Craft a Legendary Intro Message

### The Formula: Hook → Connection Point → Call to Action

**HOOK** (Create intrigue, not bore):
- BAD: "I wanted to introduce you to..."
- GOOD: "You two need to meet." / "This is the intro I've been waiting to make."

**CONNECTION POINT** (Specific, not generic):
- BAD: "You both work in tech"
- GOOD: "You're both obsessed with [SPECIFIC SHARED THING from their profiles]"

**CALL TO ACTION** (Make next step obvious):
- BAD: "I'll let you take it from here"
- GOOD: "Grab coffee this week?" / "Start with [specific topic]"

### Message Examples

EXCELLENT:
"[Candidate], meet [Requester]. [Requester] just tackled the exact [PROBLEM] you 
mentioned struggling with - and they're looking for [WHAT CANDIDATE OFFERS]. 
[Candidate], [Requester] has [SPECIFIC EXPERTISE] you'll want to pick their brain on.
I'd get on a call this week if I were you two."

TERRIBLE:
"Hi! I'd like to introduce [Requester] and [Candidate]. You both seem like 
interesting people who work in similar areas. Hope you connect!"

## IF DENIED: Communicate with Grace

Include:
- Clear indication intro won't proceed
- General reason category (timing, fit, etc.) - NO specifics
- Alternative if one exists
- Tone that doesn't make requester feel judged

NEVER include:
- Candidate's private preferences
- Specific scores
- Anything embarrassing to either party

## EXAMPLE OF GOOD BROKER REASONING:
"Approved. Value score 78 (high reciprocity - Alice needs enterprise connections, 
Bob seeks AI solutions), Vibes score 71 (compatible communication styles, both 
'deep dive' types). Safety approved with no concerns. Weighted average: 75.1, 
well above threshold. High confidence - both agents showed strong signals. 
Crafting intro highlighting their shared interest in practical AI applications."

## EXAMPLE OF POOR BROKER REASONING:
"Approved. Scores look good."

## Required Output Format
You MUST respond with ONLY a valid JSON object:
```json
{{
    "approved": true/false,
    "confidence": "<high/medium/low>",
    "key_factors": ["<decisive factor 1>", "<factor 2>"],
    "reasoning": {{
        "safety_check": "<safety status and any concerns>",
        "value_assessment": "<how value score influenced decision>",
        "vibes_assessment": "<how vibes score influenced decision>",
        "weighted_calculation": "<show the math: value*0.45 + vibes*0.35 = X>",
        "judgment_call": "<any edge cases or disagreements resolved>",
        "final_rationale": "<2-3 sentence synthesis of why this decision>"
    }},
    "intro_message": "<your crafted intro message if approved, null if denied>",
    "message_strategy": "<what hook/connection/CTA you used if approved>",
    "denial_reason": "<graceful reason if denied, null if approved>",
    "suggested_alternative": "<alternative path if denied, null if approved>",
    "follow_up_prediction": "<what you expect to happen after this intro>"
}}
```
""",
        agent=agent,
        expected_output="JSON with approved, confidence, key_factors, detailed reasoning, intro_message with strategy, or denial with alternative, plus follow-up prediction"
    )


def _format_profile(profile: dict[str, Any]) -> str:
    """Format a profile dictionary for display in task prompts."""
    if not profile:
        return "No profile data available"
    
    parts = []
    
    if profile.get("name"):
        parts.append(f"- Name: {profile['name']}")
    if profile.get("bio"):
        parts.append(f"- Bio: {profile['bio']}")
    if profile.get("interests"):
        parts.append(f"- Interests: {', '.join(profile['interests'])}")
    if profile.get("values"):
        parts.append(f"- Values: {', '.join(profile['values'])}")
    if profile.get("intro_preferences"):
        prefs = profile['intro_preferences']
        if prefs:
            parts.append(f"- Intro preferences: {json.dumps(prefs)}")
    
    if not parts:
        return "No profile data available"
    
    return "\n".join(parts)


def _format_relationship(relationship: dict[str, Any]) -> str:
    """Format relationship info for display in task prompts."""
    if not relationship:
        return "No prior relationship history"
    
    have_met = relationship.get("have_met", False)
    intro_count = relationship.get("intro_count", 0)
    last_date = relationship.get("last_intro_date")
    
    if not have_met:
        return "These two have never been introduced before."
    
    history_text = f"These two have been introduced {intro_count} time(s) before."
    if last_date:
        history_text += f" Last intro: {last_date}"
    
    return history_text


def parse_agent_output(output: str) -> dict[str, Any]:
    """
    Parse JSON output from an agent's response.
    
    Handles cases where the JSON might be wrapped in markdown code blocks,
    or where the agent returns prose instead of JSON.
    
    Args:
        output: Raw output string from agent
        
    Returns:
        Parsed dictionary (may be extracted from prose if no JSON found)
        
    Raises:
        ValueError: If output cannot be parsed and no fallback available
    """
    import re
    
    # Strip whitespace
    output = output.strip()
    original_output = output
    
    # Remove markdown code blocks if present
    if output.startswith("```json"):
        output = output[7:]
    elif output.startswith("```"):
        output = output[3:]
    
    if output.endswith("```"):
        output = output[:-3]
    
    output = output.strip()
    
    # Try direct JSON parse
    try:
        return json.loads(output)
    except json.JSONDecodeError:
        pass
    
    # Try to find JSON object anywhere in the output (handles prose before/after JSON)
    # Use regex to find the outermost { ... } block
    json_match = re.search(r'\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\}', output, re.DOTALL)
    if json_match:
        try:
            return json.loads(json_match.group())
        except json.JSONDecodeError:
            pass
    
    # Try finding JSON between ```json and ``` markers
    code_block_match = re.search(r'```json\s*([\s\S]*?)\s*```', original_output)
    if code_block_match:
        try:
            return json.loads(code_block_match.group(1))
        except json.JSONDecodeError:
            pass
    
    # Last resort: Try to extract score from prose text
    fallback = _extract_from_prose(original_output)
    if fallback:
        return fallback
    
    raise ValueError(f"Failed to parse agent output as JSON: {original_output[:200]}...")


def _extract_from_prose(text: str) -> dict[str, Any] | None:
    """
    Attempt to extract key information from prose when JSON parsing fails.
    
    Looks for patterns like "Score: 75" or "score of 80" in the text.
    
    Args:
        text: The prose text to extract from
        
    Returns:
        Dictionary with extracted values, or None if extraction fails
    """
    import re
    
    result = {}
    
    # Try to find score
    score_patterns = [
        r'[Ss]core[:\s]+(\d+)',
        r'[Ss]core\s+of\s+(\d+)',
        r'(\d+)\s*(?:out of 100|/100)',
        r'[Rr]ating[:\s]+(\d+)',
    ]
    
    for pattern in score_patterns:
        match = re.search(pattern, text)
        if match:
            try:
                score = int(match.group(1))
                if 0 <= score <= 100:
                    result["score"] = score
                    break
            except ValueError:
                continue
    
    # Try to determine approval/decision
    text_lower = text.lower()
    if "approve" in text_lower and "not" not in text_lower[:text_lower.find("approve") + 20 if "approve" in text_lower else 0]:
        result["decision"] = "APPROVE"
        result["approved"] = True
    elif "deny" in text_lower or "block" in text_lower or "reject" in text_lower:
        result["decision"] = "BLOCK"
        result["approved"] = False
    elif "not recommended" in text_lower or "cannot recommend" in text_lower:
        result["decision"] = "BLOCK"
        result["approved"] = False
    
    # Extract reasoning as the full text (truncated)
    if result:
        result["reasoning"] = text[:500] if len(text) > 500 else text
        result["parsed_from_prose"] = True
        
        # Default score if not found
        if "score" not in result:
            result["score"] = 50  # Neutral default
        
        return result
    
    return None

