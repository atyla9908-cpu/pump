from dataclasses import dataclass, asdict
from typing import Optional

@dataclass
class RiskCalculationResult:
    """
    Holds the results of a risk calculation, ready to be displayed to the user.
    """
    entry_price: float
    stop_loss_price: float
    risk_per_trade_pct: float
    stop_loss_pct_from_entry: float

    position_size_usd: float
    suggested_leverage: float
    margin_required_usd: float

    max_leverage_cap: float
    disclaimer: str
    error: Optional[str] = None

class RiskCalculator:
    """
    Calculates educational position size and leverage based on user's risk settings.
    """
    def __init__(
        self,
        risk_per_trade: float,      # e.g., 0.01 for 1%
        max_leverage_cap: float,    # e.g., 10 for 10x
        fees_and_slippage_pct: float = 0.002 # 0.2% total
    ):
        if not (0 < risk_per_trade < 1):
            raise ValueError("Risk per trade must be a fraction (e.g., 0.01 for 1%).")
        if max_leverage_cap <= 0:
            raise ValueError("Max leverage cap must be positive.")

        self.risk_per_trade = risk_per_trade
        self.max_leverage_cap = max_leverage_cap
        self.fees_and_slippage_pct = fees_and_slippage_pct

    def calculate(
        self,
        entry_price: float,
        stop_loss_price: float,
        hypothetical_equity: float = 1000.0 # A fixed virtual equity for educational examples
    ) -> RiskCalculationResult:
        """
        Performs the risk calculation.

        Args:
            entry_price: The estimated entry price of the trade.
            stop_loss_price: The price at which the trade is considered invalid.
            hypothetical_equity: A virtual account balance for calculation.

        Returns:
            A dataclass containing the calculation results.
        """
        if entry_price <= 0 or stop_loss_price <= 0:
            return self._error_result("Prices must be positive.", entry_price, stop_loss_price)

        if entry_price == stop_loss_price:
            return self._error_result("Entry price cannot be the same as stop loss price.", entry_price, stop_loss_price)

        # Calculate the distance to stop loss in percentage terms
        stop_loss_distance_pct = abs(entry_price - stop_loss_price) / entry_price

        # Total risk per unit is the market move + fees
        total_risk_pct = stop_loss_distance_pct + self.fees_and_slippage_pct

        if total_risk_pct == 0:
             return self._error_result("Total risk percentage is zero.", entry_price, stop_loss_price)

        # Calculate how much capital can be lost on this trade
        capital_at_risk = hypothetical_equity * self.risk_per_trade

        # Calculate the total position size (notional value)
        position_size = capital_at_risk / total_risk_pct

        # Calculate the required margin and suggested leverage
        # The logic is: leverage should be as low as possible.
        # We start with leverage 1x (margin = position size)
        # and increase it only if the position size exceeds the total equity.
        margin_required = position_size
        suggested_leverage = 1.0

        if position_size > hypothetical_equity:
            suggested_leverage = position_size / hypothetical_equity

        # Ensure leverage is a round, practical number and respects the user's cap
        suggested_leverage = min(self.max_leverage_cap, suggested_leverage)
        suggested_leverage = round(suggested_leverage, 2)

        # Recalculate margin based on the final suggested leverage
        margin_required = position_size / suggested_leverage

        # If margin required is still more than our total equity, the trade is too risky
        if margin_required > hypothetical_equity:
            return self._error_result(
                f"Trade is too risky. Required margin (${margin_required:,.2f}) exceeds hypothetical equity (${hypothetical_equity:,.2f}) even with max leverage.",
                entry_price,
                stop_loss_price
            )

        return RiskCalculationResult(
            entry_price=entry_price,
            stop_loss_price=stop_loss_price,
            risk_per_trade_pct=self.risk_per_trade * 100,
            stop_loss_pct_from_entry=stop_loss_distance_pct * 100,
            position_size_usd=position_size,
            suggested_leverage=suggested_leverage,
            margin_required_usd=margin_required,
            max_leverage_cap=self.max_leverage_cap,
            disclaimer="این محاسبه صرفاً آموزشی و بر اساس پارامترهای شماست. این توصیه مالی نیست."
        )

    def _error_result(self, error_msg: str, entry: float, sl: float) -> RiskCalculationResult:
        return RiskCalculationResult(
            entry_price=entry, stop_loss_price=sl, risk_per_trade_pct=self.risk_per_trade*100,
            stop_loss_pct_from_entry=0, position_size_usd=0, suggested_leverage=0,
            margin_required_usd=0, max_leverage_cap=self.max_leverage_cap,
            disclaimer="", error=error_msg
        )

# Example usage
def main():
    # User settings
    risk_config = {
        "risk_per_trade": 0.01, # 1%
        "max_leverage_cap": 10.0,
    }
    calculator = RiskCalculator(**risk_config)

    # Trade idea
    trade_params = {
        "entry_price": 2.5,
        "stop_loss_price": 2.3,
    }

    result = calculator.calculate(**trade_params)

    if result.error:
        print(f"Error: {result.error}")
    else:
        print("--- Risk Calculation Example ---")
        print(f"Assuming a hypothetical equity of $1,000")
        print(f"Position Size (Notional): ${result.position_size_usd:,.2f}")
        print(f"Suggested Leverage (Educational): {result.suggested_leverage}x")
        print(f"Required Margin: ${result.margin_required_usd:,.2f}")
        print(f"Stop Loss: {result.stop_loss_pct_from_entry:.2f}% below entry")
        print(f"Disclaimer: {result.disclaimer}")

if __name__ == "__main__":
    main()