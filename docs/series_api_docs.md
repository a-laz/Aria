# iMessage Service API

**Version:** 1.0.0  
**Specification:** OAS 3.0  
**OpenAPI Definition:** `/openapi.json`

---

## Servers

| Server |
|--------|
| `/`    |

---

## Authentication

**Security Scheme:** `hackathon`

---

## Endpoints

### Reactions

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/api/chat_message_reactions/{id}` | Get reaction |
| `POST` | `/api/chat_messages/{id}/reactions` | React to message |

### Chats

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/api/chats` | List chats |
| `POST` | `/api/chats` | Create chat |
| `GET` | `/api/chats/{id}` | Get chat |
| `PUT` | `/api/chats/{id}/mark_as_read` | Mark chat as read |
| `POST` | `/api/chats/{id}/start_typing` | Start typing indicator |
| `DELETE` | `/api/chats/{id}/stop_typing` | Stop typing indicator |

### Chat Messages

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/api/chats/{chat_id}/chat_messages` | List chat messages |
| `POST` | `/api/chats/{chat_id}/chat_messages` | Create chat message |
| `GET` | `/api/chats/{chat_id}/chat_messages/{message_id}` | Get chat message |
| `DELETE` | `/api/chats/{chat_id}/chat_messages/{message_id}` | Delete chat message |
| `POST` | `/api/chats/{chat_id}/chat_messages/{message_id}/edit` | Edit chat message |

### iMessage Availability

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/api/i_message_availability/check` | Check iMessage availability |

---

## Schemas

### ChatMessageAttachment

| Field | Required | Description |
|-------|----------|-------------|
| `data_base64` | Yes | Base64 encoded attachment data |
| `filename` | Yes | Name of the file |
| `mime_type` | Yes | MIME type of the attachment |

### ChatMessagesCreateJSONPayload

| Field | Required | Description |
|-------|----------|-------------|
| `message` | Yes | Message object |

### ChatsCreatePayload

| Field | Required | Description |
|-------|----------|-------------|
| `chat` | Yes | Chat object |
| `message` | Yes | Message object |
| `send_from` | Yes | Sender identifier |

### ContactBody

| Field | Required | Description |
|-------|----------|-------------|
| `company` | No | Company name |
| `email` | No | Email address |
| `first_name` | Yes | First name |
| `last_name` | Yes | Last name |
| `location` | No | Location |
| `phone_number` | Yes | Phone number |
| `title` | No | Title |

### ContactsCreatePayload

| Field | Required | Description |
|-------|----------|-------------|
| `contact` | Yes | ContactBody object |

### ContactsUpdatePayload

| Field | Required | Description |
|-------|----------|-------------|
| `contact` | Yes | ContactBody object |

### IMessageAvailabilityCheckPayload

| Field | Required | Description |
|-------|----------|-------------|
| `phone_number` | Yes | Phone number to check |

### KafkaCredCreatePayload

| Field | Required | Description |
|-------|----------|-------------|
| `client_id` | Yes | Kafka client ID |
| `consumer_group_id` | Yes | Consumer group ID |
| `team_id` | No | Team ID |
| `topic_name` | Yes | Kafka topic name |

### KafkaCredentialResponse

| Field | Required | Description |
|-------|----------|-------------|
| `client_id` | No | Kafka client ID |
| `consumer_group_id` | No | Consumer group ID |
| `created_at` | No | Creation timestamp |
| `id` | No | Credential ID |
| `team_id` | No | Team ID |
| `topic_name` | No | Kafka topic name |
| `updated_at` | No | Last update timestamp |

### ParticipantCreatePayload

| Field | Required | Description |
|-------|----------|-------------|
| `email` | Yes | Email address |
| `fname` | Yes | First name |
| `lname` | Yes | Last name |
| `phone` | Yes | Phone number |

### ParticipantResponse

| Field | Required | Description |
|-------|----------|-------------|
| `created_at` | No | Creation timestamp |
| `email` | No | Email address |
| `fname` | No | First name |
| `id` | No | Participant ID |
| `lname` | No | Last name |
| `phone` | No | Phone number |
| `updated_at` | No | Last update timestamp |

### PublicTeamRegisterPayload

| Field | Required | Description |
|-------|----------|-------------|
| `participants` | No | List of participants |
| `team_name` | No | Team name |

### ReactionPayload

| Field | Required | Description |
|-------|----------|-------------|
| `operation` | Yes | Reaction operation |
| `type` | Yes | Reaction type |

### SenderCreatePayload

| Field | Required | Description |
|-------|----------|-------------|
| `phone` | Yes | Phone number |

### SenderResponse

| Field | Required | Description |
|-------|----------|-------------|
| `created_at` | No | Creation timestamp |
| `id` | No | Sender ID |
| `phone` | No | Phone number |
| `updated_at` | No | Last update timestamp |

### TeamCreatePayload

| Field | Required | Description |
|-------|----------|-------------|
| `assigned_sender_id` | No | Assigned sender ID |
| `creds_id` | No | Credentials ID |
| `team_name` | No | Team name |

### TeamResponse

| Field | Required | Description |
|-------|----------|-------------|
| `api_key` | No | API key |
| `assigned_sender_id` | No | Assigned sender ID |
| `created_at` | No | Creation timestamp |
| `creds_id` | No | Credentials ID |
| `id` | No | Team ID |
| `kafka_credential` | No | KafkaCredentialResponse object |
| `participants` | No | List of participants |
| `sender` | No | SenderResponse object |
| `team_name` | No | Team name |
| `updated_at` | No | Last update timestamp |

### TeamUpdatePayload

| Field | Required | Description |
|-------|----------|-------------|
| `assigned_sender_id` | No | Assigned sender ID |
| `creds_id` | No | Credentials ID |
| `team_name` | No | Team name |

### WebhookSubscriptionsCreatePayload

| Field | Required | Description |
|-------|----------|-------------|
| `active` | Yes | Whether subscription is active |
| `events` | Yes | List of events to subscribe to |
| `secret` | Yes | Webhook secret |
| `version` | Yes | API version |
| `webhook_url` | Yes | Webhook URL |

### WebhookSubscriptionsUpdatePayload

| Field | Required | Description |
|-------|----------|-------------|
| `active` | Yes | Whether subscription is active |
| `events` | Yes | List of events to subscribe to |
| `version` | Yes | API version |
| `webhook_url` | Yes | Webhook URL |