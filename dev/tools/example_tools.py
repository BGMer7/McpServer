"""Example tools for demonstration - simulates backend microservice calls."""

import random
import time
from datetime import datetime, timedelta
from typing import Any


def search_stock(keyword: str) -> dict[str, Any]:
    """
    Search A-stock company by keyword.

    Args:
        keyword: Stock name or code, e.g. "招商银行" or "600036"

    Returns:
        dict with stocks list, each containing symbol, name, market, sector
    """
    # Mock data
    mock_db = {
        "招商银行": {"symbol": "600036", "name": "招商银行", "market": "SH", "sector": "银行"},
        "工商银行": {"symbol": "601398", "name": "工商银行", "market": "SH", "sector": "银行"},
        "中国平安": {"symbol": "601318", "name": "中国平安", "market": "SH", "sector": "保险"},
        "万科A": {"symbol": "000002", "name": "万科A", "market": "SZ", "sector": "房地产"},
        "宁德时代": {"symbol": "300750", "name": "宁德时代", "market": "SZ", "sector": "新能源"},
    }

    results = []
    keyword_upper = keyword.upper()
    for name, info in mock_db.items():
        if keyword_upper in name or keyword_upper in info["symbol"]:
            results.append(info)

    return {
        "stocks": results if results else [],
        "count": len(results),
        "timestamp": datetime.now().isoformat(),
    }


def get_price(symbol: str) -> dict[str, Any]:
    """
    Get real-time price for a stock.

    Args:
        symbol: A-stock code, e.g. "600036"

    Returns:
        dict with price, change_pct, volume, timestamp
    """
    base_price = 50.0 + random.random() * 100
    change = (random.random() - 0.5) * 10

    return {
        "symbol": symbol,
        "price": round(base_price, 2),
        "change_pct": round(change, 2),
        "volume": random.randint(1_000_000, 100_000_000),
        "timestamp": datetime.now().isoformat(),
    }


def get_kline(symbol: str, days: int = 30) -> dict[str, Any]:
    """
    Get historical kline data.

    Args:
        symbol: A-stock code
        days: Number of days to fetch

    Returns:
        dict with kline data array
    """
    data = []
    base_price = 50.0 + random.random() * 100

    for i in range(days):
        date = (datetime.now() - timedelta(days=days - i)).strftime("%Y-%m-%d")
        open_price = base_price + random.uniform(-5, 5)
        close_price = base_price + random.uniform(-5, 5)
        high = max(open_price, close_price) + random.uniform(0, 2)
        low = min(open_price, close_price) - random.uniform(0, 2)
        volume = random.randint(1_000_000, 50_000_000)

        data.append({
            "date": date,
            "open": round(open_price, 2),
            "close": round(close_price, 2),
            "high": round(high, 2),
            "low": round(low, 2),
            "volume": volume,
        })

    return {
        "symbol": symbol,
        "data": data,
        "count": len(data),
    }


def send_order(symbol: str, direction: str, quantity: int, price: float) -> dict[str, Any]:
    """
    Send stock buy/sell order.

    Args:
        symbol: Stock code
        direction: "buy" or "sell"
        quantity: Number of shares
        price: Order price

    Returns:
        dict with order_id, status, timestamp
    """
    if direction not in ("buy", "sell"):
        raise ValueError(f"Invalid direction: {direction}. Must be 'buy' or 'sell'.")

    return {
        "order_id": f"ORD{int(time.time() * 1000)}",
        "symbol": symbol,
        "direction": direction,
        "quantity": quantity,
        "price": price,
        "status": "pending",
        "timestamp": datetime.now().isoformat(),
    }


def cancel_order(order_id: str) -> dict[str, Any]:
    """
    Cancel an existing order.

    Args:
        order_id: Order ID to cancel

    Returns:
        dict with cancellation result
    """
    return {
        "order_id": order_id,
        "status": "cancelled",
        "timestamp": datetime.now().isoformat(),
    }


def get_position(symbol: str | None = None) -> dict[str, Any]:
    """
    Get current positions.

    Args:
        symbol: Optional stock code to filter positions

    Returns:
        dict with positions list
    """
    mock_positions = [
        {"symbol": "600036", "name": "招商银行", "quantity": 1000, "avg_cost": 35.50, "current_price": 38.20},
        {"symbol": "601318", "name": "中国平安", "quantity": 500, "avg_cost": 45.00, "current_price": 43.80},
        {"symbol": "300750", "name": "宁德时代", "quantity": 200, "avg_cost": 180.00, "current_price": 195.50},
    ]

    if symbol:
        mock_positions = [p for p in mock_positions if p["symbol"] == symbol]

    return {
        "positions": mock_positions,
        "count": len(mock_positions),
        "timestamp": datetime.now().isoformat(),
    }


def get_exposure() -> dict[str, Any]:
    """
    Get risk exposure data.

    Returns:
        dict with exposure metrics
    """
    return {
        "total_exposure": random.uniform(500000, 2000000),
        "long_exposure": random.uniform(400000, 1500000),
        "short_exposure": random.uniform(100000, 500000),
        "net_exposure": random.uniform(300000, 1000000),
        "var_95": round(random.uniform(50000, 150000), 2),
        "timestamp": datetime.now().isoformat(),
    }


def get_alert(level: str | None = None) -> dict[str, Any]:
    """
    Get risk alerts.

    Args:
        level: Filter by alert level ("info", "warning", "critical")

    Returns:
        dict with alerts list
    """
    mock_alerts = [
        {"id": "ALT001", "level": "warning", "message": "Position concentration exceeds threshold", "timestamp": datetime.now().isoformat()},
        {"id": "ALT002", "level": "info", "message": "Daily loss limit at 80%", "timestamp": datetime.now().isoformat()},
        {"id": "ALT003", "level": "critical", "message": "VaR limit breached", "timestamp": datetime.now().isoformat()},
    ]

    if level:
        mock_alerts = [a for a in mock_alerts if a["level"] == level]

    return {
        "alerts": mock_alerts,
        "count": len(mock_alerts),
        "timestamp": datetime.now().isoformat(),
    }
