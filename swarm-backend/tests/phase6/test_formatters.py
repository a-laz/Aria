"""
Tests for Formatter Utilities

Tests all formatting functions used in the Swarm Council UI.
"""

import pytest
from datetime import datetime, timezone

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from ui.swarm_council.utils.formatters import (
    format_timestamp,
    format_timestamp_full,
    format_phone,
    get_event_color,
    get_decision_color,
    get_event_icon,
    format_score,
    get_score_color,
    truncate_text,
    format_agent_name,
    format_reasoning,
)


# ============================================================================
# Timestamp Formatting Tests
# ============================================================================

class TestFormatTimestamp:
    """Test format_timestamp function."""
    
    def test_format_iso_string(self):
        """Test formatting ISO timestamp string."""
        result = format_timestamp("2024-01-15T10:30:45Z")
        assert result == "10:30:45"
    
    def test_format_iso_string_with_timezone(self):
        """Test formatting ISO string with timezone offset."""
        result = format_timestamp("2024-01-15T10:30:45+00:00")
        assert result == "10:30:45"
    
    def test_format_datetime_object(self):
        """Test formatting datetime object."""
        dt = datetime(2024, 1, 15, 10, 30, 45, tzinfo=timezone.utc)
        result = format_timestamp(dt)
        assert result == "10:30:45"
    
    def test_format_none_returns_na(self):
        """Test None returns N/A."""
        result = format_timestamp(None)
        assert result == "N/A"
    
    def test_format_invalid_string(self):
        """Test invalid string returns truncated original."""
        result = format_timestamp("not-a-timestamp")
        assert result == "not-a-timestamp"
    
    def test_format_long_invalid_string_truncated(self):
        """Test long invalid string is truncated to 19 chars."""
        long_string = "this is a very long invalid timestamp string"
        result = format_timestamp(long_string)
        assert len(result) == 19


class TestFormatTimestampFull:
    """Test format_timestamp_full function."""
    
    def test_format_full_iso_string(self):
        """Test full formatting of ISO timestamp."""
        result = format_timestamp_full("2024-01-15T10:30:45Z")
        assert result == "2024-01-15 10:30:45"
    
    def test_format_full_datetime_object(self):
        """Test full formatting of datetime object."""
        dt = datetime(2024, 1, 15, 10, 30, 45, tzinfo=timezone.utc)
        result = format_timestamp_full(dt)
        assert result == "2024-01-15 10:30:45"
    
    def test_format_full_none_returns_na(self):
        """Test None returns N/A."""
        result = format_timestamp_full(None)
        assert result == "N/A"


# ============================================================================
# Phone Formatting Tests
# ============================================================================

class TestFormatPhone:
    """Test format_phone function."""
    
    def test_format_full_phone(self):
        """Test formatting full E.164 phone number."""
        result = format_phone("+15551234567")
        assert result == "+155...4567"
    
    def test_format_short_phone(self):
        """Test short phone number is not masked."""
        result = format_phone("1234567")
        assert result == "1234567"
    
    def test_format_exactly_8_chars(self):
        """Test 8 character phone is not masked."""
        result = format_phone("12345678")
        assert result == "12345678"
    
    def test_format_9_chars_is_masked(self):
        """Test 9+ character phone is masked."""
        result = format_phone("123456789")
        assert result == "1234...6789"
    
    def test_format_none_returns_unknown(self):
        """Test None returns Unknown."""
        result = format_phone(None)
        assert result == "Unknown"
    
    def test_format_empty_string_returns_unknown(self):
        """Test empty string returns Unknown."""
        result = format_phone("")
        assert result == "Unknown"


# ============================================================================
# Event Color Tests
# ============================================================================

class TestGetEventColor:
    """Test get_event_color function."""
    
    def test_intro_request_color(self):
        """Test intro_request returns blue."""
        result = get_event_color("intro_request")
        assert result == "#4A90D9"
    
    def test_decision_color(self):
        """Test decision returns green."""
        result = get_event_color("decision")
        assert result == "#50C878"
    
    def test_vote_color(self):
        """Test vote returns purple."""
        result = get_event_color("vote")
        assert result == "#9B59B6"
    
    def test_audit_color(self):
        """Test audit returns gray."""
        result = get_event_color("audit")
        assert result == "#95A5A6"
    
    def test_opt_in_reply_color(self):
        """Test opt_in_reply returns orange."""
        result = get_event_color("opt_in_reply")
        assert result == "#F39C12"
    
    def test_proposal_color(self):
        """Test proposal returns teal."""
        result = get_event_color("proposal")
        assert result == "#1ABC9C"
    
    def test_unknown_type_returns_default(self):
        """Test unknown type returns default gray."""
        result = get_event_color("unknown_type")
        assert result == "#7F8C8D"


