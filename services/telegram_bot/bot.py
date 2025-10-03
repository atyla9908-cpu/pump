import os
from aiogram import Bot, Dispatcher, Router
from aiogram.enums import ParseMode
from dotenv import load_dotenv

load_dotenv()

# --- Bot and Dispatcher Initialization ---
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
if not TELEGRAM_BOT_TOKEN:
    raise ValueError("TELEGRAM_BOT_TOKEN environment variable not set!")

# The main router that will aggregate all other routers (from handlers)
root_router = Router()

bot = Bot(token=TELEGRAM_BOT_TOKEN, parse_mode=ParseMode.HTML)
dp = Dispatcher()


async def setup_bot():
    """
    Imports and registers all command and message handlers.
    """
    # Import handlers here to register them
    from .handlers import start, signals # Add other handlers here as they are created

    root_router.include_router(start.router)
    root_router.include_router(signals.router)
    # ... include other routers

    # Register the root router in the dispatcher
    dp.include_router(root_router)

    print("Telegram bot handlers have been set up.")
    return bot, dp