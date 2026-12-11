import hmac
from fastapi import FastAPI, Header, HTTPException, Request
import httpx
from app.config import settings

app = FastAPI(title="Nebenmensch API", version="0.1.0")


@app.get("/health")
async def health():
    return {"status": "ok", "service": "nebenmensch-api"}


async def telegram_send_message(chat_id: int, text: str) -> None:
    if not settings.telegram_bot_token:
        raise RuntimeError("Telegram bot is not configured")
    url = f"https://api.telegram.org/bot{settings.telegram_bot_token}/sendMessage"
    async with httpx.AsyncClient(timeout=15) as client:
        response = await client.post(url, json={"chat_id": chat_id, "text": text})
        response.raise_for_status()


@app.post("/webhooks/telegram")
async def telegram_webhook(
    request: Request,
    x_telegram_bot_api_secret_token: str | None = Header(default=None),
):
    expected = settings.telegram_webhook_secret
    if not expected:
        raise HTTPException(status_code=503, detail="Webhook secret is not configured")
    if not x_telegram_bot_api_secret_token or not hmac.compare_digest(
        x_telegram_bot_api_secret_token, expected
    ):
        raise HTTPException(status_code=401, detail="Invalid webhook secret")

    update = await request.json()
    message = update.get("message") or update.get("edited_message")
    if not message:
        return {"ok": True}

    chat = message.get("chat") or {}
    chat_id = chat.get("id")
    text = (message.get("text") or "").strip()

    if not chat_id or not text:
        return {"ok": True}

    if text.startswith("/start"):
        reply = (
            "Nebenmensch is online. This is the first test build. "
            "I can respond to basic commands; integrations are not configured yet."
        )
    elif text.startswith("/help"):
        reply = "Available commands: /start, /help"
    else:
        reply = "Message received. The conversational layer is not connected yet."

    await telegram_send_message(chat_id, reply)
    return {"ok": True}


@app.get("/integrations/tiktok/status")
async def tiktok_status():
    configured = bool(settings.tiktok_client_key and settings.tiktok_client_secret)
    return {
        "provider": "tiktok",
        "credentials_configured": configured,
        "status": "not_connected" if not configured else "credentials_present",
        "note": "OAuth and publishing are intentionally not enabled in this starter.",
    }
