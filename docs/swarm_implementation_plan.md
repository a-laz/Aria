# Swarm Backend - Hackathon MVP Implementation Plan

## Overview

This document outlines the implementation plan for a multi-agent introduction/matchmaking system that processes requests via iMessage, evaluates them through AI agents, and delivers decisions back to users.

---

## Architecture Summary

```
┌─────────────────────────────────────────────────────────────────────────┐
│  Users (iMessage)                                                        │
│    User A (Requester) ──┬──► Series iMessage Service API ◄──┬── User B  │
│                         │         (Series Sandbox)          │(Candidate)│
└─────────────────────────┼───────────────────────────────────┼───────────┘
                          ▼                                   │
┌─────────────────────────────────────────────────────────────────────────┐
│  Swarm Backend                                                           │
│  ┌──────────────────────────────────────────────────────────────────┐   │
│  │  Series Adapter (Webhook + API Client)                            │   │
│  └──────────────────────┬───────────────────────────────────────────┘   │
│                         ▼                                                │
│  ┌──────────────────────────────────────────────────────────────────┐   │
│  │  Kafka Topic (team-swarm)                                         │   │
│  └───────┬──────────────────────────────────────┬───────────────────┘   │
│          ▼                                      ▼                        │
│  ┌───────────────┐    ┌─────────────────────────────────────────────┐   │
│  │ Swarm Council │    │  Swarm Engine (CrewAI)                       │   │
│  │ UI - Demo     │    │  ┌─────────┐ ┌───────┐ ┌────────┐ ┌───────┐ │   │
│  │ Viewer        │    │  │ Value   │ │ Vibes │ │ Safety │ │Broker │ │   │
│  └───────────────┘    │  │ Agent   │ │ Agent │ │& Timing│ │& Orch │ │   │
│                       │  └────┬────┘ └───┬───┘ └────┬───┘ └───┬───┘ │   │
│                       └───────┼──────────┼──────────┼─────────┼─────┘   │
│                               ▼          ▼          ▼         ▼         │
│                       ┌───────────────────┐  ┌──────────────────┐       │
│                       │ Profile Store     │  │ Claude API       │       │
│                       │ (JSON or DB)      │  │                  │       │
│                       └───────────────────┘  └──────────────────┘       │
└─────────────────────────────────────────────────────────────────────────┘
```

---

## Phase 1: Foundation & Infrastructure (Days 1-2)

### 1.1 Project Setup

```bash
swarm-backend/
├── src/
│   ├── adapters/
│   │   └── series_adapter.py       # Webhook + API client
│   ├── agents/
│   │   ├── value_agent.py
│   │   ├── vibes_agent.py
│   │   ├── safety_timing_agent.py
│   │   └── broker_orchestrator.py
│   ├── engine/
│   │   └── swarm_engine.py         # CrewAI orchestration
│   ├── events/
│   │   ├── producers.py
│   │   └── consumers.py
│   ├── models/
│   │   ├── intro_request.py
│   │   ├── profile.py
│   │   └── decision.py
│   ├── store/
│   │   └── profile_store.py
│   └── api/
│       └── webhook_server.py
├── ui/
│   └── swarm_council/              # Demo viewer
├── config/
│   └── settings.py
├── tests/
├── docker-compose.yml
├── requirements.txt
└── README.md
```

### 1.2 Dependencies

```txt
# requirements.txt
crewai>=0.28.0
anthropic>=0.18.0
kafka-python>=2.0.2
fastapi>=0.109.0
uvicorn>=0.27.0
pydantic>=2.5.0
httpx>=0.26.0
python-dotenv>=1.0.0
streamlit>=1.31.0          # For Swarm Council UI
```

### 1.3 Environment Configuration

