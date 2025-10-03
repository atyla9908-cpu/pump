from aiogram import Router, types
from aiogram.filters import Command
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

from db.models import Token, User
from ..signal_engine.scoring import SignalScoringService
from ..risk_engine.calculator import RiskCalculator
from ..telegram_bot.formatters import format_signal_message
from ..data_ingestion.clients.dexscreener_client import DexscreenerClient

router = Router()

@router.message(Command("signals"))
async def signals_handler(message: types.Message, db_session: AsyncSession):
    """
    Handler for the /signals command.
    Generates and displays a new educational signal.
    """
    user = message.from_user
    if not user:
        return

    await message.answer("در حال جستجو و تحلیل برای یافتن یک سیگنال آموزشی... لطفا صبر کنید. ⏳")

    # 1. Find a candidate token. For this example, we'll find the most recently added token.
    # A more advanced strategy would filter for high-momentum or recently active tokens.
    result = await db_session.execute(select(Token).order_by(Token.created_at.desc()).limit(1))
    token = result.scalars().first()

    if not token:
        await message.answer("متاسفانه در حال حاضر هیچ توکن مناسبی برای تحلیل یافت نشد. لطفا بعدا دوباره تلاش کنید.")
        return

    # 2. Get the latest price for the token to use in risk calculations
    dex_client = DexscreenerClient()
    try:
        pair_data = await dex_client.get_pairs_by_token_addresses(token.chain, [token.address])
        if not pair_data or not pair_data[0].get('priceUsd'):
            await message.answer(f"اطلاعات قیمت برای ${token.symbol} یافت نشد. نمی‌توان سیگنال تولید کرد.")
            return
        current_price = float(pair_data[0]['priceUsd'])
    finally:
        await dex_client.close()

    # 3. Generate the signal score and rationale
    scoring_service = SignalScoringService(db_session)
    signal_score, rationale = await scoring_service.generate_signal_score(token)

    # Filter out low-score signals
    if signal_score < 50:
        await message.answer(f"تحلیل روی ${token.symbol} انجام شد، اما با امتیاز {signal_score:.1f}/100، در حال حاضر شرایط جذابی برای ایجاد سیگنال آموزشی ندارد.")
        return

    # 4. Get user's risk profile or use defaults
    db_user = await db_session.get(User, user.id)
    risk_per_trade = db_user.risk_per_trade if db_user else 0.01
    max_leverage = db_user.max_leverage_cap if db_user else 10.0

    # 5. Generate the risk calculation
    # For this example, we'll set a hypothetical stop loss 8% below the current price.
    # A real implementation would use ATR or market structure.
    stop_loss_price = current_price * 0.92
    risk_calculator = RiskCalculator(risk_per_trade=risk_per_trade, max_leverage_cap=max_leverage)
    risk_result = risk_calculator.calculate(entry_price=current_price, stop_loss_price=stop_loss_price)

    # 6. Format and send the final message
    final_message = format_signal_message(token, signal_score, rationale, risk_result)

    # Add a link to the chart
    final_message = final_message.replace(
        "[Dexscreener]",
        f"[Dexscreener](https://dexscreener.com/{token.chain}/{pair_data[0]['pairAddress']})"
    )

    await message.answer(final_message, parse_mode="Markdown", disable_web_page_preview=True)