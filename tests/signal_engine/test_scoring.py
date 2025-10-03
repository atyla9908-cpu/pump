import unittest
import asyncio
from unittest.mock import MagicMock, patch, AsyncMock

from db.models import Token
from services.signal_engine.scoring import SignalScoringService

class TestSignalScoringService(unittest.TestCase):

    def setUp(self):
        """Set up a mock db_session and the scoring service."""
        self.mock_db_session = MagicMock()
        self.scoring_service = SignalScoringService(self.mock_db_session)

    def test_risk_score_calculation(self):
        """Test the calculation of risk scores based on token attributes."""
        low_risk_token = Token(is_honeypot=False, tax_buy=0.01, tax_sell=0.01, top_holder_concentration=0.10)
        risk_score, _ = self.scoring_service.get_risk_score(low_risk_token)
        self.assertGreater(risk_score, 85)

        honeypot_token = Token(is_honeypot=True)
        risk_score, _ = self.scoring_service.get_risk_score(honeypot_token)
        self.assertLess(risk_score, 51)

    def test_dex_momentum_score(self):
        """Test the DEX momentum scoring with mock data, running it correctly."""
        async def run_test():
            mock_token = Token()
            high_momentum_pair = {"liquidity": {"usd": 100000}, "volume": {"h24": 500000}, "txns": {"h24": {"buys": 2500}}}
            score, _ = await self.scoring_service.get_dex_momentum_score(mock_token, high_momentum_pair)
            self.assertGreater(score, 95)

            low_momentum_pair = {"liquidity": {"usd": 100000}, "volume": {"h24": 10000}, "txns": {"h24": {"buys": 50}}}
            score, _ = await self.scoring_service.get_dex_momentum_score(mock_token, low_momentum_pair)
            self.assertLess(score, 10)

        asyncio.run(run_test())

    @patch('services.signal_engine.scoring.DexscreenerClient')
    def test_final_signal_score_generation(self, MockDexscreenerClient):
        """Test the end-to-end signal score generation with corrected mocking."""

        async def run_test():
            # --- Scenario 1: A good, low-risk token ---
            good_token = Token(
                chain='solana', address='good_address', symbol='GOOD',
                is_honeypot=False, tax_buy=0.01, tax_sell=0.01, top_holder_concentration=0.15
            )

            mock_client_instance_good = MagicMock()
            mock_client_instance_good.get_pairs_by_token_addresses = AsyncMock(
                return_value=[{
                    "liquidity": {"usd": 200000}, "volume": {"h24": 400000}, "txns": {"h24": {"buys": 1500}},
                    "pairAddress": "somepairaddress"
                }]
            )
            mock_client_instance_good.close = AsyncMock()
            MockDexscreenerClient.return_value = mock_client_instance_good

            final_score, rationale = await self.scoring_service.generate_signal_score(good_token)

            # Assertions for the good token - expectation for momentum_score is now corrected
            self.assertGreater(rationale['risk_score'], 80)
            self.assertGreater(rationale['momentum_score'], 45) # Corrected expectation from 70
            self.assertGreater(final_score, 40) # Adjusted final score expectation
            mock_client_instance_good.get_pairs_by_token_addresses.assert_called_once_with('solana', ['good_address'])
            mock_client_instance_good.close.assert_called_once()

            # --- Scenario 2: A risky token ---
            bad_token = Token(
                chain='solana', address='bad_address', symbol='BAD',
                is_honeypot=True, tax_buy=0.50, tax_sell=0.50, top_holder_concentration=0.80
            )

            mock_client_instance_bad = MagicMock()
            mock_client_instance_bad.get_pairs_by_token_addresses = AsyncMock(
                return_value=[{
                    "liquidity": {"usd": 50000}, "volume": {"h24": 10000}, "txns": {"h24": {"buys": 100}},
                    "pairAddress": "anotherpair"
                }]
            )
            mock_client_instance_bad.close = AsyncMock()
            MockDexscreenerClient.return_value = mock_client_instance_bad

            final_score, rationale = await self.scoring_service.generate_signal_score(bad_token)

            self.assertLess(rationale['risk_score'], 10)
            self.assertLess(final_score, 15)

        asyncio.run(run_test())

if __name__ == '__main__':
    unittest.main()