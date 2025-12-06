"""
Agent Reasoning Component

Visualizes the reasoning and scores from each AI agent for the most recent decision.
Includes score gauges, reasoning breakdowns, and intro message preview.
"""

import sys
from pathlib import Path

# Add project root to path for imports
project_root = Path(__file__).parent.parent.parent.parent
sys.path.insert(0, str(project_root))

import streamlit as st
from typing import Any

from ui.swarm_council.services.event_store import get_event_store
from ui.swarm_council.utils.formatters import (
    format_timestamp_full,
    format_phone,
    format_agent_name,
    get_score_color,
)


def render_score_gauge(agent_name: str, score: float | None, approved: bool | None = None) -> None:
    """
    Render a visual score gauge for an agent.
    
    Args:
        agent_name: Name of the agent
        score: Score from 0-100
        approved: Whether the agent approved (for safety agent)
    """
    if score is None:
        score = 0
    
    score_color = get_score_color(score)
    display_name = format_agent_name(agent_name)
    
    # Determine status icon
    if approved is not None:
        status_icon = "✅" if approved else "❌"
    else:
        status_icon = "✅" if score >= 60 else "⚠️" if score >= 40 else "❌"
    
    # Render the gauge
    st.markdown(f"""
        <div style="
            background: linear-gradient(135deg, #16213e 0%, #1a1a2e 100%);
            border-radius: 10px;
            padding: 1rem;
            margin: 0.5rem 0;
            border-left: 4px solid {score_color};
        ">
            <div style="display: flex; justify-content: space-between; align-items: center;">
                <div>
                    <div style="color: #a0a0a0; font-size: 0.8rem;">{display_name}</div>
                    <div style="color: {score_color}; font-size: 2rem; font-weight: bold;">
                        {score:.0f}
                        <span style="font-size: 1rem; color: #666;">/100</span>
                    </div>
                </div>
                <div style="font-size: 2rem;">{status_icon}</div>
            </div>
            <div style="
                background: #2a2a4e;
                border-radius: 5px;
                height: 8px;
                margin-top: 0.5rem;
                overflow: hidden;
            ">
                <div style="
                    background: {score_color};
                    width: {score}%;
                    height: 100%;
                    border-radius: 5px;
                    transition: width 0.3s ease;
                "></div>
            </div>
        </div>
    """, unsafe_allow_html=True)


def render_reasoning_section(title: str, reasoning: str | dict | None) -> None:
    """
    Render a reasoning section with expandable content.
    
    Args:
        title: Section title
        reasoning: Reasoning text or dict
    """
    if not reasoning:
        return
    
    with st.expander(title, expanded=False):
        if isinstance(reasoning, dict):
            for key, value in reasoning.items():
                if value:
                    st.markdown(f"**{key.title()}:** {value}")
        else:
            st.markdown(reasoning)


def render_intro_message_preview(message: str | None) -> None:
    """
    Render a preview of the intro message.
    
    Args:
        message: The suggested intro message
    """
    if not message:
        st.caption("No intro message available")
        return
    
    st.markdown(f"""
        <div style="
            background: linear-gradient(135deg, #1a4d2e 0%, #2d6a4f 100%);
            border-radius: 10px;
            padding: 1rem;
            margin: 0.5rem 0;
            border-left: 4px solid #50C878;
        ">
            <div style="color: #a0a0a0; font-size: 0.8rem; margin-bottom: 0.5rem;">
                📱 Intro Message Preview
            </div>
            <div style="color: white; font-style: italic;">
                "{message}"
            </div>
        </div>
    """, unsafe_allow_html=True)


