"""
Profile Store - JSON-based persistence for user profiles.

Provides CRUD operations and relationship queries for the Swarm system.
Designed to be easily swappable for a database in production.
"""

import json
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any

from src.models.profile import Profile, IntroHistoryEntry, RelationshipInfo
from config.settings import Settings


class ProfileStore:
    """
    JSON-based profile store for user profiles and intro history.
    
    Stores profiles keyed by phone number (E.164 format).
    Designed to be swapped for a database implementation in production.
    """
    
    def __init__(self, settings: Settings | None = None):
        """
        Initialize the profile store.
        
        Args:
            settings: Settings instance with PROFILE_STORE_PATH. 
                     If None, creates default Settings.
        """
        if settings is None:
            settings = Settings()
        
        self.path = Path(settings.PROFILE_STORE_PATH)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._profiles: dict[str, dict[str, Any]] = {}
        self._load()
    
    def _load(self) -> None:
        """Load profiles from JSON file."""
        if self.path.exists():
            try:
                content = self.path.read_text()
                if content.strip():
                    self._profiles = json.loads(content)
                else:
                    self._profiles = {}
            except json.JSONDecodeError:
                self._profiles = {}
        else:
            self._profiles = {}
    
    def _save(self) -> None:
        """Save profiles to JSON file."""
        self.path.write_text(json.dumps(self._profiles, default=str, indent=2))
    
    def get(self, phone: str) -> Profile | None:
        """
        Get a profile by phone number.
        
        Args:
            phone: Phone number in E.164 format
            
        Returns:
            Profile if found, None otherwise
        """
        data = self._profiles.get(phone)
        if data is None:
            return None
        return Profile.from_store_dict(data)
    
    def upsert(self, profile: Profile) -> Profile:
        """
        Create or update a profile.
        
        Args:
            profile: Profile to save
            
        Returns:
            The saved profile with updated timestamp
        """
        profile.updated_at = datetime.now(timezone.utc)
        self._profiles[profile.phone] = profile.to_store_dict()
        self._save()
        return profile
    
    def delete(self, phone: str) -> bool:
        """
        Delete a profile by phone number.
        
        Args:
            phone: Phone number in E.164 format
            
        Returns:
            True if deleted, False if not found
        """
        if phone in self._profiles:
            del self._profiles[phone]
            self._save()
            return True
        return False
    
    def list_all(self) -> list[Profile]:
        """
        List all profiles.
        
        Returns:
            List of all Profile objects
        """
        return [Profile.from_store_dict(data) for data in self._profiles.values()]
    
    def find_by_name(self, name: str) -> Profile | None:
        """
        Find a profile by name (case-insensitive partial match).
        
        Args:
            name: Name to search for (e.g., "Alice Chen" or "alice")
            
        Returns:
            Profile if found, None otherwise
        """
        if not name:
            return None
        
        name_lower = name.lower().strip()
        
        # First try exact match (case-insensitive)
        for data in self._profiles.values():
            profile_name = data.get("name", "").lower()
            if profile_name == name_lower:
                return Profile.from_store_dict(data)
        
        # Then try partial match (name contains search term)
        for data in self._profiles.values():
            profile_name = data.get("name", "").lower()
            if name_lower in profile_name or profile_name in name_lower:
                return Profile.from_store_dict(data)
        
        return None
    
    def get_relationship(self, phone_a: str, phone_b: str) -> RelationshipInfo:
        """
        Get relationship information between two users.
        
        Args:
            phone_a: First user's phone number
            phone_b: Second user's phone number
            
        Returns:
            RelationshipInfo with shared history
        """
        profile_a = self.get(phone_a)
        
        shared_history: list[IntroHistoryEntry] = []
        
        if profile_a:
            shared_history = profile_a.get_intros_with(phone_b)
        
        # Determine last intro date
        last_intro_date = None
        if shared_history:
            last_intro_date = max(h.created_at for h in shared_history)
        
        return RelationshipInfo(
            have_met=len(shared_history) > 0,
            shared_history=shared_history,
            intro_count=len(shared_history),
            last_intro_date=last_intro_date,
        )
    
    def add_intro_history(
        self, 
        phone: str, 
        entry: IntroHistoryEntry,
        create_if_missing: bool = False
    ) -> bool:
        """
        Add an intro history entry to a user's profile.
        
        Args:
            phone: User's phone number
            entry: IntroHistoryEntry to add
            create_if_missing: If True, create profile if it doesn't exist
            
        Returns:
            True if successful, False if profile not found and not creating
        """
        profile = self.get(phone)
        
        if profile is None:
            if create_if_missing:
                profile = Profile(phone=phone)
            else:
                return False
        
        profile.add_history_entry(entry)
        self.upsert(profile)
        return True
    
    def count_recent_intros(self, phone: str, days: int = 7) -> int:
        """
        Count the number of intros a user has been involved in recently.
        
        Args:
            phone: User's phone number
            days: Number of days to look back (default 7)
            
        Returns:
            Count of intros in the time period
        """
        profile = self.get(phone)
        if profile is None:
            return 0
        
        cutoff = datetime.now(timezone.utc) - timedelta(days=days)
        return sum(1 for h in profile.history if h.created_at >= cutoff)
    
    def get_request_frequency(self, phone: str, days: int = 30) -> float:
        """
        Get the average intro request frequency for a user.
        
        Args:
            phone: User's phone number
            days: Number of days to calculate over (default 30)
            
        Returns:
            Average intros per day over the period
        """
        profile = self.get(phone)
        if profile is None:
            return 0.0
        
        cutoff = datetime.now(timezone.utc) - timedelta(days=days)
        recent_as_requester = sum(
            1 for h in profile.history 
            if h.role == "requester" and h.created_at >= cutoff
        )
        
        return recent_as_requester / days if days > 0 else 0.0
    
    def set_opt_in_status(self, phone: str, opted_in: bool) -> bool:
        """
        Set a user's opt-in status.
        
        Args:
            phone: User's phone number
            opted_in: New opt-in status
            
        Returns:
            True if successful, False if profile not found
        """
        profile = self.get(phone)
        if profile is None:
            return False
        
        profile.opt_in_status = opted_in
        self.upsert(profile)
        return True
    
    def is_opted_in(self, phone: str) -> bool:
        """
        Check if a user is opted in to receive intros.
        
        Args:
            phone: User's phone number
            
        Returns:
            True if opted in or unknown user, False if opted out
        """
        profile = self.get(phone)
        if profile is None:
            # Unknown users default to opted in
            return True
        return profile.opt_in_status
    
    def find_matches(
        self,
        match_criteria: str,
        requester_phone: str | None = None,
        limit: int = 5
    ) -> list[tuple[Profile, float]]:
        """
        Find profiles matching the given criteria.
        
        Args:
            match_criteria: What to search for (e.g., "product lead", "engineer")
            requester_phone: Optional phone number to exclude from results
            limit: Maximum number of matches to return
            
        Returns:
            List of tuples (Profile, match_score) sorted by score descending
        """
        criteria_lower = match_criteria.lower().strip()
        matches: list[tuple[Profile, float]] = []
        
        for phone, data in self._profiles.items():
            # Skip requester if provided
            if requester_phone and phone == requester_phone:
                continue
            
            profile = Profile.from_store_dict(data)
            score = 0.0
            
            # Check role match (case-insensitive partial match)
            if profile.name:  # Assuming name might contain role info, or we need to add role field
                # For now, we'll search in name, but ideally Profile should have a role field
                pass
            
            # Check if criteria appears in profile data
            # Since Profile doesn't have explicit role field, we'll search in:
            # - name (might contain role)
            # - bio
            # - interests
            # - values
            
            profile_text = " ".join([
                profile.name or "",
                profile.bio or "",
                " ".join(profile.interests or []),
                " ".join(profile.values or [])
            ]).lower()
            
            # Simple scoring: check if criteria words appear in profile
            criteria_words = criteria_lower.split()
            matches_found = sum(1 for word in criteria_words if word in profile_text)
            
            if matches_found > 0:
                # Base score on how many words match
                score = (matches_found / len(criteria_words)) * 100.0
                
                # Boost score if exact phrase match
                if criteria_lower in profile_text:
                    score = min(100.0, score + 20.0)
                
                matches.append((profile, score))
        
        # Sort by score descending and return top matches
        matches.sort(key=lambda x: x[1], reverse=True)
        return matches[:limit]
    
    def get_profile_by_role(self, role: str) -> Profile | None:
        """
        Get a profile by role (case-insensitive partial match).
        
        This is a helper method that searches profiles for a matching role.
        Note: This assumes role information is in the profile name or bio.
        For a production system, Profile should have an explicit role field.
        
        Args:
            role: Role to search for (e.g., "product lead", "engineer")
            
        Returns:
            First matching Profile or None
        """
        role_lower = role.lower()
        
        for data in self._profiles.values():
            profile = Profile.from_store_dict(data)
            profile_text = " ".join([
                profile.name or "",
                profile.bio or ""
            ]).lower()
            
            if role_lower in profile_text:
                return profile
        
        return None
    
    def clear(self) -> None:
        """Clear all profiles (useful for testing)."""
        self._profiles = {}
        self._save()

