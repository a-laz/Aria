"""
Tests for Phase 4: Profile Store

Tests the ProfileStore class for CRUD operations, relationship queries,
and file persistence.
"""

import sys
import os
import json
import pytest
import tempfile
from datetime import datetime, timezone, timedelta
from pathlib import Path

sys.path.insert(0, '/Users/user/series_hackathon/swarm-backend')


@pytest.fixture
def temp_store_path():
    """Create a temporary file path for testing."""
    with tempfile.NamedTemporaryFile(suffix='.json', delete=False) as f:
        path = f.name
    yield path
    # Cleanup
    if os.path.exists(path):
        os.unlink(path)


@pytest.fixture
def mock_settings(temp_store_path, monkeypatch):
    """Create mock settings with temp store path."""
    from config.settings import Settings
    
    monkeypatch.setenv("PROFILE_STORE_PATH", temp_store_path)
    return Settings()


@pytest.fixture
def store(mock_settings):
    """Create a ProfileStore instance with temp storage."""
    from src.store.profile_store import ProfileStore
    
    return ProfileStore(mock_settings)


@pytest.fixture
def sample_profile():
    """Create a sample profile for testing."""
    from src.models.profile import Profile
    
    return Profile(
        phone="+15551234567",
        name="Alice Johnson",
        bio="AI researcher",
        interests=["AI", "startups"],
        values=["innovation", "collaboration"],
        opt_in_status=True
    )


@pytest.fixture
def sample_profile_bob():
    """Create another sample profile for testing."""
    from src.models.profile import Profile
    
    return Profile(
        phone="+15559876543",
        name="Bob Smith",
        bio="Product manager",
        interests=["product", "growth"],
        values=["teamwork", "creativity"],
        opt_in_status=True
    )


class TestProfileStoreInit:
    """Test ProfileStore initialization."""
    
    def test_init_creates_empty_store(self, store, temp_store_path):
        """Test that init creates empty store."""
        assert store._profiles == {}
    
    def test_init_creates_parent_directory(self, monkeypatch, temp_store_path):
        """Test that init creates parent directory if needed."""
        from src.store.profile_store import ProfileStore
        from config.settings import Settings
        
        # Create path in subdirectory
        subdir_path = os.path.join(os.path.dirname(temp_store_path), "subdir", "profiles.json")
        monkeypatch.setenv("PROFILE_STORE_PATH", subdir_path)
        settings = Settings()
        
        store = ProfileStore(settings)
        
        assert os.path.exists(os.path.dirname(subdir_path))
        
        # Cleanup
        if os.path.exists(os.path.dirname(subdir_path)):
            os.rmdir(os.path.dirname(subdir_path))
    
    def test_init_loads_existing_data(self, temp_store_path, monkeypatch):
        """Test that init loads existing data from file."""
        from src.store.profile_store import ProfileStore
        from config.settings import Settings
        
        # Write existing data
        existing_data = {
            "+15551234567": {
                "phone": "+15551234567",
                "name": "Existing User",
                "interests": [],
                "values": [],
                "intro_preferences": {},
                "history": [],
                "opt_in_status": True,
                "created_at": "2024-01-15T10:00:00Z",
                "updated_at": "2024-01-15T10:00:00Z"
            }
        }
        with open(temp_store_path, 'w') as f:
            json.dump(existing_data, f)
        
        monkeypatch.setenv("PROFILE_STORE_PATH", temp_store_path)
        settings = Settings()
        store = ProfileStore(settings)
        
        profile = store.get("+15551234567")
        assert profile is not None
        assert profile.name == "Existing User"


class TestProfileStoreCRUD:
    """Test ProfileStore CRUD operations."""
    
    def test_upsert_new_profile(self, store, sample_profile):
        """Test upserting a new profile."""
        result = store.upsert(sample_profile)
        
        assert result.phone == sample_profile.phone
        assert store.get(sample_profile.phone) is not None
    
    def test_upsert_updates_existing(self, store, sample_profile):
        """Test upserting updates existing profile."""
        store.upsert(sample_profile)
        
        # Update the profile
        sample_profile.name = "Alice Updated"
        sample_profile.interests = ["AI", "ML", "startups"]
        store.upsert(sample_profile)
        
        retrieved = store.get(sample_profile.phone)
        assert retrieved.name == "Alice Updated"
        assert "ML" in retrieved.interests
    
    def test_get_existing_profile(self, store, sample_profile):
        """Test getting an existing profile."""
        store.upsert(sample_profile)
        
        retrieved = store.get(sample_profile.phone)
        
        assert retrieved is not None
        assert retrieved.phone == sample_profile.phone
        assert retrieved.name == sample_profile.name
    
    def test_get_nonexistent_profile(self, store):
        """Test getting a nonexistent profile returns None."""
        result = store.get("+19999999999")
        
        assert result is None
    
    def test_delete_existing_profile(self, store, sample_profile):
        """Test deleting an existing profile."""
        store.upsert(sample_profile)
        
        result = store.delete(sample_profile.phone)
        
        assert result is True
        assert store.get(sample_profile.phone) is None
    
    def test_delete_nonexistent_profile(self, store):
        """Test deleting a nonexistent profile returns False."""
        result = store.delete("+19999999999")
        
        assert result is False
    
    def test_list_all_empty(self, store):
        """Test listing all profiles when empty."""
        profiles = store.list_all()
        
        assert profiles == []
    
    def test_list_all_with_profiles(self, store, sample_profile, sample_profile_bob):
        """Test listing all profiles."""
        store.upsert(sample_profile)
        store.upsert(sample_profile_bob)
        
        profiles = store.list_all()
        
        assert len(profiles) == 2
        phones = [p.phone for p in profiles]
        assert sample_profile.phone in phones
        assert sample_profile_bob.phone in phones


