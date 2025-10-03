from aiogram import Router, types
from aiogram.filters import CommandStart
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.dialects.postgresql import insert

from db.models import User
from db.session import get_db_session # We'll need a way to inject this

# Create a new router for the /start command
router = Router()

WELCOME_MESSAGE = """\
👋 خوش آمدید!

من ربات تحلیلگر و سیگنال‌دهی نهنگ‌های کریپتو هستم. هدف من شناسایی فرصت‌های آموزشی در بازار بر اساس داده‌های آن‌چین، اخبار و تحلیل‌های دیگر است.

**⚠️ هشدار بسیار مهم:**
این ربات یک ابزار **آموزشی** است و محتوای آن به هیچ وجه نباید به عنوان مشاوره مالی یا سیگنال قطعی برای خرید و فروش تلقی شود. بازارهای مالی بسیار پرریسک هستند و مسئولیت تمام معاملات با خود شماست.

برای شروع، می‌توانید از دستورات زیر استفاده کنید:
/signals - مشاهده آخرین سیگنال‌های آموزشی
/whales - مشاهده برترین نهنگ‌های شناسایی‌شده (در حال توسعه)
/help - راهنما

همیشه با مدیریت ریسک معامله کنید!
"""

@router.message(CommandStart())
async def command_start_handler(message: types.Message, db_session: AsyncSession):
    """
    Handler for the /start command. Registers the user and sends a welcome message.
    """
    user = message.from_user
    if not user:
        return # Should not happen in a private chat

    # Upsert user into the database
    stmt = insert(User).values(
        tg_id=user.id,
        username=user.username,
        first_name=user.first_name,
        is_active=True,
    ).on_conflict_do_update(
        index_elements=['tg_id'],
        set_={
            'username': user.username,
            'first_name': user.first_name,
            'is_active': True,
            'updated_at': 'now()' # func.now() doesn't work well here, use string
        }
    )
    await db_session.execute(stmt)
    await db_session.commit()

    await message.answer(WELCOME_MESSAGE)

# This handler depends on `db_session`.
# The dependency will be injected via a middleware in the main application entry point.