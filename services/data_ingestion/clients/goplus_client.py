import os
import httpx
from typing import Optional, List, Dict, Any
from dotenv import load_dotenv

load_dotenv()

class GoPlusClient:
    """
    An asynchronous client for the GoPlus Security API.
    Used to get security and risk information about tokens.
    API documentation: https://docs.gopluslabs.io/
    """
    BASE_URL = "https://api.gopluslabs.io/api/v1"

    def __init__(self, api_key: Optional[str] = None, timeout: int = 15):
        self.api_key = api_key or os.getenv("GOPLUS_API_KEY")
        if not self.api_key:
            # Note: GoPlus API may work without a key but with a stricter rate limit.
            # It's better to raise a warning or handle it gracefully.
            print("Warning: GOPLUS_API_KEY is not set. Requests might be rate-limited.")

        self.client = httpx.AsyncClient(
            base_url=self.BASE_URL,
            timeout=timeout,
            headers={
                "User-Agent": "TradingBot/1.0",
                "Authorization": f"Bearer {self.api_key}" if self.api_key else ""
            }
        )

    async def get_token_security(self, chain_id: str, contract_addresses: List[str]) -> Optional[Dict[str, Any]]:
        """
        Get security information for a list of token contract addresses on a specific chain.

        Args:
            chain_id: The chain ID (e.g., '1' for Ethereum, '56' for BSC, 'solana' for Solana).
            contract_addresses: A list of token contract addresses.

        Returns:
            A dictionary containing the security data for the requested tokens or None on error.
            The key of the dictionary is the lowercase contract address.
        """
        if not contract_addresses:
            return None

        url = f"/token_security/{chain_id}"
        params = {
            "contract_addresses": ",".join(contract_addresses)
        }

        try:
            response = await self.client.get(url, params=params)
            response.raise_for_status()
            data = response.json()

            if data.get("code") == 1: # 1 indicates success
                return data.get("result")
            else:
                print(f"GoPlus API returned an error: {data.get('message')}")
                return None

        except httpx.HTTPStatusError as e:
            print(f"HTTP error occurred while fetching from GoPlus Security: {e}")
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
    # Note: You might need to set GOPLUS_API_KEY in your .env file
    client = GoPlusClient()
    try:
        # Example: Check a token on BNB Smart Chain (BSC chain_id = '56')
        # Using a known risky token for demonstration
        token_address_bsc = "0x5c3a22853059169e88918641d9a1594188504286"
        security_info = await client.get_token_security(chain_id="56", contract_addresses=[token_address_bsc])

        if security_info:
            token_data = security_info.get(token_address_bsc.lower())
            if token_data:
                print(f"Security info for {token_data.get('token_name')} ({token_data.get('token_symbol')}):")
                print(f"  Is Honeypot: {token_data.get('is_honeypot')}")
                print(f"  Buy Tax: {token_data.get('buy_tax')}")
                print(f"  Sell Tax: {token_data.get('sell_tax')}")
                print(f"  Holder Count: {token_data.get('holder_count')}")
            else:
                print("Token not found in GoPlus response.")
        else:
            print("Could not retrieve security data.")

    finally:
        await client.close()

if __name__ == "__main__":
    import asyncio
    asyncio.run(main())