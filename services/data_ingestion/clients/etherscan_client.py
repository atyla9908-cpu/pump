import os
import httpx
from typing import Optional, List, Dict, Any
from dotenv import load_dotenv

load_dotenv()

# Mapping from chain name to Etherscan-compatible API base URL
CHAIN_API_URLS = {
    "ethereum": "https://api.etherscan.io/api",
    "bsc": "https://api.bscscan.com/api",
    "arbitrum": "https://api.arbiscan.io/api",
    # Add other EVM chains here
}

class EtherscanClient:
    """
    An asynchronous client for Etherscan-compatible APIs.
    It can fetch token transactions for a given contract address.
    """
    def __init__(self, chain: str, api_key: Optional[str] = None, timeout: int = 20):
        if chain not in CHAIN_API_URLS:
            raise ValueError(f"Chain '{chain}' is not supported. Supported chains: {list(CHAIN_API_URLS.keys())}")

        self.base_url = CHAIN_API_URLS[chain]
        self.api_key = api_key or os.getenv("ETHERSCAN_API_KEY") # A single key often works for multiple scans
        if not self.api_key:
            print("Warning: ETHERSCAN_API_KEY not set. API calls may fail.")

        self.client = httpx.AsyncClient(timeout=timeout)

    async def get_token_transactions(self, contract_address: str, page: int = 1, offset: int = 100) -> Optional[List[Dict[str, Any]]]:
        """
        Get a list of ERC-20 token transfer events for a contract address.

        Args:
            contract_address: The address of the token contract.
            page: The page number to retrieve.
            offset: The number of records per page.

        Returns:
            A list of transaction dictionaries or None on error.
        """
        params = {
            "module": "account",
            "action": "tokentx",
            "contractaddress": contract_address,
            "page": page,
            "offset": offset,
            "sort": "desc",
            "apikey": self.api_key,
        }

        try:
            response = await self.client.get(self.base_url, params=params)
            response.raise_for_status()
            data = response.json()

            if data.get("status") == "1":
                return data.get("result")
            else:
                # Can return "0" with a message if no transactions are found
                if data.get("message") != "No transactions found":
                     print(f"Etherscan API error: {data.get('message')}, Result: {data.get('result')}")
                return []

        except httpx.HTTPStatusError as e:
            print(f"HTTP error occurred while fetching from Etherscan API: {e}")
            return None
        except Exception as e:
            print(f"An unexpected error occurred: {e}")
            return None

    async def close(self):
        """
        Closes the underlying HTTPX client.
        """
        await self.client.aclose()

# Example usage
async def main():
    # Requires ETHERSCAN_API_KEY in .env
    # Using a well-known contract on Ethereum mainnet (WETH)
    try:
        client = EtherscanClient(chain='ethereum')
        try:
            weth_address = "0xC02aaA39b223FE8D0A0e5C4F27eAD9083C756Cc2"
            transactions = await client.get_token_transactions(weth_address, offset=5)

            if transactions:
                print(f"Found {len(transactions)} transactions for WETH:")
                for tx in transactions:
                    print(f"  From: {tx['from']} -> To: {tx['to']}, Value: {int(tx['value']) / 10**int(tx['tokenDecimal'])}")
            elif transactions == []:
                print("No transactions found.")
            else:
                print("Failed to retrieve transactions.")

        finally:
            await client.close()
    except (ValueError, KeyError) as e:
        print(e)


if __name__ == "__main__":
    import asyncio
    asyncio.run(main())