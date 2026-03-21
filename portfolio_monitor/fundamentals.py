from __future__ import annotations

from typing import Any

import yfinance as yf


def _pick_text(record: dict[str, Any], *keys: str, default: str = "") -> str:
    for key in keys:
        value = record.get(key)
        if value not in (None, ""):
            return str(value).strip()
    return default


def _to_float(value: Any, default: float = 0.0) -> float:
    if value in (None, ""):
        return default
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _to_yahoo_symbol(holding: dict[str, Any]) -> str:
    trading_symbol = _pick_text(holding, "tradingsymbol", "stock", "symbol")
    exchange = _pick_text(holding, "exchange").upper()
    if not trading_symbol:
        return ""
    if "." in trading_symbol:
        return trading_symbol
    if exchange == "NSE":
        return f"{trading_symbol}.NS"
    if exchange == "BSE":
        return f"{trading_symbol}.BO"
    return trading_symbol


def _extract_recent_news(stock: yf.Ticker) -> str:
    try:
        news = stock.news
    except Exception:
        return "No recent news available."
    if not isinstance(news, list) or not news:
        return "No recent news available."
    first = news[0]
    if isinstance(first, dict):
        title = first.get("title")
        if title:
            return str(title)
    return "No recent news available."


def _fetch_symbol_fundamentals(yahoo_symbol: str) -> dict[str, Any]:
    try:
        stock = yf.Ticker(yahoo_symbol)
        try:
            info = stock.info or {}
        except Exception:
            info = {}

        def get_num(*keys: str, default: float = 0.0) -> float:
            for key in keys:
                if key in info and info.get(key) is not None:
                    return _to_float(info.get(key), default)
            return default

        return {
            "yahoo_symbol": yahoo_symbol,
            "current_price": get_num("currentPrice", "regularMarketPrice", "previousClose"),
            "pe_ratio": get_num("trailingPE"),
            "forward_pe": get_num("forwardPE"),
            "peg_ratio": get_num("pegRatio"),
            "dividend_yield": get_num("dividendYield") * 100,
            "roe": get_num("returnOnEquity") * 100,
            "debt_to_equity": get_num("debtToEquity"),
            "sector": _pick_text(info, "sector"),
            "industry": _pick_text(info, "industry"),
            "market_cap": get_num("marketCap"),
            "recommendation": _pick_text(info, "recommendationKey", default="none"),
            "recent_news": _extract_recent_news(stock),
            "fundamentals_source": "yahoo_finance",
        }
    except Exception as exc:
        return {
            "yahoo_symbol": yahoo_symbol,
            "fundamentals_source": "yahoo_finance",
            "fundamentals_error": str(exc),
        }


def enrich_holdings(holdings: list[dict[str, Any]]) -> list[dict[str, Any]]:
    enriched: list[dict[str, Any]] = []
    cache: dict[str, dict[str, Any]] = {}
    for holding in holdings:
        normalized = holding if isinstance(holding, dict) else {}
        yahoo_symbol = _to_yahoo_symbol(normalized)
        fundamentals = {}
        if yahoo_symbol:
            if yahoo_symbol not in cache:
                cache[yahoo_symbol] = _fetch_symbol_fundamentals(yahoo_symbol)
            fundamentals = cache[yahoo_symbol]
        merged = dict(normalized)
        merged.update(fundamentals)
        if yahoo_symbol:
            merged["yahoo_symbol"] = yahoo_symbol
        enriched.append(merged)
    return enriched
