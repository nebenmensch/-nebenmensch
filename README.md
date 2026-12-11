# Nebenmensch — starter backend

A small, security-conscious starting point for connecting a Telegram bot and (later) TikTok's official APIs.

## What this starter does
- Provides a FastAPI backend with a health endpoint.
- Accepts Telegram webhook updates after you configure a bot token and webhook secret.
- Replies to basic `/start` and `/help` commands using the Telegram Bot API.
- Includes clearly marked placeholders for TikTok OAuth/content-posting integration.

## What it does not do yet
- It does not connect to any account until you configure credentials and deploy it.
- TikTok publishing is not implemented: TikTok requires an approved app, OAuth scopes, and compliance with its current Content Posting API requirements.
- It does not read private Telegram chats or act as a general account-control tool. A Telegram bot can only interact within Telegram's bot permissions and API limits.

## Local setup
1. Install Python 3.11+.
2. Copy `.env.example` to `.env` and fill in the values locally. Never commit `.env`.
3. Install dependencies: `pip install -r requirements.txt`
4. Run: `uvicorn app.main:app --reload --host 127.0.0.1 --port 8000`
5. Open `http://127.0.0.1:8000/health`.

For Telegram webhooks, deploy behind HTTPS, then set the webhook using Telegram's official Bot API. Use the same `TELEGRAM_WEBHOOK_SECRET` in the webhook URL/header configuration.

## Environment variables
- `TELEGRAM_BOT_TOKEN`: keep private; never paste it into chat.
- `TELEGRAM_WEBHOOK_SECRET`: a random secret string used to validate webhook requests.
- `PUBLIC_BASE_URL`: HTTPS base URL of the deployed service.
- `TIKTOK_CLIENT_KEY` / `TIKTOK_CLIENT_SECRET`: leave empty until an official TikTok developer app is approved.
- `APP_ENV`: `development` or `production`.

## Next implementation steps
1. Choose a hosting provider and deploy this service with HTTPS.
2. Create the Telegram bot with BotFather and enter its token directly into the hosting provider's secret manager.
3. Register the webhook.
4. Register a TikTok developer app and request only the scopes needed for the features you actually want.
5. Implement OAuth with state validation, secure token storage, and the approved TikTok API endpoints.

## Safety and account control
Use least-privilege permissions. Ask for explicit confirmation before publishing, sending messages to other people, deleting content, or changing account settings. Do not share passwords, login codes, bot tokens, or API secrets in chat.
