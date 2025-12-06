# Demo Flow Guide

This guide explains how to run a reliable demo flow for video recordings that works independently of the Kafka/match worker system.

## Quick Start

```bash
# 1. Start the backend server
cd swarm-backend
uvicorn src.api.webhook_server:app --reload

# 2. In another terminal, start the frontend (with ngrok)
cd aria-frontend
npm run dev
# Then start ngrok: ngrok http 5173

# 3. Run the demo script
cd swarm-backend
python tests/demo_flow.py --phone +13477919004 --ngrok-url https://add.ngrok.app
```

## What You Need for Demo Video

### Prerequisites

1. **Backend Server Running**
   ```bash
   cd swarm-backend
   uvicorn src.api.webhook_server:app --reload
   ```
   - Must be running on `http://localhost:8000`
   - Should show "Application startup complete"

2. **Frontend Running with Ngrok**
   ```bash
   cd aria-frontend
   npm run dev
   ```
   - Frontend on `http://localhost:5173`
   - Ngrok tunnel: `ngrok http 5173`
   - Note your ngrok URL (e.g., `https://add.ngrok.app`)

3. **Environment Variables** (optional, can use command-line args)
   ```bash
   export NGROK_URL=https://add.ngrok.app
   export DEMO_PHONE=+13477919004
   export BACKEND_URL=http://localhost:8000
   ```

### Running the Demo

**Basic usage:**
```bash
python tests/demo_flow.py --phone +13477919004 --ngrok-url https://add.ngrok.app
```

**With all options:**
```bash
python tests/demo_flow.py \
  --phone +13477919004 \
  --ngrok-url https://add.ngrok.app \
  --backend-url http://localhost:8000 \
  --skip-match-message  # Skip the initial "Found a match" message
```

**Using environment variables:**
```bash
export NGROK_URL=https://add.ngrok.app
export DEMO_PHONE=+13477919004
python tests/demo_flow.py
```

## What the Demo Does

1. **Creates a Challenge Session**
   - Uses demo profiles (Alex Lazarev + Alice Chen)
   - Generates a collaboration challenge via OpenAI
   - Creates a session with a unique ID

2. **Sends iMessage**
   - Finds or creates an iMessage chat with your phone
   - Sends: "Found a match! Alice Chen - Product manager..."
   - Sends: "Would you like to start a collaboration challenge? Reply YES to begin."
   - Waits 2 seconds
   - Sends: "Great! Here's your collaboration challenge: [link]"

3. **Provides Challenge Link**
   - Link format: `https://add.ngrok.app/challenge/[session-id]`
   - Clickable link in iMessage
   - Opens the challenge in browser

## Demo Video Script

### Scene 1: Setup (5 seconds)
- Show terminal with backend running
- Show terminal with frontend running
- Show ngrok URL

### Scene 2: Run Demo Script (10 seconds)
- Run: `python tests/demo_flow.py --phone +13477919004 --ngrok-url https://add.ngrok.app`
- Show script output (creating session, sending message)

### Scene 3: iMessage Conversation (15 seconds)
- Show phone screen with iMessage
- Show "Found a match!" message
- Show "Would you like to start..." message
- Show "Great! Here's your collaboration challenge:" with link

### Scene 4: Challenge Link (20 seconds)
- Click the challenge link
- Show challenge loading in browser
- Show challenge card with title, emoji, prompt
- Show timer counting down
- Show chat interface

### Scene 5: Complete Challenge (30 seconds)
- Type a response in the chat
- Show AI generating a response
- Show chemistry being judged
- Show "Connection Unlocked" button
- Click button to send contact info

### Scene 6: Contact Info (10 seconds)
- Show iMessage with contact info received
- Show Alice Chen's phone number, bio, etc.

**Total: ~90 seconds**

## Troubleshooting

### "Failed to create challenge session"
- Check backend is running on `localhost:8000`
- Check `OPENAI_API_KEY` is set in `.env`
- Check backend logs for errors

### "Could not find or create chat"
- Check `SERIES_API_KEY` is set in `.env`
- Check Series API is accessible
- Verify phone number format: `+1234567890`

### "Challenge link doesn't work"
- Check ngrok is running: `ngrok http 5173`
- Verify ngrok URL matches the one in the script
- Check frontend is running on port 5173
- Check backend CORS allows ngrok domain

### "Session not found" when clicking link
- Backend may have reloaded and lost session
- The demo script creates the session, but backend needs to reload it
- Check backend logs - it should auto-reload from JSON file
- If still failing, restart backend after running demo script

## Demo vs Production Flow

| Feature | Demo Flow | Production Flow |
|---------|-----------|-----------------|
| **Trigger** | Run script manually | User sends iMessage |
| **Match Finding** | Hardcoded demo profiles | ProfileStore search |
| **Challenge Generation** | Direct API call | Via match worker |
| **Message Sending** | Direct SeriesAdapter call | Via match worker + Kafka |
| **Reliability** | ✅ Always works | Depends on Kafka/workers |
| **Use Case** | Video demos, testing | Real user interactions |

## Tips for Smooth Demo

1. **Test First**: Run the demo script once before recording to ensure everything works
2. **Have Phone Ready**: Keep your phone unlocked and iMessage open
3. **Check Ngrok**: Make sure ngrok is running and URL is correct
4. **Backend Logs**: Keep backend terminal visible to show it's working
5. **Frontend Ready**: Have browser ready to show challenge loading
6. **Practice**: Run through the flow 2-3 times before recording

## Output Example

```
============================================================
DEMO FLOW - Standalone Challenge Generation
============================================================
Phone: +13477919004
Ngrok URL: https://add.ngrok.app
Backend URL: http://localhost:8000
============================================================

📝 Step 1: Creating challenge session...
Creating challenge session via http://localhost:8000/api/aria/create-challenge-session
  Requester: +13477919004
  Matched Profile: Alice Chen
✅ Created challenge session: abc123-def456-ghi789
   Frontend URL: https://add.ngrok.app/challenge/abc123-def456-ghi789

📱 Step 2: Sending challenge link via iMessage...
Sending challenge link to +13477919004 via iMessage...
Found existing chat: 1703100
✅ Sent match notification to +13477919004
✅ Sent challenge link to +13477919004
   Challenge URL: https://add.ngrok.app/challenge/abc123-def456-ghi789

============================================================
✅ DEMO FLOW COMPLETE
============================================================
Session ID: abc123-def456-ghi789
Challenge URL: https://add.ngrok.app/challenge/abc123-def456-ghi789
Challenge Title: AI Onboarding Platform
Sent to: +13477919004
============================================================

📹 For your demo video:
   1. Show the iMessage conversation on your phone
   2. Click the challenge link: https://add.ngrok.app/challenge/abc123-def456-ghi789
   3. The challenge will load in the browser
   4. Complete the challenge to show the full flow
============================================================
```

