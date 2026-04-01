"""
FastMCP Gateway - Main entry point.

A MCP server that wraps microservice interfaces with per-agent tool filtering.
"""

import json
import os
from pathlib import Path
from typing import Any

from fastmcp import FastMCP
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse

from config import Config, load_config
from middleware.tool_filter import ToolFilter
from tools.example_tools import (
    get_alert as _get_alert,
    get_exposure as _get_exposure,
    get_kline as _get_kline,
    get_position as _get_position,
    get_price as _get_price,
    search_stock as _search_stock,
    send_order as _send_order,
    cancel_order as _cancel_order,
)


# Global config
_config: Config | None = None
# Cached tools - populated at startup
_tools_cache: dict | None = None


def get_config() -> Config:
    """Get or load configuration."""
    global _config
    if _config is None:
        config_path = os.environ.get("MCP_CONFIG_PATH", "config.yaml")
        _config = load_config(config_path)
    return _config


def create_mcp_server() -> FastMCP:
    """Create and configure the FastMCP server."""
    mcp = FastMCP(
        name="mcp-gateway",
        instructions="MCP Gateway Server with per-agent tool filtering. "
        "Pass X-Agent-Role header to identify the agent role.",
    )

    # Register all tools
    @mcp.tool()
    def search_stock(keyword: str) -> dict:
        """Search A-stock company by keyword.

        Args:
            keyword: Stock name or code, e.g. "招商银行" or "600036"

        Returns:
            dict with stocks list, each containing symbol, name, market, sector
        """
        return _search_stock(keyword)

    @mcp.tool()
    def get_price(symbol: str) -> dict:
        """Get real-time price for a stock.

        Args:
            symbol: A-stock code, e.g. "600036"

        Returns:
            dict with price, change_pct, volume, timestamp
        """
        return _get_price(symbol)

    @mcp.tool()
    def get_kline(symbol: str, days: int = 30) -> dict:
        """Get historical kline data.

        Args:
            symbol: A-stock code
            days: Number of days to fetch (default 30)

        Returns:
            dict with kline data array
        """
        return _get_kline(symbol, days)

    @mcp.tool()
    def send_order(symbol: str, direction: str, quantity: int, price: float) -> dict:
        """Send stock buy/sell order.

        Args:
            symbol: Stock code
            direction: "buy" or "sell"
            quantity: Number of shares
            price: Order price

        Returns:
            dict with order_id, status, timestamp
        """
        return _send_order(symbol, direction, quantity, price)

    @mcp.tool()
    def cancel_order(order_id: str) -> dict:
        """Cancel an existing order.

        Args:
            order_id: Order ID to cancel

        Returns:
            dict with cancellation result
        """
        return _cancel_order(order_id)

    @mcp.tool()
    def get_position(symbol: str | None = None) -> dict:
        """Get current positions.

        Args:
            symbol: Optional stock code to filter positions

        Returns:
            dict with positions list
        """
        return _get_position(symbol)

    @mcp.tool()
    def get_exposure() -> dict:
        """Get risk exposure data.

        Returns:
            dict with exposure metrics
        """
        return _get_exposure()

    @mcp.tool()
    def get_alert(level: str | None = None) -> dict:
        """Get risk alerts.

        Args:
            level: Filter by alert level ("info", "warning", "critical")

        Returns:
            dict with alerts list
        """
        return _get_alert(level)

    return mcp


# Create the MCP server instance
mcp = create_mcp_server()


def get_all_tools_sync() -> dict:
    """Get cached tools synchronously (for middleware access)."""
    global _tools_cache
    return _tools_cache


async def get_all_tools() -> dict:
    """Get cached tools, populating cache on first call."""
    global _tools_cache
    if _tools_cache is None:
        _tools_cache = await mcp.get_tools()
    return _tools_cache


def _build_tools_list_response(all_tools: dict, config: Config, role: str | None) -> list[dict]:
    """Build filtered tools list for response."""
    all_tools_data = []
    for _, tool in all_tools.items():
        all_tools_data.append({
            "name": tool.name,
            "description": tool.description or "",
            "inputSchema": tool.parameters,
        })

    filtered = ToolFilter.filter_tools(all_tools_data, config, role)
    return filtered


