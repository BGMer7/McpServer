"""Tool filtering middleware for per-agent access control."""

import contextvars
from typing import Optional

from config import Config, get_allowed_tools

# Context variable to store current role for the request
current_role: contextvars.ContextVar[Optional[str]] = contextvars.ContextVar(
    "current_role", default=None
)


class ToolFilter:
    """
    Tool filter that enforces role-based access control.

    Usage:
        # Set role at request start
        token = ToolFilter.set_role("stock-analyst")

        # Later, filter tools
        filtered = ToolFilter.filter_tools(all_tools, config)

        # Reset on request end
        token.reset()
    """

    @staticmethod
    def set_role(role: str) -> contextvars.Token:
        """Set the current role for this request context."""
        return current_role.set(role)

    @staticmethod
    def get_role() -> Optional[str]:
        """Get the current role from context."""
        return current_role.get()

    @staticmethod
    def filter_tools(
        all_tools: list[dict], config: Config, role: Optional[str] = None
    ) -> list[dict]:
        """
        Filter tools based on role configuration.

        Args:
            all_tools: List of all available tool definitions
            config: Role configuration
            role: Role to filter by (uses context if not provided)

        Returns:
            Filtered list of tools accessible to the role
        """
        if role is None:
            role = current_role.get()

        if not role:
            # No role specified - return empty list (secure default)
            return []

        allowed = get_allowed_tools(config, role)

        if allowed is None:
            # Unknown role - return empty list
            return []

        if allowed == "*":
            # Wildcard - all tools allowed
            return all_tools

        # Filter by allowed tool names
        tool_names = {t["name"] for t in all_tools}
        allowed_set = set(allowed) & tool_names  # Only include tools that exist

        return [t for t in all_tools if t["name"] in allowed_set]

    @staticmethod
    def is_tool_allowed(tool_name: str, config: Config, role: Optional[str] = None) -> bool:
        """
        Check if a specific tool is allowed for the given role.

        Args:
            tool_name: Name of the tool to check
            config: Role configuration
            role: Role to check (uses context if not provided)

        Returns:
            True if tool is allowed, False otherwise
        """
        if role is None:
            role = current_role.get()

        if not role:
            return False

        allowed = get_allowed_tools(config, role)

        if allowed is None:
            return False

        if allowed == "*":
            return True

        return tool_name in allowed