```python
# config/settings.py
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    # Series API
    SERIES_API_BASE_URL: str
    SERIES_API_KEY: str
    SERIES_WEBHOOK_SECRET: str
    
    # Kafka
    KAFKA_BOOTSTRAP_SERVERS: str = "localhost:9092"
    KAFKA_TOPIC: str = "team-swarm"
    KAFKA_CONSUMER_GROUP: str = "swarm-engine"
    
    # Claude API
    ANTHROPIC_API_KEY: str
    
    # Profile Store
    PROFILE_STORE_PATH: str = "./data/profiles.json"
    # Or for DB: DATABASE_URL: str
    
    class Config:
        env_file = ".env"
```

### 1.4 Docker Compose (Local Kafka)

```yaml
# docker-compose.yml
version: '3.8'
services:
  zookeeper:
    image: confluentinc/cp-zookeeper:latest
    environment:
      ZOOKEEPER_CLIENT_PORT: 2181

  kafka:
    image: confluentinc/cp-kafka:latest
    depends_on:
      - zookeeper
    ports:
      - "9092:9092"
    environment:
      KAFKA_BROKER_ID: 1
      KAFKA_ZOOKEEPER_CONNECT: zookeeper:2181
      KAFKA_ADVERTISED_LISTENERS: PLAINTEXT://localhost:9092
      KAFKA_OFFSETS_TOPIC_REPLICATION_FACTOR: 1

  swarm-backend:
    build: .
    depends_on:
      - kafka
    env_file:
      - .env
    ports:
      - "8000:8000"
```

---

## Phase 2: Series Adapter (Days 2-3)

### 2.1 Webhook Server

```python
# src/api/webhook_server.py
from fastapi import FastAPI, Request, HTTPException
from src.events.producers import publish_intro_event

app = FastAPI()

@app.post("/webhooks/series")
async def handle_series_webhook(request: Request):
    """Handle inbound webhooks from Series iMessage API"""
    payload = await request.json()
    event_type = payload.get("event_type")
    
    if event_type == "message.received":
        await process_inbound_message(payload)
    elif event_type == "reaction.added":
        await process_reaction(payload)
    
    return {"status": "ok"}

async def process_inbound_message(payload: dict):
    """Parse message and publish to Kafka if it's an intro request"""
    message = payload.get("message", {})
    
    # Detect intro request pattern
    if is_intro_request(message):
        event = {
            "type": "intro_request",
            "requester_phone": message["from"],
            "candidate_phone": extract_candidate(message),
            "message_id": message["id"],
            "chat_id": payload["chat_id"],
            "timestamp": message["created_at"]
        }
        await publish_intro_event(event)
```

### 2.2 Series API Client

```python
# src/adapters/series_adapter.py
import httpx
from config.settings import Settings

class SeriesAdapter:
    def __init__(self, settings: Settings):
        self.base_url = settings.SERIES_API_BASE_URL
        self.api_key = settings.SERIES_API_KEY
        self.client = httpx.AsyncClient(
            headers={"Authorization": f"Bearer {self.api_key}"}
        )
    
    async def send_message(self, chat_id: str, message: str):
        """Send outbound DM or group chat message"""
        response = await self.client.post(
            f"{self.base_url}/api/chats/{chat_id}/chat_messages",
            json={"message": {"body": message}}
        )
        return response.json()
    
    async def create_group_chat(self, participants: list[str], message: str):
        """Create new group chat for intro"""
        response = await self.client.post(
            f"{self.base_url}/api/chats",
            json={
                "chat": {"participant_phones": participants},
                "message": {"body": message},
                "send_from": self.sender_phone
            }
        )
        return response.json()
    
    async def check_imessage_availability(self, phone: str) -> bool:
        """Check if phone number has iMessage"""
        response = await self.client.post(
            f"{self.base_url}/api/i_message_availability/check",
            json={"phone_number": phone}
        )
        return response.json().get("available", False)
```

---

## Phase 3: Kafka Event Layer (Day 3)

### 3.1 Event Models

