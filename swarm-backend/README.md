# Swarm Backend - AI-Powered Introduction Matchmaking

A multi-agent system that processes introduction requests via iMessage, evaluates them through AI agents, and delivers decisions back to users.

## Feature Summary

**Swarm Backend** is an intelligent matchmaking service that:

- **Receives iMessage webhooks** from the Series API when users request introductions
- **Detects intro requests** using keyword matching + Claude AI fallback
- **Publishes events to Kafka** for processing by the AI agent swarm
- **Evaluates introductions** through specialized AI agents (Value, Vibes, Safety, Broker)
- **Delivers decisions** back to users via iMessage group chats

### Core Components

| Component | Description |
|-----------|-------------|
| **Webhook Server** | FastAPI server receiving Series iMessage webhooks |
| **Intro Detector** | Keyword + OpenAI-powered intro request detection |
| **Kafka Producer** | Publishes events to Kafka topic for async processing |
| **Event Consumer** | Consumes Kafka events with handler routing |
| **Event Models** | Typed Pydantic models for all system events |
| **Series Adapter** | API client for sending messages and creating group chats |
| **Swarm Engine** | CrewAI orchestration of AI agents (Phase 5) |
| **Profile Store** | User profiles and relationship history (Phase 4) |

---

## Architecture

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
│  │  Webhook Server (FastAPI) ──► Intro Detector ──► Kafka Producer  │   │
│  └──────────────────────────────────────────────────────────────────┘   │
│                         ▼                                                │
│  ┌──────────────────────────────────────────────────────────────────┐   │
│  │  Kafka Topic (team-swarm)                                         │   │
│  └───────┬──────────────────────────────────────┬───────────────────┘   │
│          ▼                                      ▼                        │
│  ┌───────────────┐    ┌─────────────────────────────────────────────┐   │
│  │ Swarm Council │    │  Swarm Engine (CrewAI)                       │   │
│  │ UI - Demo     │    │  Value Agent │ Vibes Agent │ Safety │ Broker│   │
│  └───────────────┘    └─────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────────────┘
```

---

## Implementation Progress

| Phase | Status | Description |
|-------|--------|-------------|
| **Phase 1** | ✅ Complete | Foundation & Infrastructure |
| **Phase 2** | ✅ Complete | Series Adapter (Webhook + API Client) |
| **Phase 3** | ✅ Complete | Kafka Event Layer |
| **Phase 4** | ✅ Complete | Profile Store |
| **Phase 5** | ✅ Complete | Swarm Engine with CrewAI |
| **Phase 6** | ✅ Complete | Swarm Council UI |
| **Phase 7** | ✅ Complete | Integration & Testing |
| **Phase 8** | ✅ Complete | Production Deployment & Series Integration |

### Phase 1: Foundation (Complete)
- Docker Compose with Kafka + Zookeeper
- Settings with pydantic-settings (local + Confluent Cloud support)
- Python package structure with all `__init__.py` files

### Phase 2: Series Adapter (Complete)
- **Webhook Server**: FastAPI with `/webhooks/series` endpoint, signature verification
- **Intro Detector**: Keyword matching (17 phrases) + OpenAI fallback + phone/name extraction
- **Kafka Producer**: Async event publishing with SASL support
- **Series Adapter**: Full async API client for iMessage operations

### Phase 3: Kafka Event Layer (Complete)
- **Event Models**: Pydantic models for all system events (IntroRequest, Decision, OptInReply, Vote, Proposal, Audit)
- **Event Consumer**: `EventConsumer` class with handler registration, event routing, graceful shutdown
- **Producer Functions**: `publish_decision()`, `publish_audit()`, `publish_opt_in_reply()`, `publish_vote()`
- **Event Parser**: `parse_event()` utility to deserialize Kafka messages into typed models

### Phase 4: Profile Store (Complete)
- **Profile Model**: `Profile` with phone, name, bio, interests, values, intro_preferences, history, opt_in_status
- **IntroHistoryEntry**: Typed model for past intro records with role, outcome, and context
- **ProfileStore**: JSON-based persistence with CRUD operations (`get`, `upsert`, `delete`, `list_all`)
- **Relationship Queries**: `get_relationship()` to check shared history between users
- **Metrics**: `count_recent_intros()`, `get_request_frequency()` for rate limiting
- **Opt-in Management**: `set_opt_in_status()`, `is_opted_in()` for user preferences

### Phase 5: Swarm Engine with CrewAI (Complete)
- **Value Agent**: Evaluates value alignment between requester and candidate
- **Vibes Agent**: Assesses social/interpersonal compatibility
- **Safety & Timing Agent**: Ensures safety, consent, and appropriate timing
- **Broker Agent**: Makes final decisions and crafts intro messages
- **Task Definitions**: Structured prompts for each agent with JSON output formats
- **SwarmEngine**: Main orchestration class coordinating all agents
- **Result Processing**: `SwarmEngineResult` with approval status, reasoning, and scores
- **Kafka Integration**: Publishes votes, decisions, and audit events

### Phase 6: Swarm Council UI (Complete)
- **Streamlit Dashboard**: Real-time visualization of agent swarm activity
- **Event Stream**: Filterable, expandable event cards with color-coding by type
- **Statistics Dashboard**: Metrics, approval rates, and agent score charts
- **Agent Reasoning Panel**: Score gauges, reasoning breakdown, and intro message preview
- **Demo Controls**: Test event injection and full flow simulation
- **Kafka Stream Service**: Background consumer for real-time event updates
- **Event Store**: Thread-safe in-memory storage with statistics calculation

### Phase 7: Integration & Testing (Complete)
- **End-to-End Tests**: Full flow from webhook to decision delivery (approved/denied scenarios)
- **Webhook Integration**: Webhook + Kafka producer integration with signature verification
- **Consumer Integration**: EventConsumer + SwarmEngine routing and processing
- **Delivery Integration**: Engine + Series adapter for group chat creation
- **Error Handling**: Kafka unavailability, Series API errors, malformed payloads
- **Edge Cases**: Missing profiles, concurrent processing, recovery scenarios

### Phase 8: Production Deployment (Complete)
- **Series Kafka Consumer**: `SeriesKafkaConsumer` for Confluent Cloud with SASL_SSL authentication
- **Worker Process**: Main `worker.py` entry point that ties consumer, engine, and delivery together
- **Settings Updates**: Added Series-specific config (sender phone, Kafka topic, client ID)
- **API Payload Fixes**: Updated Series adapter to use correct field names (`text`, `phone_numbers`)
- **Environment Template**: Updated `env.example` with all required configuration options
- **Seed Profiles**: Sample user profiles for hackathon demo in `data/profiles.json`

---

## Quick Start

### Prerequisites

- Python 3.12+
- Docker & Docker Compose
- Series API credentials (for production)
- OpenAI API key (for AI intro detection)

### 1. Clone and Setup

```bash
cd swarm-backend

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