class TestProfileStorePersistence:
    """Test ProfileStore file persistence."""
    
    def test_data_persists_to_file(self, store, sample_profile, temp_store_path):
        """Test that data is persisted to file."""
        store.upsert(sample_profile)
        
        # Read file directly
        with open(temp_store_path, 'r') as f:
            data = json.load(f)
        
        assert sample_profile.phone in data
        assert data[sample_profile.phone]["name"] == sample_profile.name
    
    def test_data_survives_reload(self, temp_store_path, monkeypatch, sample_profile):
        """Test that data survives store reload."""
        from src.store.profile_store import ProfileStore
        from config.settings import Settings
        
        monkeypatch.setenv("PROFILE_STORE_PATH", temp_store_path)
        settings = Settings()
        
        # Create and save
        store1 = ProfileStore(settings)
        store1.upsert(sample_profile)
        
        # Create new store instance (simulates restart)
        store2 = ProfileStore(settings)
        
        retrieved = store2.get(sample_profile.phone)
        assert retrieved is not None
        assert retrieved.name == sample_profile.name
    
    def test_clear_empties_store(self, store, sample_profile, temp_store_path):
        """Test clear removes all profiles."""
        store.upsert(sample_profile)
        
        store.clear()
        
        assert store.get(sample_profile.phone) is None
        assert store.list_all() == []
        
        # Check file is also cleared
        with open(temp_store_path, 'r') as f:
            data = json.load(f)
        assert data == {}


class TestProfileStoreRelationships:
    """Test ProfileStore relationship queries."""
    
    def test_get_relationship_strangers(self, store, sample_profile, sample_profile_bob):
        """Test getting relationship between strangers."""
        store.upsert(sample_profile)
        store.upsert(sample_profile_bob)
        
        relationship = store.get_relationship(
            sample_profile.phone,
            sample_profile_bob.phone
        )
        
        assert relationship.have_met is False
        assert relationship.shared_history == []
        assert relationship.intro_count == 0
    
    def test_get_relationship_with_history(self, store, sample_profile, sample_profile_bob):
        """Test getting relationship with history."""
        from src.models.profile import IntroHistoryEntry
        
        store.upsert(sample_profile)
        store.upsert(sample_profile_bob)
        
        # Add intro history
        entry = IntroHistoryEntry(
            other_party_phone=sample_profile_bob.phone,
            other_party_name="Bob",
            role="requester",
            outcome="approved"
        )
        store.add_intro_history(sample_profile.phone, entry)
        
        relationship = store.get_relationship(
            sample_profile.phone,
            sample_profile_bob.phone
        )
        
        assert relationship.have_met is True
        assert len(relationship.shared_history) == 1
        assert relationship.intro_count == 1
        assert relationship.last_intro_date is not None
    
    def test_get_relationship_unknown_user(self, store):
        """Test getting relationship with unknown user."""
        relationship = store.get_relationship("+15551111111", "+15552222222")
        
        assert relationship.have_met is False
        assert relationship.intro_count == 0


class TestProfileStoreHistory:
    """Test ProfileStore history operations."""
    
    def test_add_intro_history_existing_profile(self, store, sample_profile):
        """Test adding history to existing profile."""
        from src.models.profile import IntroHistoryEntry
        
        store.upsert(sample_profile)
        
        entry = IntroHistoryEntry(
            other_party_phone="+15559876543",
            role="requester",
            outcome="approved"
        )
        
        result = store.add_intro_history(sample_profile.phone, entry)
        
        assert result is True
        profile = store.get(sample_profile.phone)
        assert len(profile.history) == 1
    
    def test_add_intro_history_nonexistent_profile(self, store):
        """Test adding history to nonexistent profile."""
        from src.models.profile import IntroHistoryEntry
        
        entry = IntroHistoryEntry(
            other_party_phone="+15559876543",
            role="requester",
            outcome="approved"
        )
        
        result = store.add_intro_history("+19999999999", entry)
        
        assert result is False
    
    def test_add_intro_history_create_if_missing(self, store):
        """Test adding history with create_if_missing flag."""
        from src.models.profile import IntroHistoryEntry
        
        entry = IntroHistoryEntry(
            other_party_phone="+15559876543",
            role="requester",
            outcome="approved"
        )
        
        result = store.add_intro_history(
            "+19999999999",
            entry,
            create_if_missing=True
        )
        
        assert result is True
        profile = store.get("+19999999999")
        assert profile is not None
        assert len(profile.history) == 1