```python
# src/models/events.py
from pydantic import BaseModel
from datetime import datetime
from enum import Enum

class EventType(str, Enum):
    INTRO_REQUEST = "intro_request"
    OPT_IN_REPLY = "opt_in_reply"
    PROPOSAL = "proposal"
    VOTE = "vote"
    DECISION = "decision"
    AUDIT = "audit"

class IntroRequestEvent(BaseModel):
    type: EventType = EventType.INTRO_REQUEST
    requester_phone: str
    candidate_phone: str
    message_id: str
    chat_id: str
    context: str | None = None
    timestamp: datetime

class DecisionEvent(BaseModel):
    type: EventType = EventType.DECISION
    intro_request_id: str
    approved: bool
    reasoning: dict  # Aggregated from all agents
    suggested_message: str | None = None
    timestamp: datetime
```

### 3.2 Kafka Producer

```python
# src/events/producers.py
import json
from kafka import KafkaProducer
from config.settings import Settings

settings = Settings()

producer = KafkaProducer(
    bootstrap_servers=settings.KAFKA_BOOTSTRAP_SERVERS,
    value_serializer=lambda v: json.dumps(v).encode('utf-8')
)

async def publish_intro_event(event: dict):
    """Publish intro request to Kafka topic"""
    producer.send(settings.KAFKA_TOPIC, value=event)
    producer.flush()

async def publish_decision(decision: dict):
    """Publish agent decision back to Kafka"""
    producer.send(settings.KAFKA_TOPIC, value=decision)
    producer.flush()
```

### 3.3 Kafka Consumer

```python
# src/events/consumers.py
import json
from kafka import KafkaConsumer
from config.settings import Settings
from src.engine.swarm_engine import SwarmEngine

settings = Settings()

class EventConsumer:
    def __init__(self):
        self.consumer = KafkaConsumer(
            settings.KAFKA_TOPIC,
            bootstrap_servers=settings.KAFKA_BOOTSTRAP_SERVERS,
            group_id=settings.KAFKA_CONSUMER_GROUP,
            value_deserializer=lambda m: json.loads(m.decode('utf-8'))
        )
        self.engine = SwarmEngine()
    
    async def start(self):
        """Main consumer loop"""
        for message in self.consumer:
            event = message.value
            
            if event["type"] == "intro_request":
                await self.engine.process_intro_request(event)
            elif event["type"] == "decision":
                await self.handle_decision(event)
    
    async def handle_decision(self, decision: dict):
        """Route decision back to Series Adapter"""
        from src.adapters.series_adapter import SeriesAdapter
        adapter = SeriesAdapter(settings)
        
        if decision["approved"]:
            await adapter.create_group_chat(
                participants=[
                    decision["requester_phone"],
                    decision["candidate_phone"]
                ],
                message=decision["suggested_message"]
            )
```

---

## Phase 4: Profile Store (Day 3-4)

### 4.1 Profile Model

```python
# src/models/profile.py
from pydantic import BaseModel
from datetime import datetime

class Profile(BaseModel):
    phone: str
    name: str | None = None
    bio: str | None = None
    interests: list[str] = []
    values: list[str] = []
    intro_preferences: dict = {}
    history: list[dict] = []  # Past intros
    opt_in_status: bool = True
    created_at: datetime
    updated_at: datetime
```

### 4.2 Profile Store Implementation

```python
# src/store/profile_store.py
import json
from pathlib import Path
from src.models.profile import Profile
from config.settings import Settings

class ProfileStore:
    """JSON-based profile store (swap for DB in production)"""
    
    def __init__(self, settings: Settings):
        self.path = Path(settings.PROFILE_STORE_PATH)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._load()
    
    def _load(self):
        if self.path.exists():
            self.profiles = json.loads(self.path.read_text())
        else:
            self.profiles = {}
    
    def _save(self):
        self.path.write_text(json.dumps(self.profiles, default=str, indent=2))
    
    def get(self, phone: str) -> Profile | None:
        data = self.profiles.get(phone)
        return Profile(**data) if data else None
    
    def upsert(self, profile: Profile):
        self.profiles[profile.phone] = profile.model_dump()
        self._save()
    
    def get_relationship(self, phone_a: str, phone_b: str) -> dict:
        """Get any existing relationship/history between two users"""
        profile_a = self.get(phone_a)
        profile_b = self.get(phone_b)
        
        shared_intros = []
        if profile_a:
            shared_intros = [
                h for h in profile_a.history 
                if h.get("other_party") == phone_b
            ]
        
        return {
            "have_met": len(shared_intros) > 0,
            "history": shared_intros
        }
```

