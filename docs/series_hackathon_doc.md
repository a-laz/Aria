# Series iMessage Service – Hackathon API

API endpoints tagged `hackathon` from `openapi.go`. All routes require `Authorization: Bearer <API_KEY>` unless noted. Paths are relative to the service base URL.

---

## Chats

### List chats

```
GET /api/chats
```

**Query params:**

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `phone_number` | string | optional | Filter by participant phone (E.164) |
| `page` | int | 1 | Page number (min 1) |
| `per_page` | int | 25 | Results per page (max 100) |

**Response:** `200 OK` with paginated chat list.

---

### Create chat

```
POST /api/chats
```

**Body** (`application/json`, required):

| Field | Type | Description |
|-------|------|-------------|
| `send_from` | string | Phone to send from (E.164) |
| `chat.phone_numbers` | string[] | Recipients in E.164 (required, min 1) |
| `chat.display_name` | string \| null | Optional group name |
| `message.text` | string | Message text (required, cannot be empty/whitespace) |

**Response:** `201 Created` (or `200`) with created chat/message.

**Examples:**

Single recipient:
```json
{
  "send_from": "+13175269229",
  "chat": { "phone_numbers": ["+13343284472"] },
  "message": { "text": "Hello!" }
}
```

Group:
```json
{
  "send_from": "+13175269229",
  "chat": {
    "display_name": "Product Team",
    "phone_numbers": ["+13343284472", "+13344713465"]
  },
  "message": { "text": "Standup in 5 mins" }
}
```

---

### Recommended Send Flow

1. **Create chat** (and initial message) with `POST /api/chats`. This returns `id` for the chat.
2. **Send additional messages** using that `chat_id` with `POST /api/chats/{chat_id}/chat_messages`.
3. **Add reactions** on messages with `POST /api/chat_messages/{id}/reactions`.

---

### Get chat

```
GET /api/chats/{id}
```

**Path params:**

| Parameter | Type | Description |
|-----------|------|-------------|
| `id` | integer | Chat ID |

**Response:** `200 OK` with chat details.

---

### Find chat

```
GET /api/chats/find
```

**Query params:**

| Parameter | Type | Description |
|-----------|------|-------------|
| `phone_number` | string | Primary phone (optional) |
| `phone_numbers[]` | string[] | Additional phones to match (optional) |

**Response:** `200 OK` with matching chat info.

---

### Start typing indicator

```
POST /api/chats/{id}/start_typing
```

**Path params:**

| Parameter | Type | Description |
|-----------|------|-------------|
| `id` | integer | Chat ID |

**Response:** `200 OK`

---

### Stop typing indicator

```
DELETE /api/chats/{id}/stop_typing
```

**Path params:**

| Parameter | Type | Description |
|-----------|------|-------------|
| `id` | integer | Chat ID |

**Response:** `200 OK`

---

### Mark chat as read

```
PUT /api/chats/{id}/mark_as_read
```

**Path params:**

| Parameter | Type | Description |
|-----------|------|-------------|
| `id` | integer | Chat ID |

**Response:** `204 No Content` (success) or `422` if failed.

---

## Chat Messages

### List chat messages

```
GET /api/chats/{chat_id}/chat_messages
```

**Path params:**

| Parameter | Type | Description |
|-----------|------|-------------|
| `chat_id` | integer | Chat ID |

**Response:** `200 OK` with messages.

---

### Create chat message

```
POST /api/chats/{chat_id}/chat_messages
```

**Path params:**

| Parameter | Type | Description |
|-----------|------|-------------|
| `chat_id` | integer | Chat ID |

**Body** (`application/json`, required):

| Field | Type | Description |
|-------|------|-------------|
| `message.text` | string | Message text (required) |
| `message.attachments` | array | Optional attachments |
| `message.attachments[].filename` | string | File name |
| `message.attachments[].mime_type` | string | MIME type |
| `message.attachments[].data_base64` | string | Base64 file data (no data URI prefix) |

**Response:** `201 Created` (or `200`) with created message.

---

### Get chat message

```
GET /api/chats/{chat_id}/chat_messages/{message_id}
```

**Path params:**

