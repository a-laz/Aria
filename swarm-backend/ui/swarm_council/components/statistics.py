"""
Statistics Component

Displays metrics, charts, and statistics about the Swarm system.
"""

import sys
from pathlib import Path

# Add project root to path for imports
project_root = Path(__file__).parent.parent.parent.parent
sys.path.insert(0, str(project_root))

import streamlit as st
import pandas as pd
from typing import Any

from ui.swarm_council.services.event_store import get_event_store


def render_metric_card(label: str, value: Any, delta: Any = None, delta_color: str = "normal") -> None:
    """
    Render a styled metric card.
    
    Args:
        label: Metric label
        value: Metric value
        delta: Optional delta value
        delta_color: Color for delta ("normal", "inverse", "off")
    """
    st.metric(label=label, value=value, delta=delta, delta_color=delta_color)


def render_approval_chart(stats: dict[str, Any]) -> None:
    """
    Render the approval rate donut/pie chart.
    
    Args:
        stats: Statistics dictionary from EventStore
    """
    approved = stats.get("approved_count", 0)
    denied = stats.get("denied_count", 0)
    total = approved + denied
    
    if total == 0:
        st.caption("No decisions yet")
        return
    
    # Create data for chart
    chart_data = pd.DataFrame({
        "Decision": ["Approved", "Denied"],
        "Count": [approved, denied]
    })
    
    # Use Streamlit's bar chart
    st.bar_chart(
        chart_data.set_index("Decision"),
        color=["#50C878"]
    )


def render_agent_scores_chart(stats: dict[str, Any]) -> None:
    """
    Render average agent scores as a bar chart.
    
    Args:
        stats: Statistics dictionary from EventStore
    """
    avg_scores = stats.get("avg_scores", {})
    
    if not avg_scores or all(s == 0 for s in avg_scores.values()):
        st.caption("No agent scores yet")
        return
    
    # Create data for chart
    chart_data = pd.DataFrame({
        "Agent": [name.title() for name in avg_scores.keys()],
        "Score": list(avg_scores.values())
    })
    
    st.bar_chart(
        chart_data.set_index("Agent"),
        color="#9B59B6"
    )


def render_decisions_over_time(event_store) -> None:
    """
    Render decisions over time as an area chart.
    
    Args:
        event_store: EventStore instance
    """
    buckets = event_store.get_decisions_over_time(bucket_count=10)
    
    if not buckets:
        st.caption("Not enough data for timeline")
        return
    
    # Create DataFrame for chart
    chart_data = pd.DataFrame(buckets)
    
    if len(chart_data) > 1:
        st.area_chart(
            chart_data.set_index("index")[["approved", "denied"]],
            color=["#50C878", "#E74C3C"]
        )
    else:
        st.caption("Need more decisions for timeline")


def render_statistics() -> None:
    """Render the statistics dashboard panel."""
    event_store = get_event_store()
    stats = event_store.get_statistics()
    
    # Key metrics
    col1, col2 = st.columns(2)
    
    with col1:
        render_metric_card(
            "Total Requests",
            stats.get("total_requests", 0)
        )
    
    with col2:
        render_metric_card(
            "Decisions",
            stats.get("total_decisions", 0)
        )
    
    # Approval rate with trend
    approval_rate = stats.get("approval_rate", 0)
    recent_rate = stats.get("recent_approval_rate", 0)
    
    delta = None
    if stats.get("total_decisions", 0) > 5:
        delta = f"{recent_rate - approval_rate:+.1f}%"
    
    st.metric(
        "Approval Rate",
        f"{approval_rate:.1f}%",
        delta=delta,
        delta_color="normal"
    )
    
    # Decision breakdown
    st.caption("Decision Breakdown")
    approved = stats.get("approved_count", 0)
    denied = stats.get("denied_count", 0)
    
    if approved + denied > 0:
        col1, col2 = st.columns(2)
        with col1:
            st.markdown(f"✅ **Approved:** {approved}")
        with col2:
            st.markdown(f"❌ **Denied:** {denied}")
        
        # Progress bar for approval rate
        st.progress(approval_rate / 100 if approval_rate else 0)
    
    # Agent scores
    st.caption("Avg Agent Scores")
    avg_scores = stats.get("avg_scores", {})
    
    if avg_scores and any(s > 0 for s in avg_scores.values()):
        for agent, score in avg_scores.items():
            score_color = "#50C878" if score >= 70 else "#F39C12" if score >= 40 else "#E74C3C"
            col1, col2 = st.columns([2, 1])
            with col1:
                st.caption(agent.title())
                st.progress(score / 100 if score else 0)
            with col2:
                st.markdown(f"<span style='color:{score_color};font-weight:bold'>{score:.0f}</span>", unsafe_allow_html=True)
    else:
        st.caption("No scores yet")
    
    # Mini charts section
    with st.expander("📈 Charts", expanded=False):
        st.caption("Decisions Over Time")
        render_decisions_over_time(event_store)
        
        st.caption("Agent Score Distribution")
        render_agent_scores_chart(stats)


def render_compact_statistics() -> None:
    """Render a compact version of statistics for smaller spaces."""
    event_store = get_event_store()
    stats = event_store.get_statistics()
    
    # Single row of key stats
    st.markdown(f"""
        <div style="
            display: flex;
            justify-content: space-around;
            background: linear-gradient(135deg, #16213e 0%, #1a1a2e 100%);
            padding: 1rem;
            border-radius: 8px;
            margin: 0.5rem 0;
        ">
            <div style="text-align: center;">
                <div style="color: #e94560; font-size: 1.5rem; font-weight: bold;">
                    {stats.get('total_requests', 0)}
                </div>
                <div style="color: #a0a0a0; font-size: 0.8rem;">Requests</div>
            </div>
            <div style="text-align: center;">
                <div style="color: #50C878; font-size: 1.5rem; font-weight: bold;">
                    {stats.get('approval_rate', 0):.0f}%
                </div>
                <div style="color: #a0a0a0; font-size: 0.8rem;">Approval</div>
            </div>
            <div style="text-align: center;">
                <div style="color: #9B59B6; font-size: 1.5rem; font-weight: bold;">
                    {stats.get('total_votes', 0)}
                </div>
                <div style="color: #a0a0a0; font-size: 0.8rem;">Votes</div>
            </div>
        </div>
    """, unsafe_allow_html=True)

