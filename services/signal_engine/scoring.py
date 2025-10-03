import os
import json
from sqlalchemy.ext.asyncio import AsyncSession
from db.models import Token
from ..data_ingestion.clients.dexscreener_client import DexscreenerClient

# Default weights can be overridden by environment variables
DEFAULT_SIGNAL_WEIGHTS = {
    "dex_momentum": 0.6,
    "whale_flow": 0.2,
    "sentiment": 0.2,
    "risk_penalty_multiplier": 1.5 # How much the risk score affects the final score
}

class SignalScoringService:
    """
    Calculates a signal score for a given token based on various factors.
    """
    def __init__(self, db_session: AsyncSession):
        self.db = db_session
        self.weights = self._load_weights()

    def _load_weights(self):
        """Loads scoring weights from environment variables."""
        weights_str = os.getenv("SIGNAL_WEIGHTS")
        if weights_str:
            try:
                return json.loads(weights_str)
            except json.JSONDecodeError:
                print("Warning: Could not parse SIGNAL_WEIGHTS JSON. Using default weights.")
        return DEFAULT_SIGNAL_WEIGHTS

    def _normalize(self, value, min_val, max_val):
        """Normalize a value to a 0-100 scale."""
        if value <= min_val:
            return 0.0
        if value >= max_val:
            return 100.0
        return 100 * ((value - min_val) / (max_val - min_val))

    def get_risk_score(self, token: Token) -> tuple[float, dict]:
        """
        Calculates a risk score from 0 to 100, where 100 is lowest risk.
        """
        penalties = {}
        total_penalty = 0

        # Honeypot is a critical risk
        if token.is_honeypot:
            penalties["honeypot"] = 50
            total_penalty += 50

        # High tax is a major red flag
        buy_tax = (token.tax_buy or 0) * 100
        sell_tax = (token.tax_sell or 0) * 100
        tax_penalty = 0
        if buy_tax > 15 or sell_tax > 15:
            tax_penalty = 40
        elif buy_tax > 8 or sell_tax > 8:
            tax_penalty = 25
        penalties["tax"] = tax_penalty
        total_penalty += tax_penalty

        # Holder concentration
        concentration = (token.top_holder_concentration or 0) * 100
        conc_penalty = self._normalize(concentration, 40, 90) # Penalty starts after 40%
        penalties["concentration"] = conc_penalty
        total_penalty += conc_penalty

        # Final score is inverse of penalty
        risk_score = max(0, 100 - total_penalty)
        return risk_score, penalties

    async def get_dex_momentum_score(self, token: Token, pair_data: dict) -> tuple[float, dict]:
        """
        Calculates a momentum score (0-100) based on Dexscreener data.
        """
        if not pair_data:
            return 0.0, {}

        metrics = {}
        # Volume to Liquidity Ratio (Turnover)
        liquidity = pair_data.get('liquidity', {}).get('usd', 1)
        volume_24h = pair_data.get('volume', {}).get('h24', 0)
        turnover_ratio = volume_24h / liquidity if liquidity > 0 else 0
        metrics["turnover_24h"] = turnover_ratio
        turnover_score = self._normalize(turnover_ratio, 0.5, 5) # 500% turnover = max score

        # Transaction count
        txns_24h = pair_data.get('txns', {}).get('h24', {}).get('buys', 0)
        metrics["buys_24h"] = txns_24h
        txns_score = self._normalize(txns_24h, 100, 2000) # 2000 buys in 24h = max score

        # Combine scores
        final_score = (turnover_score * 0.6) + (txns_score * 0.4)
        return final_score, metrics

    async def get_whale_flow_score(self, token: Token) -> float:
        """
        Placeholder for whale flow analysis.
        A real implementation would query the `whale_trades` table.
        """
        # TODO: Implement real logic
        return 50.0 # Return neutral score for now

    async def get_sentiment_score(self, token: Token) -> float:
        """
        Placeholder for news/social sentiment analysis.
        """
        # TODO: Implement real logic using NewsAPI and NLP
        return 50.0 # Return neutral score for now

    async def generate_signal_score(self, token: Token) -> tuple[float, dict]:
        """
        Generates a final signal score for a token.
        """
        dex_client = DexscreenerClient()
        try:
            pair_data = await dex_client.get_pairs_by_token_addresses(token.chain, [token.address])
            pair_data = pair_data[0] if pair_data else None
        finally:
            await dex_client.close()

        if not pair_data:
            return 0.0, {"error": "Could not retrieve market data from Dexscreener."}

        risk_score, risk_details = self.get_risk_score(token)
        momentum_score, momentum_details = await self.get_dex_momentum_score(token, pair_data)
        whale_score = await self.get_whale_flow_score(token)
        sentiment_score = await self.get_sentiment_score(token)

        # Calculate base score from positive factors
        base_score = (
            momentum_score * self.weights['dex_momentum'] +
            whale_score * self.weights['whale_flow'] +
            sentiment_score * self.weights['sentiment']
        )

        # Apply risk as a penalty multiplier
        # A risk score of 100 means 0 penalty, a score of 0 means max penalty
        penalty_factor = (100 - risk_score) / 100
        final_score = base_score * (1 - penalty_factor * self.weights['risk_penalty_multiplier'])
        final_score = max(0, min(100, final_score)) # Clamp final score

        rationale = {
            "final_score": round(final_score, 2),
            "base_score": round(base_score, 2),
            "risk_score": round(risk_score, 2),
            "momentum_score": round(momentum_score, 2),
            "risk_details": risk_details,
            "momentum_details": momentum_details,
        }

        return final_score, rationale