### 2. Configure Environment

```bash
# Copy example environment file
cp env.example .env

# Edit .env with your credentials
```

Required environment variables:
```bash
SERIES_API_BASE_URL=https://api.series.com
SERIES_API_KEY=your_api_key
SERIES_WEBHOOK_SECRET=your_webhook_secret
OPENAI_API_KEY=your_openai_key

# For local Kafka (default)
KAFKA_BOOTSTRAP_SERVERS=localhost:9092
KAFKA_TOPIC=team-swarm
```

### 3. Start Kafka (Local Development)

```bash
docker compose up -d
```

This starts:
- Zookeeper on port 2181
- Kafka on port 9092
- (Optional) Kafka UI on port 8080 with `--profile debug`

### 4. Run the Webhook Server

```bash
uvicorn src.api.webhook_server:app --host 0.0.0.0 --port 8000 --reload
```

The server is now running at `http://localhost:8000`

### 5. Set Up Ngrok (For Mobile Testing)

To test the collaboration challenge flow on mobile devices, you'll need to expose both the frontend and backend via ngrok:

**Backend (Port 8000):**
```bash
ngrok http 8000
# Note the ngrok URL (e.g., https://hi.ngrok.app)
```

**Frontend (Port 5173):**
```bash
ngrok http 5173
# Note the ngrok URL (e.g., https://add.ngrok.app)
```

