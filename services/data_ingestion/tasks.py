from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy.dialects.postgresql import insert

from db.models import Token
from .clients.dexscreener_client import DexscreenerClient
from .clients.goplus_client import GoPlusClient
from .clients.news_client import NewsApiClient

# --- Token Discovery and Update Tasks ---

async def update_token_security_data(db_session: AsyncSession, chain_id_str: str, tokens_to_check: list[dict]):
    """
    Fetches security data for a list of tokens using GoPlus and updates the DB.
    """
    goplus_client = GoPlusClient()
    try:
        token_addresses = [token['address'] for token in tokens_to_check]
        if not token_addresses:
            return

        security_data = await goplus_client.get_token_security(chain_id=chain_id_str, contract_addresses=token_addresses)
        if not security_data:
            return

        for token_data in tokens_to_check:
            address_lower = token_data['address'].lower()
            if address_lower in security_data:
                sec_info = security_data[address_lower]

                # Prepare data for upsert
                stmt = insert(Token).values(
                    chain=token_data['chain'],
                    address=token_data['address'],
                    symbol=token_data.get('symbol', 'N/A'),
                    name=token_data.get('name', 'N/A'),
                    is_honeypot=sec_info.get('is_honeypot') == '1',
                    tax_buy=float(sec_info.get('buy_tax', 0)),
                    tax_sell=float(sec_info.get('sell_tax', 0)),
                    holder_count=int(sec_info.get('holder_count', 0)),
                    # Add other relevant fields from GoPlus if needed
                ).on_conflict_do_update(
                    index_elements=['address'],
                    set_={
                        'is_honeypot': sec_info.get('is_honeypot') == '1',
                        'tax_buy': float(sec_info.get('buy_tax', 0)),
                        'tax_sell': float(sec_info.get('sell_tax', 0)),
                        'holder_count': int(sec_info.get('holder_count', 0)),
                        'last_scanned': func.now()
                    }
                )
                await db_session.execute(stmt)

        await db_session.commit()

    finally:
        await goplus_client.close()


async def discover_new_pairs(db_session: AsyncSession, chain: str = 'solana'):
    """
    Discovers new pairs from Dexscreener, checks their security, and saves them to the DB.
    This is a simplified example; a real implementation would have more sophisticated logic
    for finding "new" pairs (e.g., based on creation time, volume spikes).
    """
    dex_client = DexscreenerClient()
    try:
        # For this example, we search for a popular but volatile token like 'WIF'
        # A real implementation would query for newly created pairs.
        pairs = await dex_client.search_pairs(query="WIF") # Example query
        if not pairs:
            print("No new pairs found.")
            return

        new_tokens_to_check = []
        for pair in pairs[:10]: # Limit to 10 for this example
            base_token = pair.get('baseToken')
            if base_token and pair.get('liquidity', {}).get('usd', 0) > 50000: # Filter by liquidity

                # Check if token already exists
                result = await db_session.execute(select(Token).where(Token.address == base_token['address']))
                if result.scalars().first() is None:
                    new_tokens_to_check.append({
                        "address": base_token['address'],
                        "symbol": base_token['symbol'],
                        "name": base_token['name'],
                        "chain": pair['chainId'],
                    })

        if new_tokens_to_check:
            # This is a placeholder for chain_id mapping.
            # Dexscreener uses chain names (e.g., 'solana'), GoPlus uses IDs ('solana').
            # A mapping might be needed if they differ (e.g., 'ethereum' vs '1').
            chain_id_map = {'solana': 'solana', 'ethereum': '1', 'bsc': '56'}
            chain_id_str = chain_id_map.get(chain)

            if chain_id_str:
                await update_token_security_data(db_session, chain_id_str, new_tokens_to_check)
                print(f"Discovered and checked {len(new_tokens_to_check)} new tokens.")

    finally:
        await dex_client.close()


# --- News Fetching Task ---

async def fetch_crypto_news(db_session: AsyncSession, query: str = "crypto AND (bull OR bear)"):
    """
    Fetches crypto-related news and could store them in a 'news_events' table.
    (The model for news is not created yet, so this is a placeholder for the logic).
    """
    news_client = NewsApiClient()
    try:
        articles = await news_client.get_everything(query=query, language='en', page_size=25)
        if not articles:
            print("No news found for query:", query)
            return

        print(f"Fetched {len(articles)} articles.")
        # In a real implementation, you would process and save these to the DB:
        # for article in articles:
        #     stmt = insert(NewsEvent).values(...)
        #     await db_session.execute(stmt)
        # await db_session.commit()

    except ValueError as e:
        print(e) # Handles missing API key
    finally:
        await news_client.close()