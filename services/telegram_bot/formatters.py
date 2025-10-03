import pytz
from datetime import datetime
from db.models import Token, Signal
from ..risk_engine.calculator import RiskCalculationResult

def format_signal_message(
    token: Token,
    signal_score: float,
    rationale: dict,
    risk_result: RiskCalculationResult
) -> str:
    """
    Formats a complete signal message with analysis and risk calculations.
    """
    # --- Header ---
    header = f"💎 **سیگنال آموزشی: ${token.symbol}**\n"
    header += f"*(زنجیره: {token.chain.capitalize()})*\n"
    header += f"امتیاز نهایی: **{signal_score:.1f}/100**\n"
    header += "-----------------------------------\n"

    # --- Rationale (The "Why") ---
    rationale_section = "🧠 **چرا این سیگنال؟**\n"
    momentum = rationale.get('momentum_details', {})
    risk = rationale.get('risk_details', {})

    rationale_section += f"- **مومنتوم بازار ({rationale.get('momentum_score', 0):.0f}/100):**\n"
    rationale_section += f"  - گردش مالی ۲۴ساعته: {momentum.get('turnover_24h', 0):.2f}x\n"
    rationale_section += f"  - تعداد خرید در ۲۴ساعت: {momentum.get('buys_24h', 0)}\n"

    rationale_section += f"- **ریسک توکن ({rationale.get('risk_score', 0):.0f}/100):**\n"
    rationale_section += f"  - مالیات خرید/فروش: {risk.get('tax', 0):.0f}% (جریمه)\n"
    rationale_section += f"  - ریسک هانی‌پات: {'دارد' if risk.get('honeypot', 0) > 0 else 'ندارد'}\n"

    rationale_section += "-----------------------------------\n"

    # --- Risk Management Example ---
    risk_section = "🛡 **نمونه مدیریت ریسک (آموزشی)**\n"
    if risk_result.error:
        risk_section += f"خطا در محاسبه: {risk_result.error}\n"
    else:
        risk_section += f"با فرض سرمایه مجازی ۱,۰۰۰ دلار و ریسک {risk_result.risk_per_trade_pct:.1f}% در هر معامله:\n\n"
        risk_section += f"  - **اندازه موقعیت (دلاری):** `${risk_result.position_size_usd:,.2f}`\n"
        risk_section += f"  - **اهرم پیشنهادی (حداکثر {risk_result.max_leverage_cap:.0f}x):** `{risk_result.suggested_leverage:.2f}x`\n"
        risk_section += f"  - **مارجین مورد نیاز:** `${risk_result.margin_required_usd:,.2f}`\n\n"
        risk_section += f"  - *ایده ورود:* `{risk_result.entry_price}`\n"
        risk_section += f"  - *حد ضرر:* `{risk_result.stop_loss_price}` ({risk_result.stop_loss_pct_from_entry:.2f}% فاصله)\n"

    risk_section += "-----------------------------------\n"

    # --- Footer and Disclaimer ---
    tehran_tz = pytz.timezone("Asia/Tehran")
    now_utc = datetime.utcnow().replace(tzinfo=pytz.utc)
    now_tehran = now_utc.astimezone(tehran_tz)

    footer = f"ایجاد شده در: {now_tehran.strftime('%Y-%m-%d %H:%M:%S')} (به وقت تهران)\n"
    footer += "🔗 لینک‌ها: [Dexscreener](https://dexscreener.com/)\n\n" # Add token-specific link later
    footer += "⚠️ **مهم:** این یک توصیه مالی نیست. صرفاً یک تحلیل آموزشی است. همیشه تحقیق خود را انجام دهید (DYOR) و با مسئولیت خود معامله کنید."

    return header + rationale_section + risk_section + footer