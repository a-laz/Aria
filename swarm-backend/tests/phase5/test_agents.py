"""
Tests for CrewAI Agent Definitions

Tests that all agents are properly configured with correct
roles, goals, and backstories.
"""

import pytest
from crewai import Agent

from src.agents import (
    create_value_agent,
    create_vibes_agent,
    create_safety_timing_agent,
    create_broker_agent,
    VALUE_AGENT_NAME,
    VIBES_AGENT_NAME,
    SAFETY_AGENT_NAME,
    BROKER_AGENT_NAME,
    VALUE_APPROVAL_THRESHOLD,
    VIBES_APPROVAL_THRESHOLD,
    DEFAULT_APPROVAL_THRESHOLD,
    MAX_INTROS_PER_WEEK,
    MAX_REQUEST_FREQUENCY,
    SAFETY_VETO_ENABLED,
)


class TestValueAgent:
    """Tests for the Value Alignment Agent."""
    
    def test_create_value_agent_returns_agent(self):
        """Should return a CrewAI Agent instance."""
        agent = create_value_agent()
        assert isinstance(agent, Agent)
    
    def test_value_agent_role(self):
        """Should have correct role."""
        agent = create_value_agent()
        assert "Value" in agent.role
        assert "Analyst" in agent.role
    
    def test_value_agent_goal(self):
        """Should have goal about value alignment."""
        agent = create_value_agent()
        assert "value" in agent.goal.lower()
        assert "align" in agent.goal.lower()
    
    def test_value_agent_backstory_mentions_values(self):
        """Backstory should mention values analysis."""
        agent = create_value_agent()
        backstory = agent.backstory.lower()
        assert "value" in backstory
        assert "mutual" in backstory
    
    def test_value_agent_no_delegation(self):
        """Value agent should not delegate."""
        agent = create_value_agent()
        assert agent.allow_delegation is False
    
    def test_value_agent_name_constant(self):
        """Should have correct name constant."""
        assert VALUE_AGENT_NAME == "value"
    
    def test_value_approval_threshold(self):
        """Approval threshold should be reasonable."""
        assert 0 <= VALUE_APPROVAL_THRESHOLD <= 100
        assert VALUE_APPROVAL_THRESHOLD == 60


class TestVibesAgent:
    """Tests for the Vibes/Social Compatibility Agent."""
    
    def test_create_vibes_agent_returns_agent(self):
        """Should return a CrewAI Agent instance."""
        agent = create_vibes_agent()
        assert isinstance(agent, Agent)
    
    def test_vibes_agent_role(self):
        """Should have correct role."""
        agent = create_vibes_agent()
        assert "Social" in agent.role or "Compatibility" in agent.role
    
    def test_vibes_agent_goal(self):
        """Should have goal about social compatibility."""
        agent = create_vibes_agent()
        goal = agent.goal.lower()
        assert "social" in goal or "compatibility" in goal
    
    def test_vibes_agent_backstory_mentions_social(self):
        """Backstory should mention social dynamics."""
        agent = create_vibes_agent()
        backstory = agent.backstory.lower()
        assert "social" in backstory
    
    def test_vibes_agent_no_delegation(self):
        """Vibes agent should not delegate."""
        agent = create_vibes_agent()
        assert agent.allow_delegation is False
    
    def test_vibes_agent_name_constant(self):
        """Should have correct name constant."""
        assert VIBES_AGENT_NAME == "vibes"
    
    def test_vibes_approval_threshold(self):
        """Approval threshold should be reasonable."""
        assert 0 <= VIBES_APPROVAL_THRESHOLD <= 100


class TestSafetyTimingAgent:
    """Tests for the Safety & Timing Agent."""
    
    def test_create_safety_agent_returns_agent(self):
        """Should return a CrewAI Agent instance."""
        agent = create_safety_timing_agent()
        assert isinstance(agent, Agent)
    
    def test_safety_agent_role(self):
        """Should have correct role."""
        agent = create_safety_timing_agent()
        assert "Safety" in agent.role or "Timing" in agent.role
    
    def test_safety_agent_goal(self):
        """Should have goal about safety."""
        agent = create_safety_timing_agent()
        goal = agent.goal.lower()
        assert "safe" in goal
    
    def test_safety_agent_backstory_mentions_protection(self):
        """Backstory should mention protecting users."""
        agent = create_safety_timing_agent()
        backstory = agent.backstory.lower()
        assert "protect" in backstory
        assert "spam" in backstory or "unwanted" in backstory
    
    def test_safety_agent_no_delegation(self):
        """Safety agent should not delegate."""
        agent = create_safety_timing_agent()
        assert agent.allow_delegation is False
    
    def test_safety_agent_name_constant(self):
        """Should have correct name constant."""
        assert SAFETY_AGENT_NAME == "safety"
    
    def test_max_intros_per_week(self):
        """Rate limit should be reasonable."""
        assert MAX_INTROS_PER_WEEK >= 1
        assert MAX_INTROS_PER_WEEK <= 20
    
    def test_max_request_frequency(self):
        """Request frequency limit should be reasonable."""
        assert MAX_REQUEST_FREQUENCY >= 0.1
        assert MAX_REQUEST_FREQUENCY <= 10.0