The frontend will automatically detect when it's accessed via ngrok and use the backend ngrok URL for API calls. Make sure to update the CORS settings in `src/api/webhook_server.py` to include your ngrok domains.

### 6. Test the Endpoints

```bash
# Health check
curl http://localhost:8000/health

# Simulate a webhook (dev mode - no signature required)
curl -X POST http://localhost:8000/webhooks/series \
  -H "Content-Type: application/json" \
  -d '{
    "event_type": "message.received",
    "chat_id": "chat-123",
    "message": {
      "id": "msg-456",
      "from": "+15551234567",
      "body": "Can you introduce me to John Smith?",
      "created_at": "2024-01-15T10:30:00Z"
    }
  }'
```

---

## ARIA Collaboration Challenge System

The backend includes the ARIA AI Engine for generating collaboration challenges and judging chemistry between participants.

### Testing Challenge Link Flow

To test sending challenge links via iMessage, use the `test_send_link.py` script:

**Important**: The script must be run from the `swarm-backend` directory (or from within `tests/` subdirectory).

```bash
# Navigate to the swarm-backend directory
cd swarm-backend

# Run the test script (uses https://add.ngrok.app by default)
python tests/test_send_link.py

# Or specify a custom ngrok URL
python tests/test_send_link.py --ngrok-url https://your-ngrok-url.ngrok.app

# Or use environment variable
NGROK_URL=https://add.ngrok.app python tests/test_send_link.py

# Alternative: Run from tests directory (also works)
cd tests
python test_send_link.py --ngrok-url https://add.ngrok.app
```

**What it does:**
1. Creates a challenge session with AI mode enabled
2. Generates a personalized collaboration challenge (with specific startup ideas)
3. Sends the challenge link via iMessage to your number (+13477919004)
4. The link opens the collaboration challenge interface on mobile

**Prerequisites:**
1. **Backend server must be running**:
   ```bash
   # In one terminal, start the backend
   cd swarm-backend
   uvicorn src.api.webhook_server:app --reload
   ```
   - Server should be on `localhost:8000` (or accessible via ngrok at `https://hi.ngrok.app`)

2. **Frontend accessible via ngrok URL** (default: `https://add.ngrok.app`)
   - Make sure your ngrok tunnel is active for the frontend

3. **Series API credentials** configured in `.env`:
   ```bash
   SERIES_API_KEY=your_api_key
   SERIES_SENDER_PHONE=+1234567890
   ```

4. **Profiles loaded** in `data/profiles.json`:
   - Your profile at `+13477919004` (Alex Lazarev)
   - Match profile at `+15551234567` (Alice Chen)

**Example Output:**
```
🔗 Using ngrok URL: https://add.ngrok.app
============================================================
Testing Send Link to Our Number
============================================================

1️⃣ Loading profiles...
   ✅ Using profiles:
   Our Number: Alex Lazarev (+13477919004)
   Match: Alice Chen (+15551234567)

2️⃣ Creating challenge session...
   📡 Calling backend API: POST /api/aria/create-challenge-session
   🤖 Enabling AI mode: Alice Chen (match) will be controlled by AI
   🔗 Using ngrok URL: https://add.ngrok.app
   ✅ Challenge session created!
   Session ID: 0bfaf8e7-e958-4234-aa22-c5f6cee70f6d
   Challenge URL: https://add.ngrok.app/challenge/0bfaf8e7-e958-4234-aa22-c5f6cee70f6d
   Challenge Title: AI Onboarding Duo
   Time Limit: 300 seconds

3️⃣ Sending challenge link via iMessage...
   📱 Creating new chat with +13477919004
   ✅ Created new chat (ID: 1703100)
   ✅ Successfully sent challenge link to +13477919004 via iMessage!

4️⃣ Summary:
------------------------------------------------------------
Session ID: 0bfaf8e7-e958-4234-aa22-c5f6cee70f6d
Challenge URL: https://add.ngrok.app/challenge/0bfaf8e7-e958-4234-aa22-c5f6cee70f6d
Sent to: +13477919004 (Alex Lazarev)
Match: Alice Chen
Challenge: AI Onboarding Duo
------------------------------------------------------------
============================================================
✅ Test Complete! Check your iMessage!
============================================================
```

