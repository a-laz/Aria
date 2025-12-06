"""
Tests for Phase 4: Profile Models

Tests the Pydantic profile models for serialization, deserialization,
and validation.
"""

import sys
import pytest
from datetime import datetime, timezone, timedelta

sys.path.insert(0, '/Users/user/series_hackathon/swarm-backend')


class TestIntroHistoryEntry:
    """Test the IntroHistoryEntry model."""
    
    def test_create_minimal(self):
        """Test creating entry with minimal required fields."""
        from src.models.profile import IntroHistoryEntry
        
        entry = IntroHistoryEntry(
            other_party_phone="+15559876543",
            role="requester",
            outcome="approved"
        )
        
        assert entry.other_party_phone == "+15559876543"
        assert entry.role == "requester"
        assert entry.outcome == "approved"
        assert entry.intro_id is not None
        assert entry.created_at is not None
        assert entry.other_party_name is None
        assert entry.context is None
    
    def test_create_with_all_fields(self):
        """Test creating entry with all fields."""
        from src.models.profile import IntroHistoryEntry
        
        entry = IntroHistoryEntry(
            other_party_phone="+15559876543",
            other_party_name="Bob Smith",
            role="candidate",
            outcome="denied",
            context="AI collaboration intro"
        )
        
        assert entry.other_party_name == "Bob Smith"
        assert entry.role == "candidate"
        assert entry.outcome == "denied"
        assert entry.context == "AI collaboration intro"
    
    def test_model_dump_json_safe(self):
        """Test JSON-safe serialization."""
        from src.models.profile import IntroHistoryEntry
        
        entry = IntroHistoryEntry(
            other_party_phone="+15559876543",
            role="requester",
            outcome="approved"
        )
        
        data = entry.model_dump_json_safe()
        
        assert isinstance(data, dict)
        assert data["other_party_phone"] == "+15559876543"
        assert "intro_id" in data
        assert "created_at" in data


class TestProfile:
    """Test the Profile model."""
    
    def test_create_minimal(self):
        """Test creating profile with minimal required fields."""
        from src.models.profile import Profile
        
        profile = Profile(phone="+15551234567")
        
        assert profile.phone == "+15551234567"
        assert profile.name is None
        assert profile.bio is None
        assert profile.interests == []
        assert profile.values == []
        assert profile.intro_preferences == {}
        assert profile.history == []
        assert profile.opt_in_status is True
        assert profile.created_at is not None
        assert profile.updated_at is not None
    
    def test_create_with_all_fields(self):
        """Test creating profile with all fields."""
        from src.models.profile import Profile
        
        profile = Profile(
            phone="+15551234567",
            name="Alice Johnson",
            bio="AI researcher at TechCorp",
            interests=["AI", "startups", "investing"],
            values=["innovation", "collaboration"],
            intro_preferences={"max_intros_per_week": 3},
            opt_in_status=True
        )
        
        assert profile.name == "Alice Johnson"
        assert profile.bio == "AI researcher at TechCorp"
        assert "AI" in profile.interests
        assert "innovation" in profile.values
        assert profile.intro_preferences["max_intros_per_week"] == 3
    
    def test_add_history_entry(self):
        """Test adding history entry to profile."""
        from src.models.profile import Profile, IntroHistoryEntry
        
        profile = Profile(phone="+15551234567")
        original_updated = profile.updated_at
        
        entry = IntroHistoryEntry(
            other_party_phone="+15559876543",
            role="requester",
            outcome="approved"
        )
        
        profile.add_history_entry(entry)
        
        assert len(profile.history) == 1
        assert profile.history[0].other_party_phone == "+15559876543"
        assert profile.updated_at >= original_updated
    
    def test_get_intros_with(self):
        """Test getting intros with a specific user."""
        from src.models.profile import Profile, IntroHistoryEntry
        
        profile = Profile(phone="+15551234567")
        
        # Add entries with different parties
        profile.add_history_entry(IntroHistoryEntry(
            other_party_phone="+15559876543",
            role="requester",
            outcome="approved"
        ))
        profile.add_history_entry(IntroHistoryEntry(
            other_party_phone="+15551111111",
            role="candidate",
            outcome="denied"
        ))
        profile.add_history_entry(IntroHistoryEntry(
            other_party_phone="+15559876543",
            role="candidate",
            outcome="approved"
        ))
        
        # Get intros with specific user
        intros_with_bob = profile.get_intros_with("+15559876543")
        
        assert len(intros_with_bob) == 2
        assert all(h.other_party_phone == "+15559876543" for h in intros_with_bob)
    
    def test_to_store_dict(self):
        """Test serialization to store dictionary."""
        from src.models.profile import Profile
        
        profile = Profile(
            phone="+15551234567",
            name="Alice",
            interests=["AI"],
            opt_in_status=False
        )
        
        data = profile.to_store_dict()
        
        assert isinstance(data, dict)
        assert data["phone"] == "+15551234567"
        assert data["name"] == "Alice"
        assert data["interests"] == ["AI"]
        assert data["opt_in_status"] is False
    
    def test_from_store_dict(self):
        """Test deserialization from store dictionary."""
        from src.models.profile import Profile
        
        data = {
            "phone": "+15551234567",
            "name": "Bob",
            "bio": "Developer",
            "interests": ["coding", "music"],
            "values": ["learning"],
            "intro_preferences": {},
            "history": [],
            "opt_in_status": True,
            "created_at": "2024-01-15T10:00:00Z",
            "updated_at": "2024-01-15T10:00:00Z"
        }
        
        profile = Profile.from_store_dict(data)
        
        assert profile.phone == "+15551234567"
        assert profile.name == "Bob"
        assert "coding" in profile.interests
    
    def test_roundtrip_serialization(self):
        """Test roundtrip to/from store dict."""
        from src.models.profile import Profile, IntroHistoryEntry
        
        original = Profile(
            phone="+15551234567",
            name="Alice",
            interests=["AI", "startups"],
            values=["innovation"]
        )
        original.add_history_entry(IntroHistoryEntry(
            other_party_phone="+15559876543",
            role="requester",
            outcome="approved"
        ))
        
        # Roundtrip
        data = original.to_store_dict()
        restored = Profile.from_store_dict(data)
        
        assert restored.phone == original.phone
        assert restored.name == original.name
        assert restored.interests == original.interests
        assert len(restored.history) == 1
        assert restored.history[0].other_party_phone == "+15559876543"
    
    def test_default_opt_in_status(self):
        """Test that default opt_in_status is True."""
        from src.models.profile import Profile
        
        profile = Profile(phone="+15551234567")
        
        assert profile.opt_in_status is True


