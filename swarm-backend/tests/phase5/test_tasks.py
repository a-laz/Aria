"""
Tests for Task Definitions

Tests that tasks are properly created with correct descriptions
and expected outputs.
"""

import pytest
import json
from crewai import Task

from src.agents import (
    create_value_agent,
    create_vibes_agent,
    create_safety_timing_agent,
    create_broker_agent,
)
from src.engine.tasks import (
    create_value_task,
    create_vibes_task,
    create_safety_task,
    create_broker_task,
    parse_agent_output,
    _format_profile,
    _format_relationship,
)


@pytest.fixture
def value_agent():
    """Create a value agent for testing."""
    return create_value_agent()


@pytest.fixture
def vibes_agent():
    """Create a vibes agent for testing."""
    return create_vibes_agent()


@pytest.fixture
def safety_agent():
    """Create a safety agent for testing."""
    return create_safety_timing_agent()


@pytest.fixture
def broker_agent():
    """Create a broker agent for testing."""
    return create_broker_agent()


@pytest.fixture
def sample_context():
    """Sample context for task creation."""
    return {
        "requester_profile": {
            "name": "Alice",
            "bio": "AI researcher",
            "interests": ["machine learning", "startups"],
            "values": ["innovation", "collaboration"],
        },
        "candidate_profile": {
            "name": "Bob",
            "bio": "Product manager",
            "interests": ["AI products", "startups"],
            "values": ["growth", "collaboration"],
        },
        "relationship": {
            "have_met": False,
            "intro_count": 0,
            "shared_history": [],
        },
        "request_context": "Would love to connect about AI products",
        "candidate_opt_in": True,
        "recent_intros": 2,
        "requester_frequency": 0.5,
        "flags": [],
    }


class TestValueTask:
    """Tests for Value Agent task creation."""
    
    def test_create_value_task_returns_task(self, value_agent, sample_context):
        """Should return a CrewAI Task instance."""
        task = create_value_task(value_agent, sample_context)
        assert isinstance(task, Task)
    
    def test_value_task_has_agent(self, value_agent, sample_context):
        """Task should have the agent assigned."""
        task = create_value_task(value_agent, sample_context)
        assert task.agent == value_agent
    
    def test_value_task_description_includes_profiles(self, value_agent, sample_context):
        """Description should include profile data."""
        task = create_value_task(value_agent, sample_context)
        assert "Alice" in task.description
        assert "Bob" in task.description
    
    def test_value_task_description_includes_values(self, value_agent, sample_context):
        """Description should include values."""
        task = create_value_task(value_agent, sample_context)
        assert "innovation" in task.description
        assert "collaboration" in task.description
    
    def test_value_task_expected_output_format(self, value_agent, sample_context):
        """Expected output should specify JSON format."""
        task = create_value_task(value_agent, sample_context)
        assert "JSON" in task.expected_output
        assert "score" in task.expected_output
    
    def test_value_task_with_empty_profiles(self, value_agent):
        """Should handle empty profiles gracefully."""
        context = {"requester_profile": {}, "candidate_profile": {}}
        task = create_value_task(value_agent, context)
        assert task is not None
        assert "No profile data available" in task.description


class TestVibesTask:
    """Tests for Vibes Agent task creation."""
    
    def test_create_vibes_task_returns_task(self, vibes_agent, sample_context):
        """Should return a CrewAI Task instance."""
        task = create_vibes_task(vibes_agent, sample_context)
        assert isinstance(task, Task)
    
    def test_vibes_task_has_agent(self, vibes_agent, sample_context):
        """Task should have the agent assigned."""
        task = create_vibes_task(vibes_agent, sample_context)
        assert task.agent == vibes_agent
    
    def test_vibes_task_description_includes_interests(self, vibes_agent, sample_context):
        """Description should include interests."""
        task = create_vibes_task(vibes_agent, sample_context)
        assert "machine learning" in task.description
        assert "startups" in task.description
    
    def test_vibes_task_description_includes_relationship(self, vibes_agent, sample_context):
        """Description should include relationship info."""
        task = create_vibes_task(vibes_agent, sample_context)
        assert "never been introduced" in task.description.lower()
    
    def test_vibes_task_expected_output_format(self, vibes_agent, sample_context):
        """Expected output should specify JSON format."""
        task = create_vibes_task(vibes_agent, sample_context)
        assert "JSON" in task.expected_output
        assert "score" in task.expected_output


class TestSafetyTask:
    """Tests for Safety Agent task creation."""
    
    def test_create_safety_task_returns_task(self, safety_agent, sample_context):
        """Should return a CrewAI Task instance."""
        task = create_safety_task(safety_agent, sample_context)
        assert isinstance(task, Task)
    
    def test_safety_task_has_agent(self, safety_agent, sample_context):
        """Task should have the agent assigned."""
        task = create_safety_task(safety_agent, sample_context)
        assert task.agent == safety_agent
    
    def test_safety_task_includes_opt_in_status(self, safety_agent, sample_context):
        """Description should include opt-in status."""
        task = create_safety_task(safety_agent, sample_context)
        assert "opt-in" in task.description.lower() or "True" in task.description
    
    def test_safety_task_includes_rate_info(self, safety_agent, sample_context):
        """Description should include rate limiting info."""
        task = create_safety_task(safety_agent, sample_context)
        assert "2" in task.description  # recent_intros
        assert "0.50" in task.description  # requester_frequency
    
    def test_safety_task_expected_output_format(self, safety_agent, sample_context):
        """Expected output should specify APPROVE/BLOCK decision."""
        task = create_safety_task(safety_agent, sample_context)
        assert "JSON" in task.expected_output
        assert "APPROVE" in task.expected_output or "BLOCK" in task.expected_output