---

## Phase 5: Swarm Engine with CrewAI (Days 4-6)

### 5.1 Agent Definitions

```python
# src/agents/value_agent.py
from crewai import Agent

def create_value_agent():
    return Agent(
        role="Value Alignment Analyst",
        goal="Evaluate whether an introduction aligns with both parties' stated values and professional goals",
        backstory="""You are an expert at understanding people's core values 
        and determining if two individuals would have a mutually beneficial connection.
        You analyze profiles, past interactions, and stated preferences to assess value alignment.""",
        verbose=True,
        allow_delegation=False
    )
```

```python
# src/agents/vibes_agent.py
from crewai import Agent

def create_vibes_agent():
    return Agent(
        role="Social Compatibility Analyst",
        goal="Assess the social and interpersonal compatibility between two people",
        backstory="""You specialize in reading social dynamics and predicting 
        how well two people will get along. You consider communication styles,
        personality indicators, shared interests, and social context.""",
        verbose=True,
        allow_delegation=False
    )
```

```python
# src/agents/safety_timing_agent.py
from crewai import Agent

def create_safety_timing_agent():
    return Agent(
        role="Safety and Timing Coordinator",
        goal="Ensure introductions are safe, appropriate, and well-timed for both parties",
        backstory="""You are responsible for protecting users from unwanted contacts,
        spam, and poorly-timed introductions. You check opt-in status, recent activity,
        rate limits, and any red flags in the request.""",
        verbose=True,
        allow_delegation=False
    )
```

```python
# src/agents/broker_orchestrator.py
from crewai import Agent

def create_broker_agent():
    return Agent(
        role="Introduction Broker",
        goal="Make final decisions on introductions and craft personalized intro messages",
        backstory="""You are the final decision maker for introductions. You synthesize
        input from all other agents, weigh the evidence, and make a go/no-go decision.
        When approved, you craft a warm, personalized introduction message.""",
        verbose=True,
        allow_delegation=True
    )
```

### 5.2 Task Definitions