class TestRelationshipInfo:
    """Test the RelationshipInfo model."""
    
    def test_create_no_relationship(self):
        """Test creating relationship info for strangers."""
        from src.models.profile import RelationshipInfo
        
        info = RelationshipInfo(
            have_met=False,
            shared_history=[],
            intro_count=0,
            last_intro_date=None
        )
        
        assert info.have_met is False
        assert info.shared_history == []
        assert info.intro_count == 0
        assert info.last_intro_date is None
    
    def test_create_with_history(self):
        """Test creating relationship info with history."""
        from src.models.profile import RelationshipInfo, IntroHistoryEntry
        
        entry = IntroHistoryEntry(
            other_party_phone="+15559876543",
            role="requester",
            outcome="approved"
        )
        
        info = RelationshipInfo(
            have_met=True,
            shared_history=[entry],
            intro_count=1,
            last_intro_date=entry.created_at
        )
        
        assert info.have_met is True
        assert len(info.shared_history) == 1
        assert info.intro_count == 1
        assert info.last_intro_date is not None


class TestProfileValidation:
    """Test profile validation edge cases."""
    
    def test_empty_interests_values(self):
        """Test profile with empty interests and values."""
        from src.models.profile import Profile
        
        profile = Profile(
            phone="+15551234567",
            interests=[],
            values=[]
        )
        
        assert profile.interests == []
        assert profile.values == []
    
    def test_history_with_nested_entry(self):
        """Test profile with nested history entry."""
        from src.models.profile import Profile
        
        data = {
            "phone": "+15551234567",
            "history": [
                {
                    "other_party_phone": "+15559876543",
                    "role": "requester",
                    "outcome": "approved",
                    "intro_id": "intro-123",
                    "created_at": "2024-01-15T10:00:00Z"
                }
            ]
        }
        
        profile = Profile(**data)
        
        assert len(profile.history) == 1
        assert profile.history[0].other_party_phone == "+15559876543"
        assert profile.history[0].intro_id == "intro-123"

