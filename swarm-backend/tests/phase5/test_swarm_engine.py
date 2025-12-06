"""
Tests for SwarmEngine Orchestration

Tests the main orchestration engine, including context building,
agent coordination, and result processing.
"""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from datetime import datetime, timezone
import json
import tempfile
import os

from src.engine.swarm_engine import SwarmEngine, SwarmEngineResult, process_intro
from src.store.profile_store import ProfileStore
from src.models.profile import Profile
from config.settings import Settings


@pytest.fixture
def temp_profile_store():
    """Create a temporary profile store for testing."""
    with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
        f.write('{}')
        temp_path = f.name
    
    settings = Settings(PROFILE_STORE_PATH=temp_path)
    store = ProfileStore(settings)
    
    yield store
    
    # Cleanup
    try:
        os.unlink(temp_path)
    except:
        pass


@pytest.fixture
def sample_profiles(temp_profile_store):
    """Add sample profiles to the store."""
    requester = Profile(
        phone="+15551234567",
        name="Alice",
        bio="AI researcher at TechCorp",
        interests=["machine learning", "startups", "hiking"],
        values=["innovation", "collaboration", "integrity"],
        opt_in_status=True,
    )
    
    candidate = Profile(
        phone="+15559876543",
        name="Bob",
        bio="Product manager building AI tools",
        interests=["AI products", "startups", "running"],
        values=["growth", "collaboration", "transparency"],
        opt_in_status=True,
    )
    
    temp_profile_store.upsert(requester)
    temp_profile_store.upsert(candidate)
    
    return {
        "requester": requester,
        "candidate": candidate,
        "store": temp_profile_store,
    }