class TestGetDecisionColor:
    """Test get_decision_color function."""
    
    def test_approved_returns_green(self):
        """Test approved decision returns green."""
        result = get_decision_color(True)
        assert result == "#50C878"
    
    def test_denied_returns_red(self):
        """Test denied decision returns red."""
        result = get_decision_color(False)
        assert result == "#E74C3C"
    
    def test_none_returns_gray(self):
        """Test None returns gray."""
        result = get_decision_color(None)
        assert result == "#7F8C8D"


# ============================================================================
# Event Icon Tests
# ============================================================================

class TestGetEventIcon:
    """Test get_event_icon function."""
    
    def test_intro_request_icon(self):
        """Test intro_request returns envelope icon."""
        result = get_event_icon("intro_request")
        assert result == "📨"
    
    def test_decision_icon(self):
        """Test decision returns scales icon."""
        result = get_event_icon("decision")
        assert result == "⚖️"
    
    def test_vote_icon(self):
        """Test vote returns ballot icon."""
        result = get_event_icon("vote")
        assert result == "🗳️"
    
    def test_audit_icon(self):
        """Test audit returns clipboard icon."""
        result = get_event_icon("audit")
        assert result == "📋"
    
    def test_opt_in_reply_icon(self):
        """Test opt_in_reply returns hand icon."""
        result = get_event_icon("opt_in_reply")
        assert result == "✋"
    
    def test_proposal_icon(self):
        """Test proposal returns memo icon."""
        result = get_event_icon("proposal")
        assert result == "📝"
    
    def test_unknown_type_returns_default(self):
        """Test unknown type returns default document icon."""
        result = get_event_icon("unknown_type")
        assert result == "📄"


# ============================================================================
# Score Formatting Tests
# ============================================================================

class TestFormatScore:
    """Test format_score function."""
    
    def test_format_integer_score(self):
        """Test formatting integer score."""
        result = format_score(85.0)
        assert result == "85"
    
    def test_format_decimal_score_rounds(self):
        """Test decimal score is rounded."""
        result = format_score(85.7)
        assert result == "86"
    
    def test_format_zero_score(self):
        """Test zero score."""
        result = format_score(0.0)
        assert result == "0"
    
    def test_format_hundred_score(self):
        """Test 100 score."""
        result = format_score(100.0)
        assert result == "100"
    
    def test_format_none_returns_na(self):
        """Test None returns N/A."""
        result = format_score(None)
        assert result == "N/A"


class TestGetScoreColor:
    """Test get_score_color function."""
    
    def test_high_score_returns_green(self):
        """Test score >= 70 returns green."""
        assert get_score_color(70.0) == "#50C878"
        assert get_score_color(85.0) == "#50C878"
        assert get_score_color(100.0) == "#50C878"
    
    def test_medium_score_returns_orange(self):
        """Test score 40-69 returns orange."""
        assert get_score_color(40.0) == "#F39C12"
        assert get_score_color(55.0) == "#F39C12"
        assert get_score_color(69.0) == "#F39C12"
    
    def test_low_score_returns_red(self):
        """Test score < 40 returns red."""
        assert get_score_color(0.0) == "#E74C3C"
        assert get_score_color(20.0) == "#E74C3C"
        assert get_score_color(39.0) == "#E74C3C"
    
    def test_none_returns_gray(self):
        """Test None returns gray."""
        assert get_score_color(None) == "#7F8C8D"


# ============================================================================
# Text Truncation Tests
# ============================================================================

class TestTruncateText:
    """Test truncate_text function."""
    
    def test_short_text_unchanged(self):
        """Test short text is not truncated."""
        result = truncate_text("Hello", max_length=50)
        assert result == "Hello"
    
    def test_exact_length_unchanged(self):
        """Test text at exact length is not truncated."""
        text = "A" * 50
        result = truncate_text(text, max_length=50)
        assert result == text
    
    def test_long_text_truncated(self):
        """Test long text is truncated with ellipsis."""
        text = "A" * 60
        result = truncate_text(text, max_length=50)
        assert len(result) == 50
        assert result.endswith("...")
    
    def test_custom_max_length(self):
        """Test custom max_length."""
        text = "Hello World!"
        result = truncate_text(text, max_length=8)
        assert len(result) == 8
        assert result == "Hello..."
    
    def test_none_returns_empty(self):
        """Test None returns empty string."""
        result = truncate_text(None)
        assert result == ""
    
    def test_empty_string_returns_empty(self):
        """Test empty string returns empty."""
        result = truncate_text("")
        assert result == ""