| Parameter | Type | Description |
|-----------|------|-------------|
| `chat_id` | integer | Chat ID |
| `message_id` | integer | Message ID |

**Response:** `200 OK` with message.

---

### Delete chat message

```
DELETE /api/chats/{chat_id}/chat_messages/{message_id}
```

**Path params:**

| Parameter | Type | Description |
|-----------|------|-------------|
| `chat_id` | integer | Chat ID |
| `message_id` | integer | Message ID |

**Response:** `200 OK` on delete.

---

### Edit chat message

```
POST /api/chats/{chat_id}/chat_messages/{message_id}/edit
```

**Path params:**

| Parameter | Type | Description |
|-----------|------|-------------|
| `chat_id` | integer | Chat ID |
| `message_id` | integer | Message ID |

**Body** (`application/json`, required):

| Field | Type | Description |
|-------|------|-------------|
| `text` | string | New message text |

**Response:** `200 OK` after edit (allowed within 15 minutes of creation).

---

## Message Reactions

### React to message

```
POST /api/chat_messages/{id}/reactions
```

**Path params:**

| Parameter | Type | Description |
|-----------|------|-------------|
| `id` | integer | Message ID |

**Body** (`application/json`, required):

| Field | Type | Values |
|-------|------|--------|
| `operation` | string | `add` \| `remove` |
| `type` | string | `love` \| `like` \| `dislike` \| `laugh` \| `emphasize` \| `question` |

**Response:** `201 Created` (or `200`) with reaction result.

---

### Get reaction

```
GET /api/chat_message_reactions/{id}
```

**Path params:**

| Parameter | Type | Description |
|-----------|------|-------------|
| `id` | integer | Reaction ID |

**Response:** `200 OK` with reaction details.

---

## Kafka Events (Per Team Topic)

Use Kafka IO to observe your team's topic for real-time events.

### Incoming message (`message.received`)

```json
{
  "api_version": "v2",
  "created_at": "2025-12-05T14:42:06-06:00",
  "data": {
    "attachments": [],
    "chat_handles": [
      { "display_name": "You", "identifier": "+16463458837", "is_me": true },
      { "display_name": "+1 (917) 625-6109", "identifier": "+19176256109", "is_me": false }
    ],
    "chat_id": "1698665",
    "from_phone": "+19176256109",
    "id": "53077912",
    "is_read": false,
    "reaction_id": null,
    "sent_at": "2025-12-05 14:42:05 -0600",
    "service": "iMessage",
    "text": "Fianko just posted."
  },
  "event_id": "a9fd569f-59a4-4f0e-ab35-ac6acf92eb0b",
  "event_type": "message.received"
}
```

---

### Typing indicator received (`typing_indicator.received`)

```json
{
  "api_version": "v2",
  "created_at": "2025-12-05T14:41:50-06:00",
  "data": {
    "chat_handles": [
      { "display_name": "You", "identifier": "+16463458837", "is_me": true },
      { "display_name": "+1 (917) 625-6109", "identifier": "+19176256109", "is_me": false }
    ],
    "chat_id": "1698665",
    "display": true,
    "timestamp": "2025-12-05T14:41:50-06:00"
  },
  "event_id": "f1800df2-004f-4faf-bee8-0e3b1b1d202f",
  "event_type": "typing_indicator.received"
}
```

---

### Typing indicator stopped (`typing_indicator.removed`)

```json
{
  "api_version": "v2",
  "created_at": "2025-12-05T14:42:05-06:00",
  "data": {
    "chat_handles": [
      { "display_name": "You", "identifier": "+16463458837", "is_me": true },
      { "display_name": "+1 (917) 625-6109", "identifier": "+19176256109", "is_me": false }
    ],
    "chat_id": "1698665",
    "display": false,
    "timestamp": "2025-12-05T14:42:05-06:00"
  },
  "event_id": "7dc7fdf2-ac08-4feb-b88a-1f3d381dd35f",
  "event_type": "typing_indicator.removed"
}
```

---

## iMessage Availability

### Check availability

```
POST /api/i_message_availability/check
```

**Body** (`application/json`, required):

| Field | Type | Description |
|-------|------|-------------|
| `phone_number` | string | Number to check |

**Response:** `200 OK` with availability info.