def render_timeline(votes: list[dict[str, Any]], decision: dict[str, Any] | None) -> None:
    """
    Render a timeline of agent evaluations.
    
    Args:
        votes: List of vote events
        decision: The final decision event
    """
    if not votes and not decision:
        st.caption("No timeline data available")
        return
    
    st.caption("📅 Evaluation Timeline")
    
    # Sort votes by timestamp
    sorted_votes = sorted(votes, key=lambda v: v.get("timestamp", ""))
    
    for i, vote in enumerate(sorted_votes):
        agent = vote.get("agent_name", "unknown")
        score = vote.get("score", 0)
        approved = vote.get("approved", False)
        timestamp = format_timestamp_full(vote.get("timestamp"))
        
        icon = "✅" if approved else "❌"
        color = get_score_color(score)
        
        st.markdown(f"""
            <div style="
                display: flex;
                align-items: center;
                padding: 0.5rem;
                margin: 0.25rem 0;
                border-left: 2px solid {color};
                padding-left: 1rem;
            ">
                <span style="margin-right: 0.5rem;">{icon}</span>
                <span style="color: #a0a0a0; font-size: 0.85rem;">
                    <strong>{format_agent_name(agent)}</strong> voted 
                    <span style="color: {color};">{score:.0f}</span>
                </span>
                <span style="color: #666; font-size: 0.75rem; margin-left: auto;">
                    {timestamp}
                </span>
            </div>
        """, unsafe_allow_html=True)
    
    # Final decision
    if decision:
        approved = decision.get("approved", False)
        timestamp = format_timestamp_full(decision.get("timestamp"))
        color = "#50C878" if approved else "#E74C3C"
        icon = "⚖️"
        text = "Approved" if approved else "Denied"
        
        st.markdown(f"""
            <div style="
                display: flex;
                align-items: center;
                padding: 0.75rem;
                margin: 0.25rem 0;
                background: linear-gradient(135deg, #16213e 0%, #1a1a2e 100%);
                border-left: 3px solid {color};
                padding-left: 1rem;
                border-radius: 0 5px 5px 0;
            ">
                <span style="margin-right: 0.5rem; font-size: 1.2rem;">{icon}</span>
                <span style="color: white; font-weight: bold;">
                    Final Decision: <span style="color: {color};">{text}</span>
                </span>
                <span style="color: #666; font-size: 0.75rem; margin-left: auto;">
                    {timestamp}
                </span>
            </div>
        """, unsafe_allow_html=True)


def render_agent_reasoning() -> None:
    """Render the agent reasoning panel with the latest decision."""
    event_store = get_event_store()
    
    # Get latest decision
    decision = event_store.get_latest_decision()
    
    if not decision:
        st.info(
            "No decisions yet. Agent reasoning will appear here "
            "once the swarm makes its first decision."
        )
        return
    
    # Decision header
    approved = decision.get("approved", False)
    timestamp = format_timestamp_full(decision.get("timestamp"))
    
    if approved:
        st.success(f"✅ Latest Decision: **APPROVED** ({timestamp})")
    else:
        st.error(f"❌ Latest Decision: **DENIED** ({timestamp})")
    
    # Participants
    requester = decision.get("requester_phone", "N/A")
    candidate = decision.get("candidate_phone", "N/A")
    
    st.markdown(f"""
        <div style="
            background: linear-gradient(135deg, #16213e 0%, #1a1a2e 100%);
            border-radius: 8px;
            padding: 0.75rem;
            margin: 0.5rem 0;
        ">
            <div style="color: #a0a0a0; font-size: 0.8rem;">Participants</div>
            <div style="display: flex; align-items: center; margin-top: 0.25rem;">
                <span style="color: white;">{format_phone(requester)}</span>
                <span style="color: #e94560; margin: 0 0.5rem;">→</span>
                <span style="color: white;">{format_phone(candidate)}</span>
            </div>
        </div>
    """, unsafe_allow_html=True)
    
    # Agent scores section
    st.caption("🤖 Agent Evaluations")
    
    agent_scores = decision.get("agent_scores", {})
    reasoning = decision.get("reasoning", {})
    
    # Render score gauges for each agent
    for agent_name in ["value", "vibes", "safety"]:
        score = agent_scores.get(agent_name)
        if score is not None:
            render_score_gauge(
                agent_name,
                score,
                approved=score >= 60 if agent_name != "safety" else score == 100
            )
            
            # Show reasoning if available
            agent_reasoning = reasoning.get(agent_name) if isinstance(reasoning, dict) else None
            if agent_reasoning:
                with st.expander(f"View {format_agent_name(agent_name)} Reasoning"):
                    if isinstance(agent_reasoning, dict):
                        for key, value in agent_reasoning.items():
                            st.markdown(f"**{key}:** {value}")
                    else:
                        st.markdown(agent_reasoning)
    
    # Intro message preview (if approved)
    if approved:
        st.divider()
        render_intro_message_preview(decision.get("suggested_message"))
    
    # Get related votes for timeline
    intro_request_id = decision.get("intro_request_id")
    votes = event_store.get_votes(intro_request_id) if intro_request_id else []
    
    # Timeline section
    st.divider()
    render_timeline(votes, decision)
    
    # Full reasoning expander
    if reasoning:
        st.divider()
        with st.expander("📋 Full Reasoning Details"):
            st.json(reasoning)


def render_no_data_placeholder() -> None:
    """Render a placeholder when no data is available."""
    st.markdown("""
        <div style="
            text-align: center;
            padding: 2rem;
            color: #666;
        ">
            <div style="font-size: 3rem; margin-bottom: 1rem;">🤖</div>
            <div>Waiting for agent evaluations...</div>
            <div style="font-size: 0.8rem; margin-top: 0.5rem;">
                Use Demo Controls to inject test events
            </div>
        </div>
    """, unsafe_allow_html=True)

