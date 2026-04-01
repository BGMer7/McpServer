"""Configuration management for MCP Gateway."""

from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel


class RoleConfig(BaseModel):
    allowed_tools: list[str] | str  # str = "*" means all tools


class Config(BaseModel):
    roles: dict[str, RoleConfig]


def load_config(config_path: str | Path | None = None) -> Config:
    """Load role configuration from YAML file."""
    if config_path is None:
        config_path = Path(__file__).parent / "config.yaml"

    config_path = Path(config_path)
    if not config_path.exists():
        raise FileNotFoundError(f"Config file not found: {config_path}")

    with open(config_path, encoding="utf-8") as f:
        data = yaml.safe_load(f)

    return Config(**data)


def get_allowed_tools(config: Config, role: str) -> list[str] | None:
    """
    Get allowed tools for a role.

    Returns:
        - list of tool names if role exists
        - None if role not found (will return empty tools list)
    """
    if role not in config.roles:
        return None

    role_config = config.roles[role]
    if role_config.allowed_tools == "*":
        return "*"  # wildcard - all tools allowed

    return role_config.allowed_tools