**Troubleshooting:**

| Error | Solution |
|-------|----------|
| `ModuleNotFoundError: No module named 'src'` | Make sure you're running from `swarm-backend/` directory, not from the repo root |
| `❌ Our profile not found: +13477919004` | Check that `data/profiles.json` contains your profile with the correct phone number |
| `httpx.ReadTimeout` or connection timeout | Ensure backend server is running on `localhost:8000` (or ngrok URL is correct) |
| `ERR_BLOCKED_BY_CLIENT` or `Failed to fetch` | Verify CORS settings in `webhook_server.py` include your ngrok domain |
| Series API errors | Check `SERIES_API_KEY` and `SERIES_SENDER_PHONE` in `.env` file |
| Ngrok URL not working | Verify both frontend and backend ngrok tunnels are active and URLs match |

### Testing "Yes" Response Flow

To test what happens when a user responds "Yes" to a pending match, use the `test_yes_response.py` script:

```bash
# From the swarm-backend directory
cd swarm-backend

# Run the test script
python tests/test_yes_response.py

# Or from the tests directory
cd tests
python test_yes_response.py
```

**What it does:**
1. Loads profiles from `data/profiles.json`
2. Simulates a pending match between two profiles
3. Simulates the user sending "Yes" to accept the match
4. Generates a collaboration challenge directly (without FastAPI)
5. Shows what would happen in the full flow

**Note**: This script does NOT actually send messages through Series - it's a simulation for testing the challenge generation logic.

**Prerequisites:**
- Profiles loaded in `data/profiles.json`
- OpenAI API key configured in `.env` (for challenge generation)

### ARIA API Endpoints

**POST** `/api/aria/generate-challenge`
- Generates a personalized collaboration challenge for two profiles
- **Important**: Challenges now require specific startup ideas (not generic "blend of skills")
- Returns challenge with title, prompt, time limit, and judging criteria

**POST** `/api/aria/create-challenge-session`
- Creates a challenge session with a unique ID
- Returns frontend URL for accessing the challenge
- Supports AI mode for one participant
- Stores session data for frontend retrieval

**POST** `/api/aria/generate-ai-response`
- Generates AI responses for the AI participant in a challenge
- Uses profile context and conversation history
- Returns natural, collaborative responses

**POST** `/api/aria/judge-chemistry`
- Judges the chemistry and collaboration quality
- Returns scores for chemistry, collaboration, creativity, and substance
- Provides feedback and unlock status

**GET** `/api/aria/challenge-session/{session_id}`
- Retrieves challenge session data by ID
- Used by frontend to load challenge details

**POST** `/api/aria/send-contact-info`
- Sends matched participant's contact info via iMessage
- Includes name, email, phone, and LinkedIn

---

## Running Tests

```bash
# Run all tests
pytest tests/ -v

# Run Phase 1 tests only
pytest tests/phase1/ -v

# Run Phase 2 tests only
pytest tests/phase2/ -v

# Run Phase 3 tests only
pytest tests/phase3/ -v

# Run with coverage
pytest tests/ --cov=src --cov-report=html
```

**Test Summary**: 592 tests covering:
- **Phase 1**: Settings, imports, infrastructure
- **Phase 2**: Kafka producer, Series adapter, intro detection, webhook server
- **Phase 3**: Event models, EventConsumer, producer functions
- **Phase 4**: Profile model, ProfileStore CRUD, persistence, relationships, metrics
- **Phase 5**: Agent creation, task definitions, SwarmEngine orchestration
- **Phase 6**: EventStore, KafkaStreamService, formatters, demo controls, component logic
- **Phase 7**: End-to-end flows, webhook integration, consumer integration, delivery, error handling

---

## Production Worker (Phase 8)

The production worker connects to Series' Confluent Cloud Kafka to receive real iMessage events and process them through the swarm.

### Configuration

1. Copy `env.example` to `.env` and fill in your Series credentials:

```bash
cp env.example .env
```

2. Required environment variables:

```bash
# Series API
SERIES_API_KEY=your_api_key
SERIES_SENDER_PHONE=+1234567890

# Series Kafka (Confluent Cloud)
SERIES_KAFKA_BOOTSTRAP_SERVERS=pkc-xxxxx.region.gcp.confluent.cloud:9092
SERIES_KAFKA_TOPIC=team.team.your_topic_id
SERIES_KAFKA_CONSUMER_GROUP=team-cg-your_consumer_group_id
SERIES_KAFKA_CLIENT_ID=team-client-your_client_id

# Kafka SASL Authentication
KAFKA_SECURITY_PROTOCOL=SASL_SSL
KAFKA_SASL_MECHANISM=PLAIN
KAFKA_SASL_USERNAME=your_sasl_username
KAFKA_SASL_PASSWORD=your_sasl_password

# AI
OPENAI_API_KEY=your_openai_key
```

### Running the Worker

```bash
# Start the production worker
python -m src.worker
```

The worker will:
1. Connect to Series Kafka (Confluent Cloud)
2. Listen for `message.received` events
3. Detect intro requests using keyword matching + AI fallback
4. Process through the Swarm Engine (Value, Vibes, Safety, Broker agents)
5. Create group chats via Series API when intros are approved

### Testing with Real iMessages

1. Send an iMessage to your assigned sender number (e.g., +16463769330)
2. Include an intro request like: "Can you introduce me to Alice Chen?"
3. Watch the worker logs for processing
4. If approved, you'll receive a group chat with the introduction

---

## Swarm Council UI

The Swarm Council is a Streamlit dashboard for visualizing the AI agent swarm in action.

### Running the UI

```bash
# From the swarm-backend directory
streamlit run ui/swarm_council/app.py --server.port 8501
```

The dashboard will be available at `http://localhost:8501`

### Features

| Feature | Description |
|---------|-------------|
| **Event Stream** | Real-time display of intro requests, votes, decisions, and audits |
| **Statistics** | Approval rates, agent scores, and decision trends |
| **Agent Reasoning** | Visual breakdown of each agent's evaluation and scores |
| **Demo Controls** | Inject test events and simulate full agent flows |
| **Kafka Integration** | Background consumer for live event streaming |

### Demo Mode

The UI includes demo controls for testing without a live Kafka connection:

1. **Quick Actions**: One-click buttons to inject approved, denied, or random flows
2. **Profile Selection**: Choose from pre-defined test profiles
3. **Individual Events**: Inject specific event types (intro_request, vote, decision, audit)
4. **Batch Injection**: Generate multiple flows for stress testing

---

## Project Structure

```
swarm-backend/
├── config/
│   └── settings.py           # Pydantic settings with env support
├── src/
│   ├── adapters/
│   │   ├── series_adapter.py # Series iMessage API client
│   │   └── intro_detector.py # Keyword + Claude intro detection
│   ├── agents/               # CrewAI agents
│   │   ├── value_agent.py    # Value alignment evaluation
│   │   ├── vibes_agent.py    # Social compatibility assessment
│   │   ├── safety_timing_agent.py  # Safety and timing checks
│   │   └── broker_orchestrator.py  # Final decision maker
│   ├── api/
│   │   └── webhook_server.py # FastAPI webhook endpoints
│   ├── engine/               # Swarm orchestration
│   │   ├── swarm_engine.py   # Main SwarmEngine class
│   │   └── tasks.py          # Task definitions for agents
│   ├── events/
│   │   ├── kafka_producer.py # Event publishing with convenience functions
│   │   └── kafka_consumer.py # EventConsumer class with routing
│   ├── models/
│   │   └── events.py         # Event type models (IntroRequest, Decision, etc.)
│   └── store/                # Profile store
│       └── profile_store.py  # JSON-based profile persistence
├── tests/
│   ├── phase1/               # Infrastructure tests
│   ├── phase2/               # Adapter tests
│   ├── phase3/               # Event layer tests
│   ├── phase4/               # Profile store tests
│   ├── phase5/               # Swarm engine tests
│   ├── phase6/               # Swarm Council UI tests
│   └── phase7/               # Integration tests
├── ui/
│   └── swarm_council/        # Streamlit dashboard (Phase 6)
│       ├── app.py            # Main Streamlit application
│       ├── components/       # UI components
│       │   ├── event_stream.py     # Event list with filtering
│       │   ├── statistics.py       # Stats and charts
│       │   ├── agent_reasoning.py  # Agent score visualization
│       │   └── demo_controls.py    # Test event injection
│       ├── services/         # Background services
│       │   ├── kafka_stream.py     # Kafka consumer for UI
│       │   └── event_store.py      # In-memory event storage
│       └── utils/
│           └── formatters.py       # Display formatters
├── docker-compose.yml        # Local Kafka setup
├── requirements.txt
└── env.example
```

