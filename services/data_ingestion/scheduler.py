from apscheduler.schedulers.asyncio import AsyncIOScheduler
from db.session import AsyncSessionLocal
from . import tasks

# Create a scheduler instance
scheduler = AsyncIOScheduler(timezone="UTC")

async def run_discover_new_pairs_job():
    """Job wrapper to handle DB session for the task."""
    async with AsyncSessionLocal() as session:
        print("Scheduler: Running job 'discover_new_pairs'...")
        await tasks.discover_new_pairs(session, chain='solana')
        print("Scheduler: Job 'discover_new_pairs' finished.")

async def run_fetch_crypto_news_job():
    """Job wrapper to handle DB session for the task."""
    async with AsyncSessionLocal() as session:
        print("Scheduler: Running job 'fetch_crypto_news'...")
        await tasks.fetch_crypto_news(session)
        print("Scheduler: Job 'fetch_crypto_news' finished.")

def setup_scheduler_jobs():
    """
    Adds all data ingestion jobs to the scheduler.
    The intervals are set to be relatively long for demonstration purposes.
    In a production environment, these would be tuned based on API rate limits and data freshness needs.
    """
    # Add job to discover new tokens every 60 minutes
    scheduler.add_job(
        run_discover_new_pairs_job,
        'interval',
        minutes=60,
        id='discover_new_pairs_job',
        replace_existing=True
    )

    # Add job to fetch news every 15 minutes
    scheduler.add_job(
        run_fetch_crypto_news_job,
        'interval',
        minutes=15,
        id='fetch_crypto_news_job',
        replace_existing=True
    )

    print("Scheduler jobs have been configured.")
    return scheduler

# The scheduler will be started and stopped from the main application entry point (e.g., FastAPI startup/shutdown events).