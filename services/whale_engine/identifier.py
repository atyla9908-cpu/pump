from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.future import select

from db.models import Whale, Token
from ..data_ingestion.clients.etherscan_client import EtherscanClient

MIN_WHALE_TRADE_USD = 10000  # Minimum trade size in USD to be considered a whale trade

async def identify_and_store_whales(
    db_session: AsyncSession,
    token: Token,
    token_price_usd: float
):
    """
    Identifies potential whales for a given token by analyzing its recent large transactions
    and stores them in the database.

    Args:
        db_session: The SQLAlchemy async session.
        token: The Token object from the database.
        token_price_usd: The current price of the token in USD.
    """
    if not token_price_usd or token_price_usd == 0:
        print(f"Skipping whale identification for {token.symbol} due to zero price.")
        return

    # EtherscanClient needs a chain name like 'ethereum', 'bsc' etc.
    # We assume token.chain stores it in this format.
    try:
        etherscan_client = EtherscanClient(chain=token.chain)
    except ValueError as e:
        print(e)
        return

    try:
        # Fetch the last 1000 transactions to find large ones
        transactions = await etherscan_client.get_token_transactions(token.address, offset=1000)

        if not transactions:
            return

        identified_whales = set()

        for tx in transactions:
            try:
                token_decimal = int(tx.get('tokenDecimal', '18'))
                tx_value_native = int(tx['value']) / (10**token_decimal)
                tx_value_usd = tx_value_native * token_price_usd

                if tx_value_usd >= MIN_WHALE_TRADE_USD:
                    # Both buyer and seller in a large trade can be of interest
                    buyer_address = tx['to']

                    # We can add more sophisticated logic here, e.g., ignore known CEX/DEX addresses
                    if not buyer_address.startswith("0x0000000000"):
                         identified_whales.add(buyer_address)

            except (ValueError, TypeError, KeyError) as e:
                # Ignore transactions with malformed data
                # print(f"Skipping transaction due to parsing error: {e}")
                continue

        if not identified_whales:
            return

        print(f"Identified {len(identified_whales)} potential whale addresses for token {token.symbol}.")

        # Bulk insert new whales, ignoring conflicts if they already exist
        whale_data = [
            {
                "address": address,
                "chain": token.chain,
                "source": "On-chain Heuristic",
                "is_active": True,
            }
            for address in identified_whales
        ]

        if whale_data:
            stmt = insert(Whale).values(whale_data).on_conflict_do_nothing(
                index_elements=['address']
            )
            await db_session.execute(stmt)
            await db_session.commit()

    finally:
        await etherscan_client.close()

# Example of how this function might be called from a scheduler task
async def analyze_token_for_whales(db_session: AsyncSession, token_id: int):
    from ..data_ingestion.clients.dexscreener_client import DexscreenerClient

    token = await db_session.get(Token, token_id)
    if not token:
        print(f"Token with ID {token_id} not found.")
        return

    dex_client = DexscreenerClient()
    try:
        # Get the latest price from Dexscreener
        pair_data = await dex_client.get_pairs_by_token_addresses(token.chain, [token.address])
        if pair_data and pair_data[0].get('priceUsd'):
            price = float(pair_data[0]['priceUsd'])
            await identify_and_store_whales(db_session, token, price)
        else:
            print(f"Could not fetch price for {token.symbol} to identify whales.")
    finally:
        await dex_client.close()