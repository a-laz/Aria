"""
Demo Controls Component

Provides controls for injecting test events and simulating the full agent flow.
Useful for demos and testing the UI without a live Kafka connection.
"""

import sys
from pathlib import Path
import uuid
from datetime import datetime, timezone
import random

# Add project root to path for imports
project_root = Path(__file__).parent.parent.parent.parent
sys.path.insert(0, str(project_root))

import streamlit as st
from typing import Any

from ui.swarm_council.services.event_store import get_event_store


# Pre-defined test profiles for demos
TEST_PROFILES = [
    {
        "name": "Alice Chen",
        "phone": "+15551234567",
        "interests": ["AI", "startups", "product management"],
        "values": ["innovation", "collaboration"],
    },
    {
        "name": "Bob Johnson",
        "phone": "+15559876543",
        "interests": ["machine learning", "entrepreneurship", "investing"],
        "values": ["growth", "mentorship"],
    },
    {
        "name": "Carol Williams",
        "phone": "+15555551234",
        "interests": ["design", "UX research", "accessibility"],
        "values": ["empathy", "creativity"],
    },
    {
        "name": "David Park",
        "phone": "+15552223333",
        "interests": ["engineering", "systems design", "open source"],
        "values": ["technical excellence", "community"],
    },
    {
        "name": "Emma Rodriguez",
        "phone": "+15554445555",
        "interests": ["marketing", "growth", "analytics"],
        "values": ["data-driven", "experimentation"],
    },
]

# Sample contexts for intro requests
SAMPLE_CONTEXTS = [
    "Would love to connect about AI products",
    "Looking for a technical co-founder",
    "Interested in discussing startup opportunities",
    "Would be great to get their perspective on growth",
    "They'd be perfect for our advisory board",
    "Could really use their expertise on this project",
]


def generate_event_id() -> str:
    """Generate a unique event ID."""
    return str(uuid.uuid4())


def generate_timestamp() -> str:
    """Generate current timestamp in ISO format."""
    return datetime.now(timezone.utc).isoformat()


def create_intro_request_event(
    requester_phone: str,
    candidate_phone: str,
    context: str | None = None
) -> dict[str, Any]:
    """
    Create an intro request event.
    
    Args:
        requester_phone: Phone of the person requesting the intro
        candidate_phone: Phone of the person to be introduced
        context: Optional context for the request
    """
    return {
        "type": "intro_request",
        "event_id": generate_event_id(),
        "requester_phone": requester_phone,
        "candidate_phone": candidate_phone,
        "message_id": f"msg-{generate_event_id()[:8]}",
        "chat_id": f"chat-{generate_event_id()[:8]}",
        "context": context or random.choice(SAMPLE_CONTEXTS),
        "timestamp": generate_timestamp(),
    }


def create_vote_event(
    intro_request_id: str,
    agent_name: str,
    score: float | None = None,
    approved: bool | None = None,
    reasoning: str | None = None
) -> dict[str, Any]:
    """
    Create a vote event from an agent.
    
    Args:
        intro_request_id: ID of the intro request
        agent_name: Name of the voting agent
        score: Score (0-100), random if not provided
        approved: Whether approved, derived from score if not provided
        reasoning: Reasoning text
    """
    if score is None:
        score = random.uniform(40, 95)
    
    if approved is None:
        approved = score >= 60
    
    sample_reasoning = {
        "value": [
            "Strong alignment on innovation and growth mindset",
            "Shared interest in AI and technology",
            "Complementary professional backgrounds",
            "Both focused on early-stage companies",
        ],
        "vibes": [
            "Similar communication styles",
            "Overlapping social circles suggest good fit",
            "Both known for being collaborative",
            "Mutual connections speak highly of both",
        ],
        "safety": [
            "Both parties opted in to introductions",
            "No previous negative interactions",
            "Request within rate limits",
            "Clean interaction history",
        ],
    }
    
    return {
        "type": "vote",
        "event_id": generate_event_id(),
        "intro_request_id": intro_request_id,
        "agent_name": agent_name,
        "score": round(score, 1),
        "approved": approved,
        "reasoning": reasoning or random.choice(sample_reasoning.get(agent_name, ["Good match"])),
        "timestamp": generate_timestamp(),
    }


