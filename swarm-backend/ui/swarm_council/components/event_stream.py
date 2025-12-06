"""
Event Stream Component

Displays a filterable, scrollable list of events from the Swarm system.
Events are shown as expandable cards with color-coding by type.
"""

import sys
from pathlib import Path

# Add project root to path for imports
project_root = Path(__file__).parent.parent.parent.parent
sys.path.insert(0, str(project_root))

import streamlit as st
import json
from typing import Any

from ui.swarm_council.services.event_store import get_event_store
from ui.swarm_council.utils.formatters import (
    format_timestamp,
    format_phone,
    get_event_color,
    get_event_icon,
    get_decision_color,
    truncate_text,
)


def render_event_card(event: dict[str, Any], index: int) -> None:
    """
    Render a single event as an expandable card.
    
    Args:
        event: Event dictionary to display
        index: Index for unique key generation
    """
    event_type = event.get("type", "unknown")
    timestamp = format_timestamp(event.get("timestamp"))
    event_id = event.get("event_id", "")[:8]
    color = get_event_color(event_type)
    icon = get_event_icon(event_type)
    
    # Build header text based on event type
    header_parts = [f"{icon} {event_type.replace('_', ' ').title()}"]
    
    if event_type == "intro_request":
        requester = format_phone(event.get("requester_phone"))
        candidate = format_phone(event.get("candidate_phone"))
        header_parts.append(f"| {requester} → {candidate}")
    elif event_type == "decision":
        approved = event.get("approved")
        decision_text = "✅ Approved" if approved else "❌ Denied"
        decision_color = get_decision_color(approved)
        header_parts.append(f"| {decision_text}")
    elif event_type == "vote":
        agent = event.get("agent_name", "unknown").title()
        score = event.get("score", 0)
        header_parts.append(f"| {agent}: {score:.0f}")
    elif event_type == "audit":
        action = event.get("action", "").replace("_", " ").title()
        header_parts.append(f"| {action}")
    
    header_parts.append(f"| {timestamp}")
    header_text = " ".join(header_parts)
    
    # Create expandable section
    with st.expander(header_text, expanded=False):
        # Quick summary based on event type
        if event_type == "intro_request":
            col1, col2 = st.columns(2)
            with col1:
                st.markdown(f"**Requester:** {event.get('requester_phone', 'N/A')}")
                st.markdown(f"**Candidate:** {event.get('candidate_phone', 'N/A')}")
            with col2:
                st.markdown(f"**Chat ID:** {event.get('chat_id', 'N/A')}")
                st.markdown(f"**Message ID:** {event.get('message_id', 'N/A')}")
            
            context = event.get("context")
            if context:
                st.markdown(f"**Context:** {context}")
        
        elif event_type == "decision":
            approved = event.get("approved")
            
            # Decision status with color
            if approved:
                st.success("✅ Introduction Approved")
            else:
                st.error("❌ Introduction Denied")
            
            col1, col2 = st.columns(2)
            with col1:
                st.markdown(f"**Requester:** {event.get('requester_phone', 'N/A')}")
                st.markdown(f"**Candidate:** {event.get('candidate_phone', 'N/A')}")
            with col2:
                # Agent scores
                scores = event.get("agent_scores", {})
                if scores:
                    st.markdown("**Agent Scores:**")
                    for agent, score in scores.items():
                        score_color = "#50C878" if score >= 70 else "#F39C12" if score >= 40 else "#E74C3C"
                        st.markdown(f"- {agent.title()}: <span style='color:{score_color}'>{score:.0f}</span>", unsafe_allow_html=True)
            
            # Suggested message
            message = event.get("suggested_message")
            if message:
                st.info(f"**Intro Message:** {message}")
            
            # Reasoning
            reasoning = event.get("reasoning", {})
            if reasoning:
                with st.expander("View Reasoning"):
                    st.json(reasoning)
        
        elif event_type == "vote":
            col1, col2 = st.columns(2)
            with col1:
                st.markdown(f"**Agent:** {event.get('agent_name', 'N/A').title()}")
                score = event.get("score", 0)
                score_color = "#50C878" if score >= 70 else "#F39C12" if score >= 40 else "#E74C3C"
                st.markdown(f"**Score:** <span style='color:{score_color};font-size:1.5rem;font-weight:bold'>{score:.0f}</span>", unsafe_allow_html=True)
            with col2:
                approved = event.get("approved")
                if approved:
                    st.success("Approved")
                else:
                    st.error("Rejected")
            
            reasoning = event.get("reasoning", "")
            if reasoning:
                st.markdown(f"**Reasoning:** {reasoning}")
        
        elif event_type == "audit":
            st.markdown(f"**Action:** {event.get('action', 'N/A')}")
            st.markdown(f"**Actor:** {event.get('actor', 'N/A')}")
            
            details = event.get("details", {})
            if details:
                with st.expander("Details"):
                    st.json(details)
            
            final_decision = event.get("final_decision")
            if final_decision is not None:
                if final_decision:
                    st.success("Final Decision: Approved")
                else:
                    st.error("Final Decision: Denied")
        
        # Raw JSON toggle
        with st.expander("View Raw JSON"):
            st.code(json.dumps(event, indent=2, default=str), language="json")


def render_event_stream(
    event_type_filter: str = "All",
    max_events: int = 50
) -> None:
    """
    Render the event stream panel.
    
    Args:
        event_type_filter: Filter events by type ("All" for no filter)
        max_events: Maximum number of events to display
    """
    event_store = get_event_store()
    
    # Get filtered events
    filter_type = None if event_type_filter == "All" else event_type_filter
    events = event_store.get_events(
        event_type=filter_type,
        limit=max_events,
        newest_first=True
    )
    
    # Show count and filter info
    total_count = event_store.count()
    filtered_count = len(events)
    
    st.caption(
        f"Showing {filtered_count} events"
        + (f" (filtered from {total_count})" if filter_type else f" of {total_count}")
    )
    
    if not events:
        st.info(
            "No events yet. Events will appear here as they arrive from Kafka, "
            "or you can inject test events using the Demo Controls."
        )
        return
    
    # Create a scrollable container for events
    container = st.container()
    
    with container:
        for i, event in enumerate(events):
            render_event_card(event, i)


def render_event_mini_card(event: dict[str, Any]) -> None:
    """
    Render a minimal event card for compact displays.
    
    Args:
        event: Event dictionary to display
    """
    event_type = event.get("type", "unknown")
    timestamp = format_timestamp(event.get("timestamp"))
    icon = get_event_icon(event_type)
    color = get_event_color(event_type)
    
    st.markdown(f"""
        <div style="
            background: linear-gradient(135deg, #1a1a2e 0%, #16213e 100%);
            border-left: 3px solid {color};
            padding: 0.5rem;
            margin: 0.25rem 0;
            border-radius: 4px;
            font-size: 0.85rem;
        ">
            <span>{icon}</span>
            <strong>{event_type.replace('_', ' ').title()}</strong>
            <span style="color: #666; float: right;">{timestamp}</span>
        </div>
    """, unsafe_allow_html=True)

