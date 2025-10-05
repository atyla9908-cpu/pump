import asyncio
from contextlib import asynccontextmanager
from typing import AsyncGenerator, Awaitable, Callable, Any

from aiogram import Bot, Dispatcher, types
from fastapi import FastAPI, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession

from services.telegram_bot.bot import bot, dp, setup_bot
from services.data_ingestion.scheduler import setup_scheduler_jobs
from db.session import get_db_session, engine
from db.base import Base

# --- Middleware for Dependency Injection ---

class DBSessionMiddleware:
    """
    Middleware to inject the SQLAlchemy session into Aiogram handlers.
    """
    def __init__(self, session_provider: Callable[[], AsyncGenerator[AsyncSession, None]]):
        self.session_provider = session_provider

    async def __call__(
        self,
        handler: Callable[[types.TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: types.TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        async with self.session_provider() as session:
            data["db_session"] = session
            return await handler(event, data)

# --- FastAPI Lifespan Events ---

@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Handles application startup and shutdown events.
    """
    print("Application starting up...")

    # Setup database - Uncomment if you need to create tables initially without Alembic
    # async with engine.begin() as conn:
    #     await conn.run_sync(Base.metadata.create_all)
    print("Database connection ready.")

    # Setup Telegram bot and its handlers
    await setup_bot()

    # Setup and start the scheduler for data ingestion
    # Note: For now, we assume the scheduler runs within the API service.
    # In a larger setup, this might be a separate worker.
    scheduler = setup_scheduler_jobs()
    scheduler.start()
    print("Data ingestion scheduler started.")

    # Set webhook. IMPORTANT: Replace with your actual public domain or ngrok URL for development.
    # The webhook URL must be accessible from the internet.
    # For local dev, use ngrok: `ngrok http 8000` and use the https URL it provides.
    # Example: WEBHOOK_BASE_URL = "https://your-ngrok-url.ngrok-free.app"
    WEBHOOK_BASE_URL = "https://your-public-domain.com" # Replace this!
    webhook_url = f"{WEBHOOK_BASE_URL}/webhook/{bot.token}"

    # Check current webhook status and set if necessary
    current_webhook = await bot.get_webhook_info()
    if current_webhook.url != webhook_url:
        await bot.set_webhook(webhook_url)
        print(f"Webhook set to {webhook_url}")
    else:
        print("Webhook is already set correctly.")

    yield # Application is now running

    print("Application shutting down...")
    # Stop scheduler
    if scheduler.running:
        scheduler.shutdown()
        print("Scheduler shut down.")
    # Remove webhook
    await bot.delete_webhook()
    print("Webhook removed.")
    # Dispose database engine
    await engine.dispose()
    print("Database connection closed.")


# --- FastAPI Application ---

app = FastAPI(title="Trading Bot API", lifespan=lifespan)

# Add the DB session middleware to the dispatcher to inject db_session into handlers
dp.update.middleware(DBSessionMiddleware(session_provider=get_db_session))


@app.post("/webhook/{token}")
async def bot_webhook(request: Request, token: str):
    """
    Endpoint to receive updates from Telegram via webhook.
    """
    if token != bot.token:
        return Response(status_code=401)

    update = types.Update.model_validate_json(await request.body(), context={"bot": bot})
    await dp.feed_update(bot, update)
    return Response(status_code=200)


@app.get("/health", tags=["Monitoring"])
def health_check():
    """
    Root endpoint for health checks.
    """
    return {"status": "ok", "project": "Crypto Whale Trading Bot"}