@pytest.fixture
def sample_event():
    """Sample intro request event."""
    return {
        "type": "intro_request",
        "requester_phone": "+15551234567",
        "candidate_phone": "+15559876543",
        "message_id": "msg-123",
        "chat_id": "chat-456",
        "context": "Would love to connect about AI products",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


class TestSwarmEngineResult:
    """Tests for SwarmEngineResult data class."""
    
    def test_create_result(self):
        """Should create result with all fields."""
        result = SwarmEngineResult(
            approved=True,
            reasoning={"summary": "Good match"},
            intro_message="Hey Bob, meet Alice!",
            agent_scores={"value": 80, "vibes": 75},
        )
        
        assert result.approved is True
        assert result.reasoning["summary"] == "Good match"
        assert result.intro_message == "Hey Bob, meet Alice!"
        assert result.agent_scores["value"] == 80
    
    def test_create_denied_result(self):
        """Should create denied result."""
        result = SwarmEngineResult(
            approved=False,
            reasoning={"summary": "Safety concern"},
        )
        
        assert result.approved is False
        assert result.intro_message is None
    
    def test_to_dict(self):
        """Should convert to dictionary."""
        result = SwarmEngineResult(
            approved=True,
            reasoning={"summary": "Good"},
            intro_message="Hello!",
            agent_scores={"value": 90},
        )
        
        d = result.to_dict()
        
        assert d["approved"] is True
        assert d["reasoning"]["summary"] == "Good"
        assert d["intro_message"] == "Hello!"
        assert d["agent_scores"]["value"] == 90


class TestSwarmEngineInit:
    """Tests for SwarmEngine initialization."""
    
    def test_create_engine_default_settings(self):
        """Should create engine with default settings."""
        # Disable event publishing for testing
        engine = SwarmEngine(publish_events=False)
        
        assert engine is not None
        assert engine.settings is not None
        assert engine.profile_store is not None
    
    def test_create_engine_with_custom_settings(self, temp_profile_store):
        """Should create engine with custom settings."""
        settings = Settings(PROFILE_STORE_PATH=str(temp_profile_store.path))
        engine = SwarmEngine(
            settings=settings,
            profile_store=temp_profile_store,
            publish_events=False,
        )
        
        assert engine.profile_store == temp_profile_store
    
    def test_engine_has_all_agents(self):
        """Engine should initialize all agents."""
        engine = SwarmEngine(publish_events=False)
        
        assert engine.value_agent is not None
        assert engine.vibes_agent is not None
        assert engine.safety_agent is not None
        assert engine.broker_agent is not None


class TestBuildContext:
    """Tests for context building."""
    
    @pytest.mark.asyncio
    async def test_build_context_with_profiles(self, sample_profiles, sample_event):
        """Should build context with profile data."""
        store = sample_profiles["store"]
        engine = SwarmEngine(
            profile_store=store,
            publish_events=False,
        )
        
        context = await engine._build_context(sample_event)
        
        assert context["requester_profile"]["name"] == "Alice"
        assert context["candidate_profile"]["name"] == "Bob"
        assert context["candidate_opt_in"] is True
        assert context["request_context"] == "Would love to connect about AI products"
    
    @pytest.mark.asyncio
    async def test_build_context_missing_profiles(self, temp_profile_store, sample_event):
        """Should handle missing profiles gracefully."""
        engine = SwarmEngine(
            profile_store=temp_profile_store,
            publish_events=False,
        )
        
        context = await engine._build_context(sample_event)
        
        # Empty profiles but no error
        assert context["requester_profile"] == {}
        assert context["candidate_profile"] == {}
        # Unknown users default to opted in
        assert context["candidate_opt_in"] is True
    
    @pytest.mark.asyncio
    async def test_build_context_includes_metrics(self, sample_profiles, sample_event):
        """Should include metrics for safety checks."""
        store = sample_profiles["store"]
        engine = SwarmEngine(
            profile_store=store,
            publish_events=False,
        )
        
        context = await engine._build_context(sample_event)
        
        assert "recent_intros" in context
        assert "requester_frequency" in context
        assert isinstance(context["recent_intros"], int)
        assert isinstance(context["requester_frequency"], float)


class TestDetectFlags:
    """Tests for red flag detection."""
    
    def test_detect_no_requester_profile(self, temp_profile_store, sample_event):
        """Should flag missing requester profile."""
        engine = SwarmEngine(
            profile_store=temp_profile_store,
            publish_events=False,
        )
        
        flags = engine._detect_flags(sample_event, None, None)
        
        assert "requester_no_profile" in flags
    
    def test_detect_no_candidate_profile(self, sample_profiles, sample_event):
        """Should flag missing candidate profile."""
        store = sample_profiles["store"]
        engine = SwarmEngine(
            profile_store=store,
            publish_events=False,
        )
        
        flags = engine._detect_flags(
            sample_event,
            sample_profiles["requester"],
            None
        )
        
        assert "candidate_no_profile" in flags
    
    def test_no_flags_with_valid_profiles(self, sample_profiles, sample_event):
        """Should not flag valid profiles."""
        store = sample_profiles["store"]
        engine = SwarmEngine(
            profile_store=store,
            publish_events=False,
        )
        
        flags = engine._detect_flags(
            sample_event,
            sample_profiles["requester"],
            sample_profiles["candidate"]
        )
        
        # No missing profile flags
        assert "requester_no_profile" not in flags
        assert "candidate_no_profile" not in flags


class TestFallbackBrokerDecision:
    """Tests for fallback broker decision logic."""
    
    def test_fallback_safety_veto(self, temp_profile_store):
        """Should deny when safety blocks."""
        engine = SwarmEngine(
            profile_store=temp_profile_store,
            publish_events=False,
        )
        
        result = engine._fallback_broker_decision(
            {"score": 90, "reasoning": "Great"},
            {"score": 85, "reasoning": "Good vibes"},
            {"approved": False, "reasoning": "Rate limit exceeded"},
        )
        
        assert result["approved"] is False
        assert "Safety" in str(result["reasoning"])
    
    def test_fallback_approve_high_scores(self, temp_profile_store):
        """Should approve with high scores and safety pass."""
        engine = SwarmEngine(
            profile_store=temp_profile_store,
            publish_events=False,
        )
        
        result = engine._fallback_broker_decision(
            {"score": 80, "reasoning": "Good"},
            {"score": 75, "reasoning": "Nice"},
            {"approved": True, "reasoning": "Clear"},
        )
        
        # Average = 77.5, threshold = 60
        assert result["approved"] is True
    
    def test_fallback_deny_low_scores(self, temp_profile_store):
        """Should deny with low scores."""
        engine = SwarmEngine(
            profile_store=temp_profile_store,
            publish_events=False,
        )
        
        result = engine._fallback_broker_decision(
            {"score": 40, "reasoning": "Low alignment"},
            {"score": 45, "reasoning": "Meh vibes"},
            {"approved": True, "reasoning": "Safe"},
        )
        
        # Average = 42.5, threshold = 60
        assert result["approved"] is False


class TestBuildResult:
    """Tests for result building."""
    
    def test_build_approved_result(self, temp_profile_store):
        """Should build approved result correctly."""
        engine = SwarmEngine(
            profile_store=temp_profile_store,
            publish_events=False,
        )
        
        result = engine._build_result(
            {"score": 80, "reasoning": "Good values"},
            {"score": 75, "reasoning": "Nice vibes"},
            {"approved": True, "reasoning": "Safe"},
            {
                "approved": True,
                "reasoning": {"summary": "Great match!"},
                "intro_message": "Hey, meet Alice!",
            },
        )
        
        assert result.approved is True
        assert result.intro_message == "Hey, meet Alice!"
        assert result.agent_scores["value"] == 80
        assert result.agent_scores["vibes"] == 75
        assert result.agent_scores["safety"] == 100.0
    
    def test_build_denied_result(self, temp_profile_store):
        """Should build denied result correctly."""
        engine = SwarmEngine(
            profile_store=temp_profile_store,
            publish_events=False,
        )
        
        result = engine._build_result(
            {"score": 30, "reasoning": "Misaligned"},
            {"score": 40, "reasoning": "Bad vibes"},
            {"approved": False, "reasoning": "Blocked"},
            {
                "approved": False,
                "reasoning": {"summary": "Not a good match"},
                "intro_message": None,
            },
        )
        
        assert result.approved is False
        assert result.intro_message is None
        assert result.agent_scores["safety"] == 0.0


class TestSwarmEngineIntegration:
    """Integration tests for full processing flow."""
    
    @pytest.mark.asyncio
    async def test_process_intro_request_mocked(self, sample_profiles, sample_event):
        """Test process_intro_request with mocked agent calls."""
        store = sample_profiles["store"]
        engine = SwarmEngine(
            profile_store=store,
            publish_events=False,
        )
        
        # Mock the agent run methods
        async def mock_value(*args):
            return {"score": 75, "reasoning": "Good alignment"}
        
        async def mock_vibes(*args):
            return {"score": 80, "reasoning": "Great vibes"}
        
        async def mock_safety(*args):
            return {"approved": True, "decision": "APPROVE", "reasoning": "All clear"}
        
        async def mock_broker(*args):
            return {
                "approved": True,
                "reasoning": {"summary": "Approved"},
                "intro_message": "Hey Bob, meet Alice!",
            }
        
        engine._run_value_agent = mock_value
        engine._run_vibes_agent = mock_vibes
        engine._run_safety_agent = mock_safety
        engine._run_broker_agent = mock_broker
        
        result = await engine.process_intro_request(sample_event)
        
        assert result.approved is True
        assert result.intro_message == "Hey Bob, meet Alice!"
        assert result.agent_scores["value"] == 75
        assert result.agent_scores["vibes"] == 80
    
    @pytest.mark.asyncio
    async def test_process_intro_error_handling(self, temp_profile_store, sample_event):
        """Should handle errors gracefully."""
        engine = SwarmEngine(
            profile_store=temp_profile_store,
            publish_events=False,
        )
        
        # Mock an error
        async def mock_error(*args):
            raise RuntimeError("Test error")
        
        engine._run_value_agent = mock_error
        
        result = await engine.process_intro_request(sample_event)
        
        # Should return denied result on error
        assert result.approved is False
        assert "error" in str(result.reasoning).lower()


class TestProcessIntroFunction:
    """Tests for the convenience function."""
    
    @pytest.mark.asyncio
    async def test_process_intro_creates_engine(self, sample_event):
        """Convenience function should create engine."""
        # Can't easily test without mocking, but verify it exists
        from src.engine import process_intro
        
        assert callable(process_intro)


class TestEngineImports:
    """Tests for module exports."""
    
    def test_import_swarm_engine(self):
        """Should be able to import SwarmEngine."""
        from src.engine import SwarmEngine
        assert SwarmEngine is not None
    
    def test_import_result_class(self):
        """Should be able to import SwarmEngineResult."""
        from src.engine import SwarmEngineResult
        assert SwarmEngineResult is not None
    
    def test_import_process_intro(self):
        """Should be able to import process_intro."""
        from src.engine import process_intro
        assert callable(process_intro)
    
    def test_import_task_creators(self):
        """Should be able to import task creators."""
        from src.engine import (
            create_value_task,
            create_vibes_task,
            create_safety_task,
            create_broker_task,
        )
        assert callable(create_value_task)
        assert callable(create_vibes_task)
        assert callable(create_safety_task)
        assert callable(create_broker_task)
    
    def test_import_parse_agent_output(self):
        """Should be able to import parse_agent_output."""
        from src.engine import parse_agent_output
        assert callable(parse_agent_output)

