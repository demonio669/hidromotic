"""Button platform for Hidromotic device actions (Reboot)."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.components.button.const import ButtonDeviceClass
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import HidromoticConfigEntry
from .coordinator import HidromoticCoordinator
from .entity_helpers import hidromotic_device_info

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant,
    entry: HidromoticConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Hidromotic button entities."""
    coordinator = entry.runtime_data
    async_add_entities(
        [
            HidromoticRebootButton(coordinator, entry),
            HidromoticRefreshButton(coordinator, entry),
        ]
    )


class HidromoticRebootButton(CoordinatorEntity[HidromoticCoordinator], ButtonEntity):
    """Entidad de botón para reiniciar la controladora Hidromotic."""

    _attr_has_entity_name = True
    _attr_device_class = ButtonDeviceClass.RESTART
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_icon = "mdi:restart"

    def __init__(
        self,
        coordinator: HidromoticCoordinator,
        entry: HidromoticConfigEntry,
    ) -> None:
        """Inicializa el botón de reinicio."""
        super().__init__(coordinator)

        self._attr_unique_id = f"{entry.entry_id}_reboot_button"
        self._attr_name = "Reiniciar Dispositivo"
        self._attr_translation_key = "reboot"

        self._attr_device_info = hidromotic_device_info(coordinator, entry)

    async def async_press(self) -> None:
        """Ejecuta la acción de reinicio al presionar el botón."""
        await self.coordinator.client.reboot_device()


class HidromoticRefreshButton(CoordinatorEntity[HidromoticCoordinator], ButtonEntity):
    """Request a fresh snapshot without rebooting the controller."""

    _attr_has_entity_name = True
    _attr_name = "Resincronizar"
    _attr_translation_key = "refresh"
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_icon = "mdi:refresh"

    def __init__(
        self,
        coordinator: HidromoticCoordinator,
        entry: HidromoticConfigEntry,
    ) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_refresh_button"
        self._attr_device_info = hidromotic_device_info(coordinator, entry)

    async def async_press(self) -> None:
        await self.coordinator.async_refresh_data()