class TestBrokerAgent:
    """Tests for the Broker/Orchestrator Agent."""
    
    def test_create_broker_agent_returns_agent(self):
        """Should return a CrewAI Agent instance."""
        agent = create_broker_agent()
        assert isinstance(agent, Agent)
    
    def test_broker_agent_role(self):
        """Should have correct role."""
        agent = create_broker_agent()
        assert "Broker" in agent.role
    
    def test_broker_agent_goal(self):
        """Should have goal about final decisions."""
        agent = create_broker_agent()
        goal = agent.goal.lower()
        assert "decision" in goal or "final" in goal
    
    def test_broker_agent_backstory_mentions_synthesis(self):
        """Backstory should mention synthesizing input."""
        agent = create_broker_agent()
        backstory = agent.backstory.lower()
        assert "synthesize" in backstory or "final" in backstory
    
    def test_broker_agent_no_delegation(self):
        """Broker agent should not delegate in our setup."""
        agent = create_broker_agent()
        # Note: In original plan it could delegate, but we set False for simplicity
        assert agent.allow_delegation is False
    
    def test_broker_agent_name_constant(self):
        """Should have correct name constant."""
        assert BROKER_AGENT_NAME == "broker"
    
    def test_default_approval_threshold(self):
        """Default threshold should be reasonable."""
        assert 0 <= DEFAULT_APPROVAL_THRESHOLD <= 100
        assert DEFAULT_APPROVAL_THRESHOLD == 60
    
    def test_safety_veto_enabled(self):
        """Safety veto should be enabled by default."""
        assert SAFETY_VETO_ENABLED is True


class TestAgentWithCustomLLM:
    """Tests for passing custom LLM to agents."""
    
    def test_value_agent_accepts_llm(self):
        """Should accept custom LLM parameter."""
        # Pass None to verify parameter is accepted
        agent = create_value_agent(llm=None)
        assert agent is not None
    
    def test_vibes_agent_accepts_llm(self):
        """Should accept custom LLM parameter."""
        agent = create_vibes_agent(llm=None)
        assert agent is not None
    
    def test_safety_agent_accepts_llm(self):
        """Should accept custom LLM parameter."""
        agent = create_safety_timing_agent(llm=None)
        assert agent is not None
    
    def test_broker_agent_accepts_llm(self):
        """Should accept custom LLM parameter."""
        agent = create_broker_agent(llm=None)
        assert agent is not None


class TestAgentImports:
    """Tests that all agents can be imported from the module."""
    
    def test_import_all_creators(self):
        """All creator functions should be importable."""
        from src.agents import (
            create_value_agent,
            create_vibes_agent,
            create_safety_timing_agent,
            create_broker_agent,
        )
        assert callable(create_value_agent)
        assert callable(create_vibes_agent)
        assert callable(create_safety_timing_agent)
        assert callable(create_broker_agent)
    
    def test_import_all_constants(self):
        """All constants should be importable."""
        from src.agents import (
            VALUE_AGENT_NAME,
            VIBES_AGENT_NAME,
            SAFETY_AGENT_NAME,
            BROKER_AGENT_NAME,
            VALUE_APPROVAL_THRESHOLD,
            VIBES_APPROVAL_THRESHOLD,
            DEFAULT_APPROVAL_THRESHOLD,
            MAX_INTROS_PER_WEEK,
            MAX_REQUEST_FREQUENCY,
            SAFETY_VETO_ENABLED,
        )
        # Verify they're all strings or numbers
        assert isinstance(VALUE_AGENT_NAME, str)
        assert isinstance(VIBES_AGENT_NAME, str)
        assert isinstance(SAFETY_AGENT_NAME, str)
        assert isinstance(BROKER_AGENT_NAME, str)
        assert isinstance(VALUE_APPROVAL_THRESHOLD, (int, float))
        assert isinstance(VIBES_APPROVAL_THRESHOLD, (int, float))
        assert isinstance(DEFAULT_APPROVAL_THRESHOLD, (int, float))
        assert isinstance(MAX_INTROS_PER_WEEK, (int, float))
        assert isinstance(MAX_REQUEST_FREQUENCY, (int, float))
        assert isinstance(SAFETY_VETO_ENABLED, bool)