class TestProfileStoreMetrics:
    """Test ProfileStore metrics and frequency methods."""
    
    def test_count_recent_intros_no_profile(self, store):
        """Test counting intros for nonexistent profile."""
        count = store.count_recent_intros("+19999999999")
        
        assert count == 0
    
    def test_count_recent_intros_no_history(self, store, sample_profile):
        """Test counting intros with no history."""
        store.upsert(sample_profile)
        
        count = store.count_recent_intros(sample_profile.phone)
        
        assert count == 0
    
    def test_count_recent_intros_with_history(self, store, sample_profile):
        """Test counting recent intros."""
        from src.models.profile import IntroHistoryEntry
        
        store.upsert(sample_profile)
        
        # Add recent intro
        entry = IntroHistoryEntry(
            other_party_phone="+15559876543",
            role="requester",
            outcome="approved"
        )
        store.add_intro_history(sample_profile.phone, entry)
        
        count = store.count_recent_intros(sample_profile.phone, days=7)
        
        assert count == 1
    
    def test_get_request_frequency_no_profile(self, store):
        """Test request frequency for nonexistent profile."""
        freq = store.get_request_frequency("+19999999999")
        
        assert freq == 0.0
    
    def test_get_request_frequency_with_requests(self, store, sample_profile):
        """Test request frequency calculation."""
        from src.models.profile import IntroHistoryEntry
        
        store.upsert(sample_profile)
        
        # Add 3 requests
        for i in range(3):
            entry = IntroHistoryEntry(
                other_party_phone=f"+1555000000{i}",
                role="requester",
                outcome="approved"
            )
            store.add_intro_history(sample_profile.phone, entry)
        
        freq = store.get_request_frequency(sample_profile.phone, days=30)
        
        assert freq == 3 / 30  # 3 requests over 30 days


class TestProfileStoreOptIn:
    """Test ProfileStore opt-in status operations."""
    
    def test_set_opt_in_status(self, store, sample_profile):
        """Test setting opt-in status."""
        store.upsert(sample_profile)
        
        result = store.set_opt_in_status(sample_profile.phone, False)
        
        assert result is True
        profile = store.get(sample_profile.phone)
        assert profile.opt_in_status is False
    
    def test_set_opt_in_status_nonexistent(self, store):
        """Test setting opt-in status for nonexistent profile."""
        result = store.set_opt_in_status("+19999999999", False)
        
        assert result is False
    
    def test_is_opted_in_true(self, store, sample_profile):
        """Test checking opted in status when true."""
        sample_profile.opt_in_status = True
        store.upsert(sample_profile)
        
        assert store.is_opted_in(sample_profile.phone) is True
    
    def test_is_opted_in_false(self, store, sample_profile):
        """Test checking opted in status when false."""
        sample_profile.opt_in_status = False
        store.upsert(sample_profile)
        
        assert store.is_opted_in(sample_profile.phone) is False
    
    def test_is_opted_in_unknown_user_defaults_true(self, store):
        """Test unknown users default to opted in."""
        assert store.is_opted_in("+19999999999") is True


class TestProfileStoreEdgeCases:
    """Test ProfileStore edge cases."""
    
    def test_empty_file_handling(self, temp_store_path, monkeypatch):
        """Test handling of empty file."""
        from src.store.profile_store import ProfileStore
        from config.settings import Settings
        
        # Create empty file
        with open(temp_store_path, 'w') as f:
            f.write("")
        
        monkeypatch.setenv("PROFILE_STORE_PATH", temp_store_path)
        settings = Settings()
        store = ProfileStore(settings)
        
        assert store._profiles == {}
    
    def test_invalid_json_handling(self, temp_store_path, monkeypatch):
        """Test handling of invalid JSON file."""
        from src.store.profile_store import ProfileStore
        from config.settings import Settings
        
        # Write invalid JSON
        with open(temp_store_path, 'w') as f:
            f.write("not valid json {{{")
        
        monkeypatch.setenv("PROFILE_STORE_PATH", temp_store_path)
        settings = Settings()
        store = ProfileStore(settings)
        
        # Should recover gracefully
        assert store._profiles == {}
    
    def test_concurrent_history_updates(self, store, sample_profile):
        """Test multiple history updates."""
        from src.models.profile import IntroHistoryEntry
        
        store.upsert(sample_profile)
        
        # Add multiple entries
        for i in range(5):
            entry = IntroHistoryEntry(
                other_party_phone=f"+1555000000{i}",
                role="requester" if i % 2 == 0 else "candidate",
                outcome="approved"
            )
            store.add_intro_history(sample_profile.phone, entry)
        
        profile = store.get(sample_profile.phone)
        assert len(profile.history) == 5

