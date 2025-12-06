# ARIA AI Engine Frontend

React frontend application for the ARIA AI Engine collaboration challenge system. This frontend allows users to participate in real-time collaboration challenges, interact with AI participants, and receive chemistry judgments.

## Setup

1. Install dependencies:
```bash
npm install
```

2. Start development server:
```bash
npm run dev
```

The app will be available at `http://localhost:5173`

## Mobile Testing with Ngrok

To test on mobile devices, expose the frontend via ngrok:

```bash
ngrok http 5173
# Note the ngrok URL (e.g., https://add.ngrok.app)
```

**Important:** The frontend automatically detects when accessed via ngrok and will use the backend ngrok URL (`https://hi.ngrok.app`) for API calls. Make sure your backend is also exposed via ngrok on port 8000.

### Configuration

The frontend automatically configures API URLs:
- **Local development**: Uses relative URLs that go through Vite proxy to `localhost:8000`
- **Ngrok access**: Automatically uses `https://hi.ngrok.app` when hostname contains "ngrok"
- **Custom**: Set `VITE_API_BASE_URL` in `.env` to override

## Backend Requirements

Make sure the backend API server is running:

**Local Development:**
- Backend at `http://localhost:8000`
- CORS enabled for `http://localhost:5173`

**Ngrok/Mobile Testing:**
- Backend exposed via ngrok (e.g., `https://hi.ngrok.app`)
- Frontend exposed via ngrok (e.g., `https://add.ngrok.app`)
- CORS configured for both ngrok domains

The backend must have:
- FastAPI server running with ARIA endpoints mounted
- `OPENAI_API_KEY` configured in environment
- CORS enabled for frontend domains (localhost and ngrok URLs)

## Features

- **Collaboration Challenges**: Real-time collaboration challenges with AI participants
- **Timer & Progress**: Visual timer with progress indicator
- **AI Mode**: One participant can be controlled by AI for testing
- **Chemistry Judging**: Evaluate conversation quality and collaboration
- **Mobile Responsive**: Optimized for mobile devices with touch-friendly UI
- **Contact Sharing**: Send matched participant's contact info via iMessage

## Challenge Flow

1. User receives challenge link via iMessage
2. Opens link on mobile device (via ngrok URL)
3. Challenge loads with timer and instructions
4. User collaborates with AI participant (or another human)
5. Messages are exchanged in real-time
6. User can finish and judge chemistry
7. Results show chemistry scores and feedback
8. User can request contact info for matched participant

## Development

The frontend uses:
- React with hooks
- Vite for fast development
- CSS with mobile-responsive design
- Automatic API URL detection for ngrok/localhost

