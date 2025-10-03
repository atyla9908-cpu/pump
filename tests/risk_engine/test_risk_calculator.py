import unittest
from services.risk_engine.calculator import RiskCalculator

class TestRiskCalculator(unittest.TestCase):

    def setUp(self):
        """Set up default risk calculators for tests."""
        self.calculator_low_lev = RiskCalculator(
            risk_per_trade=0.01,  # 1% risk
            max_leverage_cap=10.0
        )
        self.calculator_high_lev = RiskCalculator(
            risk_per_trade=0.01, # 1% risk
            max_leverage_cap=5.0 # Lower cap for testing
        )

    def test_standard_calculation_no_leverage_needed(self):
        """
        Test a standard calculation where position size is less than equity.
        """
        result = self.calculator_low_lev.calculate(
            entry_price=100,
            stop_loss_price=98, # 2% stop loss distance
            hypothetical_equity=1000
        )

        capital_at_risk = 1000 * 0.01 # $10
        total_risk_pct = 0.02 + 0.002 # 2.2%
        expected_position_size = capital_at_risk / total_risk_pct # 10 / 0.022 = 454.54

        self.assertIsNone(result.error)
        self.assertAlmostEqual(result.position_size_usd, expected_position_size, places=2)
        self.assertEqual(result.suggested_leverage, 1.0)
        self.assertAlmostEqual(result.margin_required_usd, expected_position_size, places=2)

    def test_leverage_is_required_and_within_cap(self):
        """
        Test a scenario where leverage is needed but is below the user's cap.
        """
        result = self.calculator_low_lev.calculate(
            entry_price=100,
            stop_loss_price=99.5, # 0.5% stop loss distance
            hypothetical_equity=1000
        )

        capital_at_risk = 1000 * 0.01 # $10
        total_risk_pct = 0.005 + 0.002 # 0.7%
        position_size = capital_at_risk / total_risk_pct # 10 / 0.007 = 1428.57

        expected_leverage = position_size / 1000 # ~1.43x

        self.assertIsNone(result.error)
        self.assertAlmostEqual(result.position_size_usd, position_size, places=2)
        self.assertAlmostEqual(result.suggested_leverage, 1.43, places=2)

        # The margin required won't be exactly 1000 due to rounding the leverage.
        # We check that it's very close to 1000 using a delta.
        self.assertAlmostEqual(result.margin_required_usd, 1000, delta=1)

    def test_leverage_is_impossible_and_errors_out(self):
        """
        Test that a trade requiring leverage beyond what's possible with the given
        equity and max cap returns an error.
        """
        # This trade requires a position size of ~4545 USD.
        # With 1000 equity, that's ~4.54x leverage.
        # With a max cap of 5x, the margin would be 4545/5 = 909, which is < 1000 equity. So it's possible.
        #
        # Let's create a scenario that is impossible.
        # Position size needs to be > equity * max_leverage_cap
        # 1000 * 5 = 5000. We need a position size > 5000.
        # position_size = capital_at_risk / total_risk_pct -> 5000 = 10 / total_risk_pct -> total_risk_pct = 0.002
        # This means stop_loss_pct must be < 0.002 (since fees are 0.002). This is not possible.
        # Let's adjust risk per trade.
        calculator = RiskCalculator(risk_per_trade=0.02, max_leverage_cap=5.0) # 2% risk = $20
        # position_size = 20 / total_risk_pct. We need position_size > 5000.
        # 5000 = 20 / total_risk_pct -> total_risk_pct = 0.004
        # stop_loss_pct = 0.004 - 0.002 = 0.002 -> SL at 99.8
        # Any stop loss tighter than 0.2% will result in an impossible trade.

        result_impossible = calculator.calculate(
            entry_price=100,
            stop_loss_price=99.9, # 0.1% stop -> total_risk 0.3% -> pos_size = 20/0.003 = 6666
            hypothetical_equity=1000
        )
        self.assertIsNotNone(result_impossible.error)
        self.assertIn("exceeds hypothetical equity", result_impossible.error)


    def test_invalid_inputs(self):
        """
        Test for invalid inputs like zero or equal prices.
        """
        result_zero_price = self.calculator_low_lev.calculate(entry_price=0, stop_loss_price=100)
        self.assertIsNotNone(result_zero_price.error)
        self.assertIn("must be positive", result_zero_price.error)

        result_equal_prices = self.calculator_low_lev.calculate(entry_price=100, stop_loss_price=100)
        self.assertIsNotNone(result_equal_prices.error)
        self.assertIn("cannot be the same", result_equal_prices.error)

if __name__ == '__main__':
    unittest.main()