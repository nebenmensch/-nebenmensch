import hmac
import logging
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI, Header, HTTPException, Request

from app.config import settings


logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("nebenmensch")


async def register_telegram_webhook():
    token = settings.telegram_bot_token
    secret = settings.telegram_webhook_secret
    base_url = (settings.public_base_url or "").rstrip("/")

    # Диагностика: показываем только наличие настроек.
    logger.info(
        "Telegram config check: token=%s, secret=%s, base_url=%s",
        bool(token),
        bool(secret),
        bool(base_url),
    )

    if not token or not secret or not base_url:
        logger.error(
            "Telegram webhook not registered: configuration is incomplete."
        )
        return

    webhook_url = f"{base_url}/webhooks/telegram"
    api_url = f"https://api.telegram.org/bot{token}/setWebhook"

    payload = {
        "url": webhook_url,
        "secret_token": secret,
        "allowed_updates": ["message", "edited_message"],
    }

    try:
        async with httpx.AsyncClient(timeout=20) as client:
            response = await client.post(api_url, json=payload)
            response.raise_for_status()
            result = response.json()

        if result.get("ok"):
            logger.info("Telegram webhook registered successfully.")
        else:
            logger.error(
                "Telegram webhook registration failed: %s",
                result.get("description", "Unknown Telegram API error"),
            )

    except Exception:
        logger.exception("Could not register Telegram webhook.")


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Nebenmensch is starting.")
    await register_telegram_webhook()
    yield
    logger.info("Nebenmensch is shutting down.")


app = FastAPI(
    title="Nebenmensch API",
    version="0.1.0",
    lifespan=lifespan,
)


@app.get("/health")
async def health():
    return {
        "status": "ok",
        "service": "nebenmensch-api",
    }


async def telegram_send_message(chat_id: int, text: str):
    token = settings.telegram_bot_token

    if not token:
        raise RuntimeError("Telegram bot is not configured")

    api_url = f"https://api.telegram.org/bot{token}/sendMessage"

    async with httpx.AsyncClient(timeout=15) as client:
        response = await client.post(
            api_url,
            json={
                "chat_id": chat_id,
                "text": text,
            },
        )
        response.raise_for_status()


@app.post("/webhooks/telegram")
async def telegram_webhook(
    request: Request,
    x_telegram_bot_api_secret_token: str | None = Header(default=None),
):
    expected = settings.telegram_webhook_secret

    if not expected:
        raise HTTPException(
            status_code=503,
            detail="Webhook secret is not configured",
        )

    if not x_telegram_bot_api_secret_token or not hmac.compare_digest(
        x_telegram_bot_api_secret_token,
        expected,
    ):
        raise HTTPException(
            status_code=401,
            detail="Invalid webhook secret",
        )

    update = await request.json()

    message = update.get("message") or update.get("edited_message")

    if not message:
        return {"ok": True}

    chat = message.get("chat") or {}
    chat_id = chat.get("id")
    message_text = (message.get("text") or "").strip()

    if not chat_id or not message_text:
        return {"ok": True}

    if message_text.startswith("/start"):
        reply = (
            "Nebenmensch is online. This is the first test build. "
            "I can respond to basic commands; integrations are not configured yet."
        )
    elif message_text.startswith("/help"):
        reply = "Available commands: /start, /help"
    else:
        reply = (
            "Message received. The conversational layer is not connected yet."
        )

    await telegram_send_message(chat_id, reply)

    return {"ok": True}


@app.get("/integrations/tiktok/status")
async def tiktok_status():
    configured = bool(
        settings.tiktok_client_key
        and settings.tiktok_client_secret
    )

    return {
        "provider": "tiktok",
        "credentials_configured": configured,
        "status": (
            "not_connected"
            if not configured
            else "credentials_present"
        ),
        "note": (
            "OAuth and publishing are intentionally not enabled "
            "in this starter."
        ),
    }
