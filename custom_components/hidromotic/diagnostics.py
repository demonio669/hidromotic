"""Diagnostics support for Hidromotic."""

from __future__ import annotations

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .const import DOMAIN
from .coordinator import HidromoticCoordinator

TO_REDACT = {"password", "username", "token", "secret", "credential"}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: ConfigEntry[HidromoticCoordinator]
) -> dict[str, Any]:
    """Return diagnostic data for a config entry."""
    coordinator = entry.runtime_data
    client = coordinator.client
    return {
        "config_entry": async_redact_data(entry.as_dict(), TO_REDACT),
        "connection": {
            "type": client.connection_type,
            "connected": client.connected,
            "host": client.host if client.connection_type != "cloud" else DOMAIN,
        },
        "device": async_redact_data(client.data, TO_REDACT),
    }