```python
# src/engine/tasks.py
from crewai import Task

def create_value_task(agent, context: dict):
    return Task(
        description=f"""
        Analyze the value alignment for this introduction request:
        
        Requester Profile: {context['requester_profile']}
        Candidate Profile: {context['candidate_profile']}
        Request Context: {context['request_context']}
        
        Evaluate:
        1. Do their stated values align?
        2. Could this introduction create mutual value?
        3. Are there any value conflicts?
        
        Provide a score (0-100) and reasoning.
        """,
        agent=agent,
        expected_output="JSON with 'score' (0-100) and 'reasoning' (string)"
    )

def create_vibes_task(agent, context: dict):
    return Task(
        description=f"""
        Assess social compatibility for this introduction:
        
        Requester Profile: {context['requester_profile']}
        Candidate Profile: {context['candidate_profile']}
        Relationship History: {context['relationship']}
        
        Consider:
        1. Communication style compatibility
        2. Shared interests and conversation starters
        3. Potential awkwardness factors
        
        Provide a score (0-100) and reasoning.
        """,
        agent=agent,
        expected_output="JSON with 'score' (0-100) and 'reasoning' (string)"
    )

def create_safety_task(agent, context: dict):
    return Task(
        description=f"""
        Evaluate safety and timing for this introduction:
        
        Candidate opt-in status: {context['candidate_opt_in']}
        Candidate recent intro count: {context['recent_intros']}
        Request frequency from requester: {context['requester_frequency']}
        Any flagged behavior: {context['flags']}
        
        Check:
        1. Is the candidate opted in to receive intros?
        2. Is this within rate limits?
        3. Are there any safety red flags?
        4. Is timing appropriate (time of day, recent activity)?
        
        Provide APPROVE/BLOCK decision with reasoning.
        """,
        agent=agent,
        expected_output="JSON with 'decision' (APPROVE/BLOCK) and 'reasoning' (string)"
    )

def create_broker_task(agent, context: dict, dependencies: list):
    return Task(
        description=f"""
        Make final introduction decision based on agent evaluations:
        
        Value Assessment: {{value_result}}
        Vibes Assessment: {{vibes_result}}
        Safety Assessment: {{safety_result}}
        
        Original Request Context: {context['request_context']}
        
        If APPROVED:
        - Craft a warm, personalized intro message
        - Include shared interests or connection points
        - Keep it concise (2-3 sentences)
        
        If DENIED:
        - Provide clear reasoning (for audit)
        - Suggest alternative actions if appropriate
        """,
        agent=agent,
        expected_output="JSON with 'approved' (bool), 'reasoning' (dict), 'intro_message' (string if approved)",
        context=dependencies
    )
```

### 5.3 Swarm Engine Orchestration

```python
# src/engine/swarm_engine.py
from crewai import Crew, Process
from anthropic import Anthropic
from src.agents.value_agent import create_value_agent
from src.agents.vibes_agent import create_vibes_agent
from src.agents.safety_timing_agent import create_safety_timing_agent
from src.agents.broker_orchestrator import create_broker_agent
from src.engine.tasks import *
from src.store.profile_store import ProfileStore
from src.events.producers import publish_decision
from config.settings import Settings

class SwarmEngine:
    def __init__(self):
        self.settings = Settings()
        self.profile_store = ProfileStore(self.settings)
        self.claude = Anthropic(api_key=self.settings.ANTHROPIC_API_KEY)
        
        # Initialize agents
        self.value_agent = create_value_agent()
        self.vibes_agent = create_vibes_agent()
        self.safety_agent = create_safety_timing_agent()
        self.broker_agent = create_broker_agent()
    
    async def process_intro_request(self, event: dict):
        """Main entry point for processing intro requests"""
        
        # 1. Gather context from Profile Store
        context = await self._build_context(event)
        
        # 2. Create tasks
        value_task = create_value_task(self.value_agent, context)
        vibes_task = create_vibes_task(self.vibes_agent, context)
        safety_task = create_safety_task(self.safety_agent, context)
        broker_task = create_broker_task(
            self.broker_agent, 
            context,
            dependencies=[value_task, vibes_task, safety_task]
        )
        
        # 3. Create and run crew
        crew = Crew(
            agents=[
                self.value_agent,
                self.vibes_agent,
                self.safety_agent,
                self.broker_agent
            ],
            tasks=[value_task, vibes_task, safety_task, broker_task],
            process=Process.sequential,  # Or Process.hierarchical
            verbose=True
        )
        
        result = crew.kickoff()
        
        # 4. Publish decision
        decision = {
            "type": "decision",
            "intro_request_id": event["message_id"],
            "requester_phone": event["requester_phone"],
            "candidate_phone": event["candidate_phone"],
            "approved": result.get("approved", False),
            "reasoning": result.get("reasoning", {}),
            "suggested_message": result.get("intro_message"),
            "timestamp": datetime.utcnow().isoformat()
        }
        
        await publish_decision(decision)
        
        # 5. Publish audit event for demo viewer
        await self._publish_audit(event, result)
    
    async def _build_context(self, event: dict) -> dict:
        """Build context dictionary for agents"""
        requester = self.profile_store.get(event["requester_phone"])
        candidate = self.profile_store.get(event["candidate_phone"])
        relationship = self.profile_store.get_relationship(
            event["requester_phone"],
            event["candidate_phone"]
        )
        
        return {
            "requester_profile": requester.model_dump() if requester else {},
            "candidate_profile": candidate.model_dump() if candidate else {},
            "relationship": relationship,
            "request_context": event.get("context", ""),
            "candidate_opt_in": candidate.opt_in_status if candidate else False,
            "recent_intros": self._count_recent_intros(candidate) if candidate else 0,
            "requester_frequency": self._get_request_frequency(requester) if requester else 0,
            "flags": []
        }
    
    async def _publish_audit(self, event: dict, result: dict):
        """Publish audit event for Swarm Council UI"""
        audit_event = {
            "type": "audit",
            "timestamp": datetime.utcnow().isoformat(),
            "intro_request": event,
            "agent_results": result,
            "final_decision": result.get("approved", False)
        }
        await publish_intro_event(audit_event)
```