---

## API Reference

### Webhook Endpoint

**POST** `/webhooks/series`

Receives webhooks from Series iMessage API.

**Headers:**
- `X-Webhook-Signature`: HMAC-SHA256 signature (optional in dev mode)

**Supported Events:**
- `message.received` - Processes inbound messages for intro detection
- `reaction.added` - Handles reactions (future: opt-in confirmations)

### Health Check

**GET** `/health`

Returns service health status.

---

## Event System

### Event Types

| Event Type | Description |
|------------|-------------|
| `intro_request` | New intro request detected from webhook |
| `opt_in_reply` | Candidate's response to intro proposal |
| `vote` | Single agent's evaluation vote |
| `proposal` | Aggregated proposal with all agent votes |
| `decision` | Final decision from broker/orchestrator |
| `audit` | Audit trail event for demo UI |

### Using the Event Consumer

```python
from src.events import EventConsumer, create_swarm_consumer
from src.models import EventType

# Option 1: Register handlers manually
consumer = EventConsumer()
consumer.register_handler(EventType.INTRO_REQUEST, handle_intro)
consumer.register_handler(EventType.DECISION, handle_decision)
consumer.start()  # Blocking

# Option 2: Use factory with pre-configured handlers
consumer = create_swarm_consumer(
    intro_handler=handle_intro,
    decision_handler=handle_decision,
    audit_handler=handle_audit
)
consumer.start_async()  # Background thread
```

### Publishing Events

```python
from src.events import publish_decision, publish_audit, publish_vote

# Publish a decision
publish_decision(
    intro_request_id="req-123",
    requester_phone="+15551234567",
    candidate_phone="+15559876543",
    approved=True,
    reasoning={"value": "High alignment"},
    suggested_message="Alice, meet Bob!"
)

# Publish an audit event
publish_audit(
    intro_request_id="req-123",
    action="decision_made",
    actor="broker",
    final_decision=True
)
```

### Using the Swarm Engine

```python
from src.engine import SwarmEngine, process_intro

# Option 1: Create engine instance
engine = SwarmEngine()
result = await engine.process_intro_request({
    "requester_phone": "+15551234567",
    "candidate_phone": "+15559876543",
    "message_id": "msg-123",
    "chat_id": "chat-456",
    "context": "Would love to connect about AI products"
})

print(f"Approved: {result.approved}")
print(f"Message: {result.intro_message}")
print(f"Scores: {result.agent_scores}")

# Option 2: Use convenience function
result = await process_intro(event)

# Access individual agent results
if result.approved:
    print(f"Value Score: {result.agent_scores['value']}")
    print(f"Vibes Score: {result.agent_scores['vibes']}")
    print(f"Safety: {'Passed' if result.agent_scores['safety'] == 100 else 'Blocked'}")
```

---

## Configuration Options

### Kafka Configuration

| Variable | Default | Description |
|----------|---------|-------------|
| `KAFKA_BOOTSTRAP_SERVERS` | `localhost:9092` | Kafka broker addresses |
| `KAFKA_TOPIC` | `team-swarm` | Topic for intro events |
| `KAFKA_CONSUMER_GROUP` | `swarm-engine` | Consumer group ID |
| `KAFKA_SECURITY_PROTOCOL` | - | `SASL_SSL` for Confluent Cloud |
| `KAFKA_SASL_MECHANISM` | - | `PLAIN` for Confluent Cloud |
| `KAFKA_SASL_USERNAME` | - | API key for SASL auth |
| `KAFKA_SASL_PASSWORD` | - | API secret for SASL auth |

---

## License

MIT License - See LICENSE file for details.

