import datetime
from sqlalchemy import (
    create_engine,
    Column,
    Integer,
    String,
    Float,
    DateTime,
    Boolean,
    ForeignKey,
    Text,
    BigInteger
)
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.sql import func

from .base import Base


class User(Base):
    __tablename__ = 'users'

    id = Column(Integer, primary_key=True, index=True)
    tg_id = Column(BigInteger, unique=True, nullable=False, index=True)
    username = Column(String, nullable=True)
    first_name = Column(String, nullable=True)

    lang = Column(String, default='fa', nullable=False)
    timezone = Column(String, default='Asia/Tehran', nullable=False)

    risk_per_trade = Column(Float, default=0.01, nullable=False) # e.g., 1%
    max_leverage_cap = Column(Float, default=10.0, nullable=False)

    is_active = Column(Boolean, default=True)
    is_premium = Column(Boolean, default=False) # For future features

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    alerts = relationship("Alert", back_populates="user")
    watchlist = relationship("Token", secondary="watchlist_tokens")


class Whale(Base):
    __tablename__ = 'whales'

    id = Column(Integer, primary_key=True, index=True)
    label = Column(String, nullable=True) # e.g., "Smart Money #123"
    address = Column(String, unique=True, nullable=False, index=True)
    source = Column(String, nullable=False) # e.g., "Nansen", "Arkham", "On-chain Heuristic"
    chain = Column(String, nullable=False, index=True)
    tags = Column(JSONB, nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    last_updated = Column(DateTime(timezone=True), onupdate=func.now())

    trades = relationship("WhaleTrade", back_populates="whale")
    performance_metrics = relationship("WhalePerformance", back_populates="whale")


class WhalePerformance(Base):
    __tablename__ = 'whale_performance'

    id = Column(Integer, primary_key=True)
    whale_id = Column(Integer, ForeignKey('whales.id'), nullable=False)
    period = Column(String, nullable=False) # e.g., "7d", "30d", "90d"
    win_rate = Column(Float, nullable=True)
    pnl_percent = Column(Float, nullable=True)
    sharpe_ratio_est = Column(Float, nullable=True)
    trade_count = Column(Integer, default=0)
    avg_holding_period_hours = Column(Float, nullable=True)
    last_calculated = Column(DateTime(timezone=True), server_default=func.now())

    whale = relationship("Whale", back_populates="performance_metrics")


class WhaleTrade(Base):
    __tablename__ = 'whale_trades'

    id = Column(BigInteger, primary_key=True, index=True)
    whale_id = Column(Integer, ForeignKey('whales.id'), nullable=False)
    token_id = Column(Integer, ForeignKey('tokens.id'), nullable=False)

    symbol = Column(String, index=True, nullable=False)
    side = Column(String, nullable=False) # "buy" or "sell"
    size_usd = Column(Float, nullable=False)
    price = Column(Float, nullable=False)

    transaction_hash = Column(String, unique=True, nullable=False)
    timestamp = Column(DateTime(timezone=True), nullable=False, index=True)

    whale = relationship("Whale", back_populates="trades")
    token = relationship("Token")


class Token(Base):
    __tablename__ = 'tokens'

    id = Column(Integer, primary_key=True, index=True)
    chain = Column(String, nullable=False, index=True)
    address = Column(String, unique=True, nullable=False, index=True)
    symbol = Column(String, nullable=False, index=True)
    name = Column(String, nullable=True)

    liquidity_usd = Column(Float, default=0)
    market_cap_usd = Column(Float, default=0)

    # Security & Risk Metrics
    tax_buy = Column(Float, nullable=True)
    tax_sell = Column(Float, nullable=True)
    is_honeypot = Column(Boolean, default=False)
    security_score = Column(Float, nullable=True) # e.g., from GoPlus
    top_holder_concentration = Column(Float, nullable=True)

    last_scanned = Column(DateTime(timezone=True), onupdate=func.now())
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class WatchlistToken(Base):
    __tablename__ = 'watchlist_tokens'
    user_id = Column(Integer, ForeignKey('users.id'), primary_key=True)
    token_id = Column(Integer, ForeignKey('tokens.id'), primary_key=True)


class Signal(Base):
    __tablename__ = 'signals'

    id = Column(Integer, primary_key=True, index=True)
    token_id = Column(Integer, ForeignKey('tokens.id'), nullable=False)
    symbol = Column(String, index=True, nullable=False)

    score = Column(Float, nullable=False)
    rationale = Column(JSONB) # {"whale_flow": 0.8, "sentiment": 0.6, ...}

    entry_zone_start = Column(Float, nullable=True)
    entry_zone_end = Column(Float, nullable=True)
    invalidation_level = Column(Float, nullable=True)
    take_profits = Column(JSONB) # [{"level": 1.2, "amount_pct": 50}, ...]

    status = Column(String, default='new') # new, active, invalidated, closed
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    token = relationship("Token")
    alerts = relationship("Alert", back_populates="signal")


class Alert(Base):
    __tablename__ = 'alerts'

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey('users.id'), nullable=False)
    signal_id = Column(Integer, ForeignKey('signals.id'), nullable=False)

    state = Column(String, default='pending') # pending, delivered, failed
    delivery_channel = Column(String, default='telegram')

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    delivered_at = Column(DateTime(timezone=True), nullable=True)

    user = relationship("User", back_populates="alerts")
    signal = relationship("Signal", back_populates="alerts")