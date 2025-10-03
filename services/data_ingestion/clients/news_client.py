import os
import httpx
from typing import Optional, List, Dict, Any
from dotenv import load_dotenv

load_dotenv()

class NewsApiClient:
    """
    An asynchronous client for the NewsAPI.
    Used to fetch news articles related to cryptocurrencies or other financial markets.
    API documentation: https://newsapi.org/docs
    """
    BASE_URL = "https://newsapi.org/v2"

    def __init__(self, api_key: Optional[str] = None, timeout: int = 10):
        self.api_key = api_key or os.getenv("NEWS_API_KEY")
        if not self.api_key:
            raise ValueError("NEWS_API_KEY is not set in the environment variables.")

        self.client = httpx.AsyncClient(
            base_url=self.BASE_URL,
            timeout=timeout,
            headers={
                "User-Agent": "TradingBot/1.0",
                "X-Api-Key": self.api_key
            }
        )

    async def get_everything(
        self,
        query: str,
        language: str = 'en',
        sort_by: str = 'publishedAt',
        page_size: int = 20
    ) -> Optional[Dict[str, Any]]:
        """
        Search for articles across a wide range of sources.

        Args:
            query: The search query (e.g., "Bitcoin", "Ethereum", "Solana AND meme").
            language: The 2-letter ISO-639-1 code of the language (e.g., en, ar, de).
            sort_by: The order to sort the articles in. Possible values: relevancy, popularity, publishedAt.
            page_size: The number of results to return per page (20 is default, 100 is max).

        Returns:
            A dictionary containing the API response or None if an error occurs.
        """
        url = "/everything"
        params = {
            "q": query,
            "language": language,
            "sortBy": sort_by,
            "pageSize": page_size,
        }

        try:
            response = await self.client.get(url, params=params)
            response.raise_for_status()
            data = response.json()
            if data.get("status") == "ok":
                return data.get("articles")
            else:
                print(f"NewsAPI returned an error: {data.get('message')}")
                return None
        except httpx.HTTPStatusError as e:
            print(f"HTTP error occurred while fetching from NewsAPI: {e}")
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
    # Note: You must set NEWS_API_KEY in your .env file
    try:
        client = NewsApiClient()
        try:
            # Example: Get recent news about Solana
            articles = await client.get_everything(query="Solana", page_size=5)

            if articles:
                print("Recent news about Solana:")
                for article in articles:
                    print(f"- {article['title']} ({article['source']['name']})")
                    print(f"  URL: {article['url']}")
            else:
                print("Could not retrieve news articles.")

        finally:
            await client.close()
    except ValueError as e:
        print(e)


if __name__ == "__main__":
    import asyncio
    asyncio.run(main())