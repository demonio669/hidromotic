"""Tests for Hidromotic diagnostics."""

import unittest
from unittest.mock import MagicMock

from custom_components.hidromotic.diagnostics import (
    async_get_config_entry_diagnostics,
)


class HidromoticDiagnosticsTests(unittest.IsolatedAsyncioTestCase):
    async def test_diagnostics_redact_credentials(self) -> None:
        coordinator = MagicMock()
        coordinator.client.connection_type = "cloud"
        coordinator.client.connected = True
        coordinator.client.host = "hidromotic.com"
        coordinator.client.data = {
            "device_id": "CHI/ABC123",
            "config_error": {"token": "secret-token"},
        }
        entry = MagicMock()
        entry.runtime_data = coordinator
        entry.as_dict.return_value = {
            "entry_id": "entry-1",
            "data": {"username": "account", "password": "secret"},
        }

        result = await async_get_config_entry_diagnostics(MagicMock(), entry)

        self.assertEqual(result["connection"]["type"], "cloud")
        self.assertTrue(result["connection"]["connected"])
        self.assertEqual(result["config_entry"]["data"]["password"], "**REDACTED**")
        self.assertEqual(result["device"]["config_error"]["token"], "**REDACTED**")
