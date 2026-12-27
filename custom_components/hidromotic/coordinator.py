"""DataUpdateCoordinator for Hidromotic."""

from __future__ import annotations

import asyncio
import contextlib
import logging
from collections.abc import Callable

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator

from .client import HidromoticClient
from .const import DOMAIN, INITIAL_DATA_WAIT_SECONDS
from .models import HidromoticData, OutputData, PumpData

_LOGGER = logging.getLogger(__name__)


class HidromoticCoordinator(DataUpdateCoordinator[HidromoticData]):
    """Coordinator for Hidromotic device."""

    def __init__(
        self,
        hass: HomeAssistant,
        client: HidromoticClient,
        config_entry: ConfigEntry,
        integration_version: str | None = None,
    ) -> None:
        """Initialize the coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=None,
            config_entry=config_entry,
        )
        self.client = client
        self.integration_version = integration_version
        self._remove_callback: Callable[[], None] | None = None
        self._has_received_initial_data = False

    async def async_setup(self) -> bool:
        """Configura callbacks e inicia la conexión."""
        self._remove_callback = self.client.register_callback(self._on_data_update)

        if not await self.client.connect():
            return False

        try:
            await asyncio.wait_for(
                asyncio.gather(
                    self.client.data_ready.wait(),
                    self.client.device_id_ready.wait(),
                ),
                timeout=INITIAL_DATA_WAIT_SECONDS,
            )
        except TimeoutError:
            _LOGGER.error("Timeout esperando configuración e ID en coordinator")
            return False

        self.async_set_updated_data(self.client.data)
        return True

    async def async_shutdown(self) -> None:
        """Shutdown the coordinator."""
        if self._remove_callback:
            with contextlib.suppress(ValueError):
                self._remove_callback()
            self._remove_callback = None

        await self.client.disconnect()

    @callback
    def _on_data_update(self, data: HidromoticData) -> None:
        """Handle data update from WebSocket."""
        if self.client.connected and self.client.data_ready.is_set():
            if self._has_received_initial_data and not self.last_update_success:
                _LOGGER.info(
                    "Connection to Hidromotic at %s restored", self.client.host
                )
            self._has_received_initial_data = True
            self.async_set_updated_data(data)
            return

        if self._has_received_initial_data and self.last_update_success:
            _LOGGER.info("Connection to Hidromotic at %s was lost", self.client.host)
            self.last_update_success = False
            self.async_update_listeners()

    async def async_set_zone_state(self, zone_id: int, on: bool) -> None:
        await self.client.set_zone_state(zone_id, on)

    async def async_set_tank_state(self, tank_id: int, on: bool) -> None:
        await self.client.set_tank_state(tank_id, on)

    async def async_set_tank_mode(self, tank_id: int, automatic: bool) -> None:
        await self.client.set_tank_mode(tank_id, automatic)

    async def async_set_pool_state(self, pool_id: int, on: bool) -> None:
        await self.client.set_pool_state(pool_id, on)

    async def async_set_manguera_state(self, manguera_id: int, on: bool) -> None:
        await self.client.set_manguera_state(manguera_id, on)

    async def async_set_ciclon_state(self, ciclon_id: int, on: bool) -> None:
        await self.client.set_ciclon_state(ciclon_id, on)

    async def async_set_riego_state(self, riego_id: int, on: bool) -> None:
        await self.client.set_riego_state(riego_id, on)

    async def async_set_riego_zone_duration(
        self, riego_id: int, zona_idx: int, duration_minutes: int
    ) -> None:
        await self.client.set_riego_zona_duration(riego_id, zona_idx, duration_minutes)

    async def async_refresh_data(self) -> None:
        await self.client.refresh()

    def get_zones(self) -> dict[int, OutputData]:
        return self.client.get_zones()

    def get_tanks(self) -> dict[int, OutputData]:
        return self.client.get_tanks()

    def get_pools(self) -> dict[int, OutputData]:
        return self.client.get_pools()

    def get_mangueras(self) -> dict[int, OutputData]:
        return self.client.get_mangueras()

    def get_ciclon(self) -> dict[int, OutputData]:
        return self.client.get_ciclon()

    def get_riegos(self) -> dict[int, OutputData]:
        return self.client.get_riegos()

    def get_pump(self) -> PumpData:
        return self.client.get_pump()
