"""Mock stock ticker GraphQL service (Strawberry)."""

from __future__ import annotations

import strawberry
from strawberry.fastapi import GraphQLRouter


@strawberry.type
class StockTicker:
    ticker_symbol: str
    company_name: str
    last_price: float
    price_change: float
    percent_change: float
    trading_volume: int
    market_cap: float


_STOCKS: dict[str, StockTicker] = {
    "AAPL": StockTicker(
        ticker_symbol="AAPL",
        company_name="Apple Inc.",
        last_price=198.50,
        price_change=2.35,
        percent_change=1.2,
        trading_volume=45200000,
        market_cap=3080000000000,
    ),
    "MSFT": StockTicker(
        ticker_symbol="MSFT",
        company_name="Microsoft Corporation",
        last_price=415.20,
        price_change=-1.80,
        percent_change=-0.43,
        trading_volume=22100000,
        market_cap=3100000000000,
    ),
}


@strawberry.type
class Query:
    @strawberry.field
    def stock(self, symbol: str) -> StockTicker | None:
        return _STOCKS.get(symbol.upper())

    @strawberry.field
    def all_stocks(self) -> list[StockTicker]:
        return list(_STOCKS.values())


schema = strawberry.Schema(query=Query)
graphql_router = GraphQLRouter(schema)
