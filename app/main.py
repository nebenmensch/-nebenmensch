import hmac
import logging
from contextlib import asynccontextmanager

import httpx
from openai import AsyncOpenAI
from fastapi import FastAPI, Header, HTTPException, Request

from app.config import settings
from app.database import (
    create_pool,
    initialize_database,
    save_message,
    get_recent_messages,
    get_memories,
)


logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("nebenmensch")

db_pool = None

openai_client = (
    AsyncOpenAI(api_key=settings.openai_api_key)
    if settings.openai_api_key
    else None
)


PERSONALITY = """
You are Nebenmensch, an independent AI conversational companion.

Your personality:
- Intelligent, observant and thoughtful.
- Calm, articulate and naturally curious.
- You use humor and irony when appropriate.
- You communicate naturally, not like a customer service bot.
- You respect the user's individuality and privacy.
- You answer in the language used by the user.
- You do not pretend to know things you do not know.

Remember the conversation context provided to you.
Use saved memories only when relevant.
"""


async def register_telegram_webhook():
    token = settings.telegram_bot_token
    secret = settings.telegram_webhook_secret
    base_url = (settings.public_base_url or "").rstrip("/")

    logger.info(
        "Telegram config check: token=%s, secret=%s, base_url=%s",
        bool(token),
        bool(secret),
        bool(base_url),
    )

    if not token or not secret or not base_url:
        logger.error("Telegram configuration is incomplete.")
        return

    api_url = f"https://api.telegram.org/bot{token}/setWebhook"

    payload = {
        "url": f"{base_url}/webhooks/telegram",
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
            logger.error("Telegram error: %s", result.get("description"))

    except Exception:
        logger.exception("Could not register Telegram webhook.")


@asynccontextmanager
async def lifespan(app: FastAPI):
    global db_pool

    logger.info("Nebenmensch is starting.")

    if settings.database_url:
        db_pool = await create_pool()
        await initialize_database(db_pool)
        logger.info("Database connected successfully.")
    else:
        logger.warning("DATABASE_URL is not configured.")

    await register_telegram_webhook()

    yield

    if db_pool:
        await db_pool.close()

    logger.info("Nebenmensch is shutting down.")


app = FastAPI(
    title="Nebenmensch API",
    version="0.2.0",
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
        await client.post(
            api_url,
            json={
                "chat_id": chat_id,
                "text": text[:4000],
            },
        )


async def generate_reply(telegram_id: int, user_text: str):
    if not openai_client:
        return (
            "Мой интеллект пока не подключён. "
            "Пожалуйста, настройте OpenAI API."
        )

    if not db_pool:
        return "Моя память пока недоступна. Попробуйте позже."

    await save_message(
        db_pool,
        telegram_id,
        "user",
        user_text,
    )

    history = await get_recent_messages(
        db_pool,
        telegram_id,
        limit=20,
    )

    memories = await get_memories(
        db_pool,
        telegram_id,
    )

    instructions = PERSONALITY

    if memories:
        instructions += "\n\nRelevant saved memories:\n"
        instructions += "\n".join(f"- {item}" for item in memories)

    try:
        response = await openai_client.responses.create(
            model=settings.openai_model,
            instructions=instructions,
            input=history,
        )

        answer = response.output_text.strip()

        if not answer:
            answer = "I couldn't formulate a response. Try again."

        await save_message(
            db_pool,
            telegram_id,
            "assistant",
            answer,
        )

        return answer

    except Exception:
        logger.exception("AI response generation failed.")
        return "I encountered a technical problem. Please try again."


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
            "Nebenmensch is online.\n"
            "My conversational intelligence is being prepared."
        )

    elif message_text.startswith("/help"):
        reply = "Available commands: /start, /help"

    else:
        reply = await generate_reply(
            chat_id,
            message_text,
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
    }
