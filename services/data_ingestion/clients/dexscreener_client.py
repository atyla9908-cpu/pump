import httpx
from typing import Optional, List, Dict, Any

class DexscreenerClient:
    """
    An asynchronous client for interacting with the Dexscreener API.
    API documentation: https://docs.dexscreener.com/
    """
    BASE_URL = "https://api.dexscreener.com/latest/dex"

    def __init__(self, timeout: int = 10):
        self.client = httpx.AsyncClient(
            base_url=self.BASE_URL,
            timeout=timeout,
            headers={"User-Agent": "TradingBot/1.0"}
        )

    async def get_pairs_by_token_addresses(self, chain: str, token_addresses: List[str]) -> Optional[Dict[str, Any]]:
        """
        Get pair information for a list of token addresses on a specific chain.

        Args:
            chain: The blockchain short name (e.g., 'solana', 'ethereum').
            token_addresses: A list of token addresses.

        Returns:
            A dictionary containing the API response or None if an error occurs.
        """
        if not token_addresses:
            return None

        address_list = ",".join(token_addresses)
        url = f"/pairs/{chain}/{address_list}"

        try:
            response = await self.client.get(url)
            response.raise_for_status()  # Raise an exception for 4XX or 5XX status codes
            data = response.json()
            return data.get("pairs")
        except httpx.HTTPStatusError as e:
            print(f"HTTP error occurred while fetching from Dexscreener: {e}")
            return None
        except Exception as e:
            print(f"An unexpected error occurred: {e}")
            return None

    async def search_pairs(self, query: str) -> Optional[Dict[str, Any]]:
        """
        Search for pairs matching a query (e.g., token symbol, pair address, token name).

        Args:
            query: The search query string.

        Returns:
            A dictionary containing the API response or None if an error occurs.
        """
        url = f"/pairs/search"
        params = {"q": query}

        try:
            response = await self.client.get(url, params=params)
            response.raise_for_status()
            data = response.json()
            return data.get("pairs")
        except httpx.HTTPStatusError as e:
            print(f"HTTP error occurred during Dexscreener search: {e}")
            return None
        except Exception as e:
            print(f"An unexpected error occurred: {e}")
            return None

    async def close(self):
        """
        Closes the underlying HTTPX client.
        """
        await self.client.aclose()

# Example usage (for testing purposes)
async def main():
    client = DexscreenerClient()
    try:
        # Example: Get data for WIF on Solana
        solana_wif_address = "EKpQGSJtjMFqKZ9KQanSqYXRcF8fBopzL7M6fEdlgKB2"
        pairs = await client.get_pairs_by_token_addresses("solana", [solana_wif_address])
        if pairs:
            for pair in pairs:
                print(f"Pair: {pair.get('baseToken', {}).get('symbol')}/{pair.get('quoteToken', {}).get('symbol')}")
                print(f"  Price (USD): {pair.get('priceUsd')}")
                print(f"  Liquidity (USD): {pair.get('liquidity', {}).get('usd')}")
                print(f"  Volume (24h): {pair.get('volume', {}).get('h24')}")
        else:
            print("Could not retrieve pair data.")

    finally:
        await client.close()

if __name__ == "__main__":
    import asyncio
    asyncio.run(main())