---

## Phase 6: Swarm Council UI (Day 6-7)

### 6.1 Streamlit Demo Viewer

```python
# ui/swarm_council/app.py
import streamlit as st
import json
from kafka import KafkaConsumer
from datetime import datetime
import pandas as pd

st.set_page_config(page_title="Swarm Council", layout="wide")

st.title("🐝 Swarm Council - Demo Viewer")

# Initialize session state
if 'events' not in st.session_state:
    st.session_state.events = []

# Sidebar controls
with st.sidebar:
    st.header("Controls")
    if st.button("🔄 Refresh Events"):
        st.rerun()
    
    filter_type = st.selectbox(
        "Filter by type",
        ["All", "intro_request", "decision", "audit"]
    )

# Main content
col1, col2 = st.columns([2, 1])

with col1:
    st.header("Event Stream")
    
    # Display events
    for event in reversed(st.session_state.events[-50:]):
        if filter_type != "All" and event.get("type") != filter_type:
            continue
            
        with st.expander(
            f"{event.get('type', 'unknown')} - {event.get('timestamp', 'N/A')[:19]}",
            expanded=False
        ):
            st.json(event)

with col2:
    st.header("Statistics")
    
    if st.session_state.events:
        df = pd.DataFrame(st.session_state.events)
        
        # Decision stats
        decisions = [e for e in st.session_state.events if e.get("type") == "decision"]
        if decisions:
            approved = sum(1 for d in decisions if d.get("approved"))
            st.metric("Approval Rate", f"{approved/len(decisions)*100:.1f}%")
            st.metric("Total Decisions", len(decisions))
        
        # Show recent agent reasoning
        st.subheader("Recent Agent Reasoning")
        audits = [e for e in st.session_state.events if e.get("type") == "audit"]
        if audits:
            latest = audits[-1]
            results = latest.get("agent_results", {})
            
            st.write("**Value Agent:**", results.get("value_score", "N/A"))
            st.write("**Vibes Agent:**", results.get("vibes_score", "N/A"))
            st.write("**Safety Agent:**", results.get("safety_decision", "N/A"))

# Background Kafka consumer (simplified - use threading in production)
@st.cache_resource
def get_consumer():
    return KafkaConsumer(
        'team-swarm',
        bootstrap_servers='localhost:9092',
        value_deserializer=lambda m: json.loads(m.decode('utf-8')),
        auto_offset_reset='latest',
        consumer_timeout_ms=1000
    )

# Poll for new events
try:
    consumer = get_consumer()
    for message in consumer:
        if message.value.get("type") == "audit":
            st.session_state.events.append(message.value)
except:
    pass
```

---

## Phase 7: Integration & Testing (Day 7-8)

### 7.1 Integration Test