# ============================================================================
# Agent Name Formatting Tests
# ============================================================================

class TestFormatAgentName:
    """Test format_agent_name function."""
    
    def test_format_value(self):
        """Test formatting 'value' agent name."""
        result = format_agent_name("value")
        assert result == "Value Agent"
    
    def test_format_vibes(self):
        """Test formatting 'vibes' agent name."""
        result = format_agent_name("vibes")
        assert result == "Vibes Agent"
    
    def test_format_safety(self):
        """Test formatting 'safety' agent name."""
        result = format_agent_name("safety")
        assert result == "Safety Agent"
    
    def test_format_broker(self):
        """Test formatting 'broker' agent name."""
        result = format_agent_name("broker")
        assert result == "Broker"
    
    def test_format_uppercase_input(self):
        """Test uppercase input is handled."""
        result = format_agent_name("VALUE")
        assert result == "Value Agent"
    
    def test_format_unknown_agent(self):
        """Test unknown agent name is title-cased."""
        result = format_agent_name("custom_agent")
        assert result == "Custom_Agent"


# ============================================================================
# Reasoning Formatting Tests
# ============================================================================

class TestFormatReasoning:
    """Test format_reasoning function."""
    
    def test_format_string_reasoning(self):
        """Test string reasoning is returned as-is."""
        result = format_reasoning("This is the reasoning")
        assert result == "This is the reasoning"
    
    def test_format_dict_reasoning(self):
        """Test dict reasoning is formatted."""
        reasoning = {
            "value": "Strong alignment",
            "vibes": "Good compatibility"
        }
        result = format_reasoning(reasoning)
        assert "**Value**:" in result
        assert "Strong alignment" in result
        assert "**Vibes**:" in result
        assert "Good compatibility" in result
    
    def test_format_dict_with_numeric_values(self):
        """Test dict with numeric values."""
        reasoning = {
            "score": 85,
            "confidence": 0.9
        }
        result = format_reasoning(reasoning)
        assert "**Score**:" in result
        assert "85" in result
    
    def test_format_empty_dict(self):
        """Test empty dict returns default message."""
        result = format_reasoning({})
        assert result == "No reasoning provided"
    
    def test_format_dict_with_empty_values(self):
        """Test dict with empty string values."""
        reasoning = {
            "value": "",
            "vibes": ""
        }
        result = format_reasoning(reasoning)
        assert result == "No reasoning provided"
    
    def test_format_none_returns_default(self):
        """Test None returns default message."""
        result = format_reasoning(None)
        assert result == "No reasoning provided"
    
    def test_format_other_type(self):
        """Test other types are converted to string."""
        result = format_reasoning(12345)
        assert result == "12345"


# ============================================================================
# Edge Cases and Integration
# ============================================================================

class TestFormatterEdgeCases:
    """Test edge cases and integration scenarios."""
    
    def test_timestamp_with_microseconds(self):
        """Test timestamp with microseconds."""
        result = format_timestamp("2024-01-15T10:30:45.123456Z")
        assert "10:30:45" in result
    
    def test_international_phone_number(self):
        """Test international phone number formatting."""
        result = format_phone("+442071234567")
        assert result.startswith("+442")
        assert result.endswith("4567")
        assert "..." in result
    
    def test_score_boundary_values(self):
        """Test score color at exact boundaries."""
        # At exactly 70
        assert get_score_color(70.0) == "#50C878"  # Green
        
        # Just below 70
        assert get_score_color(69.9) == "#F39C12"  # Orange
        
        # At exactly 40
        assert get_score_color(40.0) == "#F39C12"  # Orange
        
        # Just below 40
        assert get_score_color(39.9) == "#E74C3C"  # Red
    
    def test_truncate_with_unicode(self):
        """Test truncation with unicode characters."""
        text = "Hello 👋 World! 🌍"
        result = truncate_text(text, max_length=10)
        assert len(result) == 10
    
    def test_mixed_case_event_types(self):
        """Test event colors and icons are case-sensitive."""
        # These should return defaults since they don't match exactly
        assert get_event_color("INTRO_REQUEST") == "#7F8C8D"
        assert get_event_icon("DECISION") == "📄"

