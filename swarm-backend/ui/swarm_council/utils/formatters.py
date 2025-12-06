"""
Display Formatters for Swarm Council UI

Utility functions for formatting data for display in the UI.
"""

from datetime import datetime
from typing import Any


def format_timestamp(timestamp: str | datetime | None) -> str:
    """
    Format a timestamp for display.
    
    Args:
        timestamp: ISO timestamp string or datetime object
        
    Returns:
        Human-readable timestamp string
    """
    if not timestamp:
        return "N/A"
    
    if isinstance(timestamp, str):
        try:
            # Handle ISO format with timezone
            if timestamp.endswith("Z"):
                timestamp = timestamp[:-1] + "+00:00"
            dt = datetime.fromisoformat(timestamp)
        except ValueError:
            return timestamp[:19] if len(timestamp) > 19 else timestamp
    else:
        dt = timestamp
    
    return dt.strftime("%H:%M:%S")


def format_timestamp_full(timestamp: str | datetime | None) -> str:
    """
    Format a timestamp with date for display.
    
    Args:
        timestamp: ISO timestamp string or datetime object
        
    Returns:
        Full human-readable timestamp string
    """
    if not timestamp:
        return "N/A"
    
    if isinstance(timestamp, str):
        try:
            if timestamp.endswith("Z"):
                timestamp = timestamp[:-1] + "+00:00"
            dt = datetime.fromisoformat(timestamp)
        except ValueError:
            return timestamp[:19] if len(timestamp) > 19 else timestamp
    else:
        dt = timestamp
    
    return dt.strftime("%Y-%m-%d %H:%M:%S")


def format_phone(phone: str | None) -> str:
    """
    Format a phone number for display (mask middle digits for privacy).
    
    Args:
        phone: E.164 phone number
        
    Returns:
        Formatted phone number
    """
    if not phone:
        return "Unknown"
    
    # Show first 4 and last 4 characters
    if len(phone) > 8:
        return f"{phone[:4]}...{phone[-4:]}"
    return phone


def get_event_color(event_type: str) -> str:
    """
    Get the color for an event type.
    
    Args:
        event_type: Type of event (intro_request, decision, vote, audit)
        
    Returns:
        CSS color string
    """
    colors = {
        "intro_request": "#4A90D9",  # Blue
        "decision": "#50C878",       # Emerald green
        "vote": "#9B59B6",           # Purple
        "audit": "#95A5A6",          # Gray
        "opt_in_reply": "#F39C12",   # Orange
        "proposal": "#1ABC9C",       # Teal
    }
    return colors.get(event_type, "#7F8C8D")


def get_decision_color(approved: bool | None) -> str:
    """
    Get color based on decision outcome.
    
    Args:
        approved: Whether the decision was approved
        
    Returns:
        CSS color string
    """
    if approved is None:
        return "#7F8C8D"  # Gray
    return "#50C878" if approved else "#E74C3C"  # Green or Red


def get_event_icon(event_type: str) -> str:
    """
    Get an icon/emoji for an event type.
    
    Args:
        event_type: Type of event
        
    Returns:
        Emoji string
    """
    icons = {
        "intro_request": "📨",
        "decision": "⚖️",
        "vote": "🗳️",
        "audit": "📋",
        "opt_in_reply": "✋",
        "proposal": "📝",
    }
    return icons.get(event_type, "📄")


def format_score(score: float | None) -> str:
    """
    Format a score for display.
    
    Args:
        score: Score from 0-100
        
    Returns:
        Formatted score string
    """
    if score is None:
        return "N/A"
    return f"{score:.0f}"


def get_score_color(score: float | None) -> str:
    """
    Get color based on score value.
    
    Args:
        score: Score from 0-100
        
    Returns:
        CSS color string
    """
    if score is None:
        return "#7F8C8D"
    
    if score >= 70:
        return "#50C878"  # Green
    elif score >= 40:
        return "#F39C12"  # Orange
    else:
        return "#E74C3C"  # Red


def truncate_text(text: str | None, max_length: int = 50) -> str:
    """
    Truncate text to a maximum length.
    
    Args:
        text: Text to truncate
        max_length: Maximum length
        
    Returns:
        Truncated text with ellipsis if needed
    """
    if not text:
        return ""
    
    if len(text) <= max_length:
        return text
    
    return text[:max_length - 3] + "..."


def format_agent_name(agent_name: str) -> str:
    """
    Format an agent name for display.
    
    Args:
        agent_name: Internal agent name
        
    Returns:
        Human-readable agent name
    """
    names = {
        "value": "Value Agent",
        "vibes": "Vibes Agent",
        "safety": "Safety Agent",
        "broker": "Broker",
    }
    return names.get(agent_name.lower(), agent_name.title())


def format_reasoning(reasoning: dict[str, Any] | str | None) -> str:
    """
    Format agent reasoning for display.
    
    Args:
        reasoning: Reasoning dict or string
        
    Returns:
        Formatted reasoning string
    """
    if not reasoning:
        return "No reasoning provided"
    
    if isinstance(reasoning, str):
        return reasoning
    
    if isinstance(reasoning, dict):
        parts = []
        for key, value in reasoning.items():
            if isinstance(value, str) and len(value) > 0:
                parts.append(f"**{key.title()}**: {value}")
            elif isinstance(value, (int, float)):
                parts.append(f"**{key.title()}**: {value}")
        return "\n".join(parts) if parts else "No reasoning provided"
    
    return str(reasoning)

