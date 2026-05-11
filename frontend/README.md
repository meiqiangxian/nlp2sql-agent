# Frontend (Standalone)

This folder contains a minimal chat frontend separated from backend code.

## Run

1. Ensure backend is running (default: `http://127.0.0.1:8001`).
2. Open `index.html` directly in browser, or serve this folder with any static server.

Example using Python:

```bash
cd frontend
python -m http.server 5173
```

Then open: `http://127.0.0.1:5173`

## Features

- Create/reuse session (`POST /v1/sessions`)
- Send user message (`POST /v1/chat/messages`)
- Receive SSE streaming answer (`GET /v1/chat/stream`)