def _format_tool_result(result: list) -> list[dict]:
    """Format tool execution result for MCP response."""
    from mcp.types import TextContent, ImageContent

    content = []
    for item in result:
        if isinstance(item, TextContent):
            content.append({"type": "text", "text": item.text})
        elif isinstance(item, ImageContent):
            content.append({"type": "image", "data": item.data, "mimeType": item.mimeType})
        else:
            content.append({"type": "text", "text": str(item)})
    return content


class ToolFilterMiddleware(BaseHTTPMiddleware):
    """Middleware that filters MCP tools based on X-Agent-Role header."""

    async def dispatch(self, request: Request, call_next):
        """Process MCP requests and filter tools based on role."""
        # Only process POST requests to /mcp
        if request.url.path not in ("/mcp", "/mcp/"):
            return await call_next(request)

        if request.method != "POST":
            return await call_next(request)

        # Check role header
        role = request.headers.get("x-agent-role")
        if not role:
            return JSONResponse({
                "jsonrpc": "2.0",
                "id": None,
                "error": {"code": -32600, "message": "Missing X-Agent-Role header"},
            }, status_code=400)

        config = get_config()

        try:
            body = await request.body()
            body_json = json.loads(body)
        except json.JSONDecodeError:
            return JSONResponse({
                "jsonrpc": "2.0",
                "id": None,
                "error": {"code": -32700, "message": "Parse error"},
            }, status_code=400)

        method = body_json.get("method", "")
        request_id = body_json.get("id")
        params = body_json.get("params", {})

        # Handle initialize - required for MCP handshake
        if method == "initialize":
            return JSONResponse({
                "jsonrpc": "2.0",
                "id": request_id,
                "result": {
                    "protocolVersion": "2024-11-05",
                    "capabilities": {
                        "tools": {},
                    },
                    "serverInfo": {
                        "name": "mcp-gateway",
                        "version": "0.1.0",
                    },
                },
            })

        # Handle tools/list - filter by role
        if method == "tools/list":
            all_tools = await get_all_tools()
            filtered = _build_tools_list_response(all_tools, config, role)

            return JSONResponse({
                "jsonrpc": "2.0",
                "id": request_id,
                "result": {"tools": filtered},
            })

        # Handle tools/call - check permission
        if method == "tools/call":
            tool_name = params.get("name", "")
            arguments = params.get("arguments", {})

            # Verify permission
            if not ToolFilter.is_tool_allowed(tool_name, config, role):
                return JSONResponse({
                    "jsonrpc": "2.0",
                    "id": request_id,
                    "error": {
                        "code": -32601,
                        "message": f"Tool '{tool_name}' not permitted for role '{role}'",
                        "data": {"tool": tool_name, "role": role},
                    },
                })

            # Execute tool
            all_tools = await get_all_tools()
            if tool_name not in all_tools:
                return JSONResponse({
                    "jsonrpc": "2.0",
                    "id": request_id,
                    "error": {
                        "code": -32601,
                        "message": f"Tool '{tool_name}' not found",
                    },
                })

            tool = all_tools[tool_name]
            result = await tool.run(arguments)
            content = _format_tool_result(result)

            return JSONResponse({
                "jsonrpc": "2.0",
                "id": request_id,
                "result": {
                    "content": content,
                    "isError": False,
                },
            })

        # For all other methods, pass through to FastMCP
        return await call_next(request)


# Build the app by wrapping FastMCP's ASGI app with our middleware
app = ToolFilterMiddleware(mcp.streamable_http_app())


async def startup():
    """Initialize cached tools at startup."""
    global _tools_cache
    _tools_cache = await mcp.get_tools()


if __name__ == "__main__":
    import uvicorn

    # Pre-populate tools cache
    import asyncio
    asyncio.run(startup())

    uvicorn.run(
        app,
        host=os.environ.get("MCP_HOST", "0.0.0.0"),
        port=int(os.environ.get("MCP_PORT", "8000")),
    )