class TestBrokerTask:
    """Tests for Broker Agent task creation."""
    
    def test_create_broker_task_returns_task(self, broker_agent, sample_context):
        """Should return a CrewAI Task instance."""
        value_result = '{"score": 75, "reasoning": "Good alignment"}'
        vibes_result = '{"score": 80, "reasoning": "Great vibes"}'
        safety_result = '{"decision": "APPROVE", "reasoning": "All clear"}'
        
        task = create_broker_task(
            broker_agent, sample_context,
            value_result, vibes_result, safety_result
        )
        assert isinstance(task, Task)
    
    def test_broker_task_includes_agent_results(self, broker_agent, sample_context):
        """Description should include other agent results."""
        value_result = '{"score": 75, "reasoning": "Good alignment"}'
        vibes_result = '{"score": 80, "reasoning": "Great vibes"}'
        safety_result = '{"decision": "APPROVE", "reasoning": "All clear"}'
        
        task = create_broker_task(
            broker_agent, sample_context,
            value_result, vibes_result, safety_result
        )
        
        assert "75" in task.description
        assert "80" in task.description
        assert "APPROVE" in task.description
    
    def test_broker_task_expected_output_format(self, broker_agent, sample_context):
        """Expected output should specify approval decision."""
        task = create_broker_task(
            broker_agent, sample_context,
            "{}", "{}", "{}"
        )
        assert "JSON" in task.expected_output
        assert "approved" in task.expected_output


class TestParseAgentOutput:
    """Tests for agent output parsing."""
    
    def test_parse_clean_json(self):
        """Should parse clean JSON."""
        output = '{"score": 75, "reasoning": "Good match"}'
        result = parse_agent_output(output)
        assert result["score"] == 75
        assert result["reasoning"] == "Good match"
    
    def test_parse_json_with_markdown(self):
        """Should parse JSON wrapped in markdown code blocks."""
        output = '```json\n{"score": 80}\n```'
        result = parse_agent_output(output)
        assert result["score"] == 80
    
    def test_parse_json_with_backticks_only(self):
        """Should parse JSON wrapped in plain backticks."""
        output = '```\n{"score": 65}\n```'
        result = parse_agent_output(output)
        assert result["score"] == 65
    
    def test_parse_json_with_surrounding_text(self):
        """Should extract JSON from surrounding text."""
        output = 'Here is my analysis: {"score": 70} as you can see.'
        result = parse_agent_output(output)
        assert result["score"] == 70
    
    def test_parse_invalid_json_raises(self):
        """Should raise ValueError for invalid JSON."""
        with pytest.raises(ValueError):
            parse_agent_output("This is not JSON at all")
    
    def test_parse_nested_json(self):
        """Should parse nested JSON structures."""
        output = '{"score": 85, "details": {"sub": "value"}}'
        result = parse_agent_output(output)
        assert result["score"] == 85
        assert result["details"]["sub"] == "value"
    
    def test_parse_json_with_whitespace(self):
        """Should handle extra whitespace."""
        output = '   \n  {"score": 90}  \n  '
        result = parse_agent_output(output)
        assert result["score"] == 90


class TestFormatProfile:
    """Tests for profile formatting helper."""
    
    def test_format_empty_profile(self):
        """Should handle empty profile."""
        result = _format_profile({})
        assert "No profile data available" in result
    
    def test_format_none_profile(self):
        """Should handle None profile."""
        result = _format_profile(None)
        assert "No profile data available" in result
    
    def test_format_full_profile(self):
        """Should format all profile fields."""
        profile = {
            "name": "Alice",
            "bio": "Developer",
            "interests": ["AI", "Python"],
            "values": ["innovation"],
            "intro_preferences": {"max_per_week": 5},
        }
        result = _format_profile(profile)
        
        assert "Alice" in result
        assert "Developer" in result
        assert "AI" in result
        assert "Python" in result
        assert "innovation" in result
    
    def test_format_partial_profile(self):
        """Should handle partial profile."""
        profile = {"name": "Bob"}
        result = _format_profile(profile)
        
        assert "Bob" in result
        assert "Bio" not in result


class TestFormatRelationship:
    """Tests for relationship formatting helper."""
    
    def test_format_empty_relationship(self):
        """Should handle empty relationship."""
        result = _format_relationship({})
        assert "No prior relationship" in result
    
    def test_format_none_relationship(self):
        """Should handle None relationship."""
        result = _format_relationship(None)
        assert "No prior relationship" in result
    
    def test_format_no_previous_meeting(self):
        """Should indicate no previous meeting."""
        relationship = {"have_met": False, "intro_count": 0}
        result = _format_relationship(relationship)
        assert "never been introduced" in result.lower()
    
    def test_format_previous_meeting(self):
        """Should indicate previous meetings."""
        relationship = {
            "have_met": True,
            "intro_count": 2,
            "last_intro_date": "2024-01-15",
        }
        result = _format_relationship(relationship)
        
        assert "2 time" in result
        assert "2024-01-15" in result