```python
# tests/test_integration.py
import pytest
from src.engine.swarm_engine import SwarmEngine
from src.store.profile_store import ProfileStore

@pytest.fixture
def engine():
    return SwarmEngine()

@pytest.fixture
def sample_profiles(profile_store):
    profile_store.upsert(Profile(
        phone="+1234567890",
        name="Alice",
        values=["innovation", "collaboration"],
        interests=["AI", "startups"],
        opt_in_status=True
    ))
    profile_store.upsert(Profile(
        phone="+0987654321",
        name="Bob",
        values=["growth", "collaboration"],
        interests=["AI", "product"],
        opt_in_status=True
    ))

async def test_intro_flow(engine, sample_profiles):
    """Test complete intro request flow"""
    event = {
        "type": "intro_request",
        "requester_phone": "+1234567890",
        "candidate_phone": "+0987654321",
        "message_id": "test-123",
        "chat_id": "chat-456",
        "context": "Would love to connect about AI products"
    }
    
    # This would normally publish to Kafka
    result = await engine.process_intro_request(event)
    
    assert "approved" in result
    assert "reasoning" in result
```

### 7.2 Webhook Test Script

```python
# tests/test_webhook.py
import httpx

async def test_webhook_endpoint():
    """Simulate Series webhook"""
    payload = {
        "event_type": "message.received",
        "chat_id": "chat-123",
        "message": {
            "id": "msg-456",
            "from": "+1234567890",
            "body": "Can you introduce me to Bob? He seems great for our AI project.",
            "created_at": "2024-01-15T10:30:00Z"
        }
    }
    
    async with httpx.AsyncClient() as client:
        response = await client.post(
            "http://localhost:8000/webhooks/series",
            json=payload
        )
        assert response.status_code == 200
```

---

## Phase 8: Deployment Checklist

### 8.1 Pre-Launch

- [ ] Configure Series API credentials
- [ ] Set up Kafka cluster (or use Series-provided credentials)
- [ ] Configure Claude API key
- [ ] Initialize Profile Store with seed data
- [ ] Set up webhook URL with Series
- [ ] Test end-to-end flow with test phone numbers

### 8.2 Environment Variables

```bash
# .env
SERIES_API_BASE_URL=https://api.series.com
SERIES_API_KEY=your_api_key
SERIES_WEBHOOK_SECRET=your_webhook_secret

KAFKA_BOOTSTRAP_SERVERS=your_kafka_servers
KAFKA_TOPIC=team-swarm
KAFKA_CONSUMER_GROUP=swarm-engine

ANTHROPIC_API_KEY=your_claude_key

PROFILE_STORE_PATH=./data/profiles.json
```

### 8.3 Run Commands

```bash
# Start infrastructure
docker-compose up -d kafka zookeeper

# Start webhook server
uvicorn src.api.webhook_server:app --host 0.0.0.0 --port 8000

# Start event consumer (separate terminal)
python -m src.events.consumers

# Start demo UI (separate terminal)
streamlit run ui/swarm_council/app.py
```

---

## Timeline Summary

| Phase | Days | Deliverables |
|-------|------|--------------|
| 1. Foundation | 1-2 | Project structure, Docker, config |
| 2. Series Adapter | 2-3 | Webhook server, API client |
| 3. Kafka Layer | 3 | Producers, consumers, event models |
| 4. Profile Store | 3-4 | Profile model, JSON/DB store |
| 5. Swarm Engine | 4-6 | All agents, CrewAI orchestration |
| 6. Council UI | 6-7 | Streamlit demo viewer |
| 7. Integration | 7-8 | Testing, bug fixes |
| **Total** | **8 days** | **MVP Complete** |

---

## Future Enhancements

1. **Database Migration**: Move from JSON to PostgreSQL/MongoDB
2. **Agent Memory**: Add conversation history for better context
3. **ML Feedback Loop**: Train on approved/rejected intros
4. **Rate Limiting**: Implement Redis-based rate limiting
5. **Multi-tenant**: Support multiple teams with isolated Kafka topics
6. **Analytics Dashboard**: Expand Swarm Council UI with charts