def create_decision_event(
    intro_request_id: str,
    requester_phone: str,
    candidate_phone: str,
    approved: bool | None = None,
    agent_scores: dict[str, float] | None = None,
    suggested_message: str | None = None
) -> dict[str, Any]:
    """
    Create a decision event.
    
    Args:
        intro_request_id: ID of the intro request
        requester_phone: Requester's phone
        candidate_phone: Candidate's phone
        approved: Whether approved
        agent_scores: Scores from each agent
        suggested_message: Intro message if approved
    """
    if agent_scores is None:
        # Safety uses binary 100 (APPROVE) or 0 (BLOCK) to match real engine
        safety_approved = random.random() > 0.15
        agent_scores = {
            "value": round(random.uniform(50, 95), 1),
            "vibes": round(random.uniform(50, 95), 1),
            "safety": 100.0 if safety_approved else 0.0,
        }
    
    if approved is None:
        avg_value_vibes = (agent_scores.get("value", 0) + agent_scores.get("vibes", 0)) / 2
        safety_passed = agent_scores.get("safety", 0) == 100
        approved = avg_value_vibes >= 60 and safety_passed
    
    sample_messages = [
        "Hey! I wanted to connect you two - you both share a passion for AI and I think you'd have a great conversation.",
        "Excited to introduce you! You've both been doing amazing work in the startup space.",
        "I thought you two should meet - there's a lot of potential for collaboration here.",
        "Making an intro! You both came to mind when thinking about innovative thinkers.",
    ]
    
    safety_status = "APPROVED - All safety checks passed" if agent_scores.get("safety", 0) == 100 else "BLOCKED - Safety concerns detected"
    reasoning = {
        "value": f"Score: {agent_scores.get('value', 0):.0f} - Strong value alignment detected",
        "vibes": f"Score: {agent_scores.get('vibes', 0):.0f} - Good social compatibility",
        "safety": safety_status,
        "broker": "Aggregated scores indicate a high-quality match" if approved else "Safety veto or insufficient scores",
    }
    
    return {
        "type": "decision",
        "event_id": generate_event_id(),
        "intro_request_id": intro_request_id,
        "requester_phone": requester_phone,
        "candidate_phone": candidate_phone,
        "approved": approved,
        "agent_scores": agent_scores,
        "reasoning": reasoning,
        "suggested_message": suggested_message or (random.choice(sample_messages) if approved else None),
        "timestamp": generate_timestamp(),
    }


def create_audit_event(
    intro_request_id: str,
    action: str,
    actor: str,
    final_decision: bool | None = None
) -> dict[str, Any]:
    """
    Create an audit event.
    
    Args:
        intro_request_id: ID of the related intro request
        action: Action being audited
        actor: Who performed the action
        final_decision: Final decision if applicable
    """
    return {
        "type": "audit",
        "event_id": generate_event_id(),
        "intro_request_id": intro_request_id,
        "action": action,
        "actor": actor,
        "details": {"simulated": True},
        "final_decision": final_decision,
        "timestamp": generate_timestamp(),
    }


def inject_event(event: dict[str, Any]) -> None:
    """
    Inject an event directly into the event store.
    
    Args:
        event: Event dictionary to inject
    """
    event_store = get_event_store()
    event_store.add_event(event)


def simulate_full_flow(requester_idx: int, candidate_idx: int, force_approve: bool | None = None) -> None:
    """
    Simulate the full agent evaluation flow.
    
    Args:
        requester_idx: Index of requester in TEST_PROFILES
        candidate_idx: Index of candidate in TEST_PROFILES
        force_approve: If set, forces the final decision
    """
    requester = TEST_PROFILES[requester_idx]
    candidate = TEST_PROFILES[candidate_idx]
    
    # Generate consistent scores
    value_score = random.uniform(55, 95)
    vibes_score = random.uniform(50, 90)
    # Safety uses binary 100 (APPROVE) or 0 (BLOCK) to match real engine
    safety_approved = force_approve if force_approve is not None else random.random() > 0.15
    safety_score = 100.0 if safety_approved else 0.0
    
    agent_scores = {
        "value": round(value_score, 1),
        "vibes": round(vibes_score, 1),
        "safety": safety_score,
    }
    
    # Determine approval
    if force_approve is not None:
        approved = force_approve
    else:
        avg_value_vibes = (value_score + vibes_score) / 2
        approved = avg_value_vibes >= 60 and safety_approved
    
    # Create intro request
    intro_request = create_intro_request_event(
        requester["phone"],
        candidate["phone"],
        f"Would love to connect {candidate['name']} about {random.choice(requester['interests'])}"
    )
    intro_request_id = intro_request["event_id"]
    
    inject_event(intro_request)
    
    # Create votes from each agent
    for agent in ["value", "vibes", "safety"]:
        vote = create_vote_event(
            intro_request_id,
            agent,
            score=agent_scores[agent],
            approved=agent_scores[agent] >= 60 if agent != "safety" else agent_scores[agent] == 100
        )
        inject_event(vote)
    
    # Create final decision
    decision = create_decision_event(
        intro_request_id,
        requester["phone"],
        candidate["phone"],
        approved=approved,
        agent_scores=agent_scores
    )
    inject_event(decision)
    
    # Create audit event
    audit = create_audit_event(
        intro_request_id,
        "decision_made",
        "broker",
        final_decision=approved
    )
    inject_event(audit)


