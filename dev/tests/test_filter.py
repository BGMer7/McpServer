"""Tests for tool filtering middleware."""

import pytest

from config import Config, RoleConfig, load_config, get_allowed_tools
from middleware.tool_filter import ToolFilter, current_role


@pytest.fixture
def sample_config():
    """Create a sample configuration for testing."""
    return Config(
        roles={
            "stock-analyst": RoleConfig(allowed_tools=["search_stock", "get_price", "get_kline"]),
            "trade-executor": RoleConfig(allowed_tools=["send_order", "cancel_order", "get_position"]),
            "risk-monitor": RoleConfig(allowed_tools=["get_position", "get_exposure", "get_alert"]),
            "admin": RoleConfig(allowed_tools="*"),
        }
    )


@pytest.fixture
def all_tools():
    """Sample tool list for testing."""
    return [
        {"name": "search_stock", "description": "Search stocks"},
        {"name": "get_price", "description": "Get price"},
        {"name": "get_kline", "description": "Get kline"},
        {"name": "send_order", "description": "Send order"},
        {"name": "cancel_order", "description": "Cancel order"},
        {"name": "get_position", "description": "Get position"},
        {"name": "get_exposure", "description": "Get exposure"},
        {"name": "get_alert", "description": "Get alert"},
    ]


class TestGetAllowedTools:
    """Tests for get_allowed_tools function."""

    def test_existing_role_returns_list(self, sample_config):
        """Existing role should return its allowed tools list."""
        result = get_allowed_tools(sample_config, "stock-analyst")
        assert result == ["search_stock", "get_price", "get_kline"]

    def test_unknown_role_returns_none(self, sample_config):
        """Unknown role should return None."""
        result = get_allowed_tools(sample_config, "unknown-role")
        assert result is None

    def test_admin_wildcard(self, sample_config):
        """Admin role should return wildcard."""
        result = get_allowed_tools(sample_config, "admin")
        assert result == "*"


class TestToolFilter:
    """Tests for ToolFilter class."""

    def test_filter_by_role(self, sample_config, all_tools):
        """Should filter tools based on role."""
        result = ToolFilter.filter_tools(all_tools, sample_config, "stock-analyst")
        tool_names = {t["name"] for t in result}

        assert tool_names == {"search_stock", "get_price", "get_kline"}

    def test_trade_executor_tools(self, sample_config, all_tools):
        """Trade executor should only see trading tools."""
        result = ToolFilter.filter_tools(all_tools, sample_config, "trade-executor")
        tool_names = {t["name"] for t in result}

        assert tool_names == {"send_order", "cancel_order", "get_position"}

    def test_risk_monitor_tools(self, sample_config, all_tools):
        """Risk monitor should only see risk tools."""
        result = ToolFilter.filter_tools(all_tools, sample_config, "risk-monitor")
        tool_names = {t["name"] for t in result}

        assert tool_names == {"get_position", "get_exposure", "get_alert"}

    def test_admin_gets_all_tools(self, sample_config, all_tools):
        """Admin should see all tools."""
        result = ToolFilter.filter_tools(all_tools, sample_config, "admin")
        tool_names = {t["name"] for t in result}

        assert tool_names == {
            "search_stock", "get_price", "get_kline",
            "send_order", "cancel_order", "get_position",
            "get_exposure", "get_alert"
        }

    def test_unknown_role_returns_empty(self, sample_config, all_tools):
        """Unknown role should return empty list."""
        result = ToolFilter.filter_tools(all_tools, sample_config, "unknown")
        assert result == []

    def test_no_role_returns_empty(self, sample_config, all_tools):
        """No role specified should return empty list."""
        result = ToolFilter.filter_tools(all_tools, sample_config, None)
        assert result == []

    def test_is_tool_allowed_existing(self, sample_config):
        """is_tool_allowed should return True for allowed tool."""
        assert ToolFilter.is_tool_allowed("search_stock", sample_config, "stock-analyst") is True
        assert ToolFilter.is_tool_allowed("send_order", sample_config, "trade-executor") is True

    def test_is_tool_allowed_not_permitted(self, sample_config):
        """is_tool_allowed should return False for non-allowed tool."""
        assert ToolFilter.is_tool_allowed("send_order", sample_config, "stock-analyst") is False
        assert ToolFilter.is_tool_allowed("search_stock", sample_config, "trade-executor") is False

    def test_is_tool_allowed_unknown_role(self, sample_config):
        """is_tool_allowed should return False for unknown role."""
        assert ToolFilter.is_tool_allowed("search_stock", sample_config, "unknown") is False

    def test_is_tool_allowed_admin_wildcard(self, sample_config):
        """Admin should be allowed any tool."""
        assert ToolFilter.is_tool_allowed("search_stock", sample_config, "admin") is True
        assert ToolFilter.is_tool_allowed("send_order", sample_config, "admin") is True


class TestContextVariable:
    """Tests for context variable role storage."""

    def test_set_and_get_role(self):
        """Should store and retrieve role via context."""
        token = ToolFilter.set_role("stock-analyst")
        try:
            assert ToolFilter.get_role() == "stock-analyst"
        finally:
            current_role.reset(token)

    def test_role_isolated_between_calls(self):
        """Role should be isolated between async calls."""
        from middleware.tool_filter import current_role

        captured_roles = []

        def capture_role():
            captured_roles.append(ToolFilter.get_role())

        # Simulate nested context usage
        token1 = ToolFilter.set_role("stock-analyst")
        capture_role()  # Should be stock-analyst
        token2 = ToolFilter.set_role("trade-executor")
        capture_role()  # Should be trade-executor
        current_role.reset(token2)
        capture_role()  # Should be stock-analyst again
        current_role.reset(token1)

        assert captured_roles == ["stock-analyst", "trade-executor", "stock-analyst"]
