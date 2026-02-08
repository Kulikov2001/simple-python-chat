# Python Chat Backend

FastAPI backend for a chat service with JWT auth, WebSocket messaging, file uploads, and web push notifications.

## Features
- Attachment sharing
- Voice messaging
- WebSocket chat

## Project Structure

- `app/`
- `app/core/` - configuration and environment loading
- `app/services/` - reusable domain services (chat manager, chat creation)
- `app/auth.py` - JWT auth helpers
- `app/main.py` - API entrypoint and routes
- `app/database.py` - SQLAlchemy tables and database connection
- `reqs.txt` - dependencies

## Requirements

- Python 3.10+
- Postgres database
- `ffmpeg` installed (required by `pydub` for audio conversion)

## Setup

1. Create virtualenv and install deps:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r reqs.txt
```

2. Create `.env` from the example and fill in values:

```bash
cp .env.example .env
```

Required:
- `DATABASE_URL`
- `SECRET_KEY`

Optional (only for push notifications):
- `VAPID_PRIVATE_KEY`
- `VAPID_SUBJECT`

3. Run the API:

```bash
uvicorn app.main:app --reload
```

## Environment Variables

- `DATABASE_URL`: Async SQLAlchemy URL, for example:
  `postgresql+asyncpg://user:password@localhost:5432/chat_db`
- `SECRET_KEY`: JWT signing key
- `JWT_ALGORITHM`: default `HS256`
- `ACCESS_TOKEN_EXPIRE_MINUTES`: default `30`
- `VAPID_PRIVATE_KEY`: Web Push VAPID key (optional)
- `VAPID_SUBJECT`: Web Push subject, usually `mailto:...` (optional)
- `UPLOAD_DIR`: default `uploads`
- `VOICE_UPLOAD_DIR`: default `uploads/voice`

## Notes

- Push notifications require valid VAPID keys; the `/send_notification` endpoint will return `500` if they are not configured.
- Uploaded files are stored on disk in `UPLOAD_DIR` and `VOICE_UPLOAD_DIR`.
