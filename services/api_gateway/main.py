import asyncio
from contextlib import asynccontextmanager
from typing import AsyncGenerator, Awaitable, Callable, Any

from aiogram import Bot, Dispatcher, types
from fastapi import FastAPI, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession

from ..telegram_bot.bot import bot, dp, setup_bot
from ..data_ingestion.scheduler import setup_scheduler_jobs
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

    # Setup database
    async with engine.begin() as conn:
        # Use this to create tables if not using Alembic for the first time
        # await conn.run_sync(Base.metadata.create_all)
        print("Database connection established.")

    # Setup Telegram bot and its handlers
    await setup_bot()

    # Setup and start the scheduler
    scheduler = setup_scheduler_jobs()
    scheduler.start()

    # Register webhook
    webhook_url = f"https://your-public-domain.com/webhook/{bot.token}" # Replace with your actual domain
    await bot.set_webhook(webhook_url)
    print(f"Webhook set to {webhook_url}")

    yield # Application is now running

    print("Application shutting down...")
    # Stop scheduler
    scheduler.shutdown()
    # Remove webhook
    await bot.delete_webhook()
    print("Webhook removed.")
    # Dispose database engine
    await engine.dispose()
    print("Database connection closed.")


# --- FastAPI Application ---

app = FastAPI(lifespan=lifespan)

# Add the DB session middleware to the dispatcher
dp.update.middleware(DBSessionMiddleware(session_provider=get_db_session))


@app.post("/webhook/{token}")
async def bot_webhook(request: Request, token: str):
    """
    Endpoint to receive updates from Telegram.
    """
    if token != bot.token:
        return Response(status_code=401)

    update = types.Update.model_validate_json(await request.body(), context={"bot": bot})
    await dp.feed_update(bot, update)
    return Response(status_code=200)


@app.get("/")
def read_root():
    """
    Root endpoint for health checks.
    """
    return {"status": "ok", "project": "Crypto Whale Trading Bot"}


# Note: The `uvicorn` command in the `docker-compose.yml` file will run this app.
# The webhook URL needs to be publicly accessible. For local development,
# a tool like `ngrok` is required to expose the local server to the internet.
# For production, this will be the public domain of the server.