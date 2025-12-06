"""
Profile Models for User Profile Store

Defines Pydantic models for user profiles and intro history:
- IntroHistoryEntry: Record of a past introduction
- Profile: User profile with preferences, history, and opt-in status
"""

from datetime import datetime, timezone
from typing import Any
from pydantic import BaseModel, Field
import uuid


class IntroHistoryEntry(BaseModel):
    """Record of a past introduction involving this user."""
    
    intro_id: str = Field(default_factory=lambda: str(uuid.uuid4()), description="Unique ID for this intro")
    other_party_phone: str = Field(..., description="Phone number of the other person in the intro (E.164)")
    other_party_name: str | None = Field(None, description="Name of the other person if known")
    role: str = Field(..., description="User's role: 'requester' or 'candidate'")
    outcome: str = Field(..., description="Outcome: 'approved', 'denied', 'pending', 'cancelled'")
    context: str | None = Field(None, description="Context provided for the intro")
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    
    def model_dump_json_safe(self) -> dict[str, Any]:
        """Convert to JSON-safe dictionary."""
        data = self.model_dump(mode="json")
        return data


class Profile(BaseModel):
    """
    User profile for the Swarm matchmaking system.
    
    Contains user information, preferences, and history needed
    for agents to evaluate introduction requests.
    """
    
    phone: str = Field(..., description="Phone number in E.164 format (primary key)")
    name: str | None = Field(None, description="User's display name")
    bio: str | None = Field(None, description="User's bio or description")
    interests: list[str] = Field(default_factory=list, description="List of interests (e.g., ['AI', 'startups'])")
    values: list[str] = Field(default_factory=list, description="List of values (e.g., ['collaboration', 'innovation'])")
    intro_preferences: dict[str, Any] = Field(
        default_factory=dict, 
        description="Intro preferences/constraints (e.g., max_intros_per_week, preferred_times)"
    )
    history: list[IntroHistoryEntry] = Field(default_factory=list, description="List of past introductions")
    opt_in_status: bool = Field(True, description="Whether user is opted in to receive intros")
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    
    def add_history_entry(self, entry: IntroHistoryEntry) -> None:
        """Add an intro history entry and update timestamp."""
        self.history.append(entry)
        self.updated_at = datetime.now(timezone.utc)
    
    def get_intros_with(self, other_phone: str) -> list[IntroHistoryEntry]:
        """Get all intro history entries involving another phone number."""
        return [h for h in self.history if h.other_party_phone == other_phone]
    
    def to_store_dict(self) -> dict[str, Any]:
        """Convert to dictionary for JSON storage."""
        return self.model_dump(mode="json")
    
    @classmethod
    def from_store_dict(cls, data: dict[str, Any]) -> "Profile":
        """Create Profile from stored dictionary."""
        return cls(**data)


class RelationshipInfo(BaseModel):
    """Information about the relationship between two users."""
    
    have_met: bool = Field(..., description="Whether the two users have been introduced before")
    shared_history: list[IntroHistoryEntry] = Field(
        default_factory=list, 
        description="Past introductions between these two users"
    )
    intro_count: int = Field(0, description="Number of past intros between them")
    last_intro_date: datetime | None = Field(None, description="Date of most recent intro if any")