def render_demo_controls() -> None:
    """Render the demo controls panel."""
    
    st.caption("Inject test events for demonstration")
    
    # Profile selection
    profile_names = [p["name"] for p in TEST_PROFILES]
    
    col1, col2 = st.columns(2)
    with col1:
        requester_idx = st.selectbox(
            "Requester",
            range(len(TEST_PROFILES)),
            format_func=lambda i: TEST_PROFILES[i]["name"],
            key="demo_requester"
        )
    
    with col2:
        # Filter out requester from candidates
        candidate_options = [i for i in range(len(TEST_PROFILES)) if i != requester_idx]
        candidate_idx = st.selectbox(
            "Candidate",
            candidate_options,
            format_func=lambda i: TEST_PROFILES[i]["name"],
            key="demo_candidate"
        )
    
    # Show selected profiles
    requester = TEST_PROFILES[requester_idx]
    candidate = TEST_PROFILES[candidate_idx]
    
    with st.expander("Profile Details", expanded=False):
        col1, col2 = st.columns(2)
        with col1:
            st.markdown(f"**{requester['name']}**")
            st.caption(f"Interests: {', '.join(requester['interests'])}")
            st.caption(f"Values: {', '.join(requester['values'])}")
        with col2:
            st.markdown(f"**{candidate['name']}**")
            st.caption(f"Interests: {', '.join(candidate['interests'])}")
            st.caption(f"Values: {', '.join(candidate['values'])}")
    
    st.divider()
    
    # Quick actions
    st.caption("Quick Actions")
    
    col1, col2, col3 = st.columns(3)
    
    with col1:
        if st.button("✅ Approved Flow", use_container_width=True):
            simulate_full_flow(requester_idx, candidate_idx, force_approve=True)
            st.success("Injected approved flow!")
            st.rerun()
    
    with col2:
        if st.button("❌ Denied Flow", use_container_width=True):
            simulate_full_flow(requester_idx, candidate_idx, force_approve=False)
            st.error("Injected denied flow!")
            st.rerun()
    
    with col3:
        if st.button("🎲 Random Flow", use_container_width=True):
            simulate_full_flow(requester_idx, candidate_idx, force_approve=None)
            st.info("Injected random flow!")
            st.rerun()
    
    st.divider()
    
    # Individual event injection
    with st.expander("Inject Individual Events", expanded=False):
        event_type = st.selectbox(
            "Event Type",
            ["intro_request", "vote", "decision", "audit"],
            key="demo_event_type"
        )
        
        if event_type == "intro_request":
            context = st.text_input("Context", value=random.choice(SAMPLE_CONTEXTS))
            if st.button("Inject Intro Request"):
                event = create_intro_request_event(
                    requester["phone"],
                    candidate["phone"],
                    context
                )
                inject_event(event)
                st.success(f"Injected intro request: {event['event_id'][:8]}")
                st.rerun()
        
        elif event_type == "vote":
            agent_name = st.selectbox("Agent", ["value", "vibes", "safety"])
            if agent_name == "safety":
                # Safety agent uses binary APPROVE/BLOCK
                safety_decision = st.radio("Safety Decision", ["APPROVE (100)", "BLOCK (0)"], horizontal=True)
                score = 100.0 if "APPROVE" in safety_decision else 0.0
                approved = score == 100
            else:
                score = st.slider("Score", 0, 100, 75)
                approved = score >= 60
            if st.button("Inject Vote"):
                event = create_vote_event(
                    generate_event_id(),  # New request ID
                    agent_name,
                    score=float(score),
                    approved=approved
                )
                inject_event(event)
                st.success(f"Injected {agent_name} vote: {score}")
                st.rerun()
        
        elif event_type == "decision":
            approved = st.checkbox("Approved", value=True)
            if st.button("Inject Decision"):
                event = create_decision_event(
                    generate_event_id(),
                    requester["phone"],
                    candidate["phone"],
                    approved=approved
                )
                inject_event(event)
                st.success(f"Injected decision: {'Approved' if approved else 'Denied'}")
                st.rerun()
        
        elif event_type == "audit":
            action = st.text_input("Action", value="decision_made")
            actor = st.text_input("Actor", value="broker")
            if st.button("Inject Audit"):
                event = create_audit_event(
                    generate_event_id(),
                    action,
                    actor
                )
                inject_event(event)
                st.success(f"Injected audit: {action}")
                st.rerun()
    
    # Batch injection for stress testing
    with st.expander("Batch Injection", expanded=False):
        st.caption("Generate multiple events for testing")
        count = st.slider("Number of flows", 1, 20, 5)
        
        if st.button(f"Generate {count} Random Flows"):
            for _ in range(count):
                r_idx = random.randint(0, len(TEST_PROFILES) - 1)
                c_idx = random.choice([i for i in range(len(TEST_PROFILES)) if i != r_idx])
                simulate_full_flow(r_idx, c_idx)
            
            st.success(f"Generated {count} random flows!")
            st.rerun()

