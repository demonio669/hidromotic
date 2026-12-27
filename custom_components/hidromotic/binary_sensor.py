"""Binary sensor platform for Hidromotic tanks, physical inputs, and system blocks."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from homeassistant.components.binary_sensor import (
    BinarySensorEntity,
)
from homeassistant.components.binary_sensor.const import BinarySensorDeviceClass
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import HidromoticConfigEntry
from .const import CONNECTION_TYPE_CLOUD
from .coordinator import HidromoticCoordinator
from .entity_helpers import hidromotic_device_info, output_is_available

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: HidromoticConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Hidromotic binary sensors from a config entry."""
    coordinator = entry.runtime_data

    entities: list[BinarySensorEntity] = [
        HidromoticExternalPauseBinarySensor(coordinator, entry),
        HidromoticRainBlockedBinarySensor(coordinator, entry),
        HidromoticCloudConfigErrorBinarySensor(coordinator, entry),
    ]

    added_tanks: set[int] = set()
    added_inputs: set[int] = set()

    @callback
    def async_add_binary_sensors() -> None:
        """Add sensors for newly discovered tanks and physical inputs."""
        new_entities: list[BinarySensorEntity] = []

        tanks = coordinator.get_tanks()
        for tank_id, _tank_data in tanks.items():
            if tank_id not in added_tanks:
                added_tanks.add(tank_id)

        inputs = coordinator.client.data.get("inputs", {})
        for input_id, input_data in inputs.items():
            if input_id not in added_inputs and input_data.get("tipo", 0) != 0:
                added_inputs.add(input_id)
                new_entities.append(
                    HidromoticPhysicalInputSensor(
                        coordinator, entry, input_id, input_data
                    )
                )

        if new_entities:
            async_add_entities(new_entities)

    async_add_entities(entities)
    async_add_binary_sensors()
    entry.async_on_unload(coordinator.async_add_listener(async_add_binary_sensors))


class HidromoticExternalPauseBinarySensor(
    CoordinatorEntity[HidromoticCoordinator], BinarySensorEntity
):
    """Binary sensor for external pause status."""

    _attr_has_entity_name = True
    _attr_device_class = BinarySensorDeviceClass.PROBLEM
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(
        self, coordinator: HidromoticCoordinator, entry: HidromoticConfigEntry
    ) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_external_pause"
        self._attr_name = "Pausa Externa"
        self._attr_translation_key = "external_pause"
        self._attr_device_info = hidromotic_device_info(coordinator, entry)

    @property
    def is_on(self) -> bool:
        """Retorna True si hay una pausa externa activa en la bomba."""
        return self.coordinator.get_pump().get("pausa_externa", 0) != 0


class HidromoticRainBlockedBinarySensor(
    CoordinatorEntity[HidromoticCoordinator], BinarySensorEntity
):
    """Binary sensor indicating if auto irrigation is blocked by rain."""

    _attr_has_entity_name = True
    _attr_device_class = BinarySensorDeviceClass.MOISTURE

    def __init__(
        self, coordinator: HidromoticCoordinator, entry: HidromoticConfigEntry
    ) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_rain_blocked"
        self._attr_name = "Riego Bloqueado por Lluvia"
        self._attr_translation_key = "rain_blocked"
        self._attr_device_info = hidromotic_device_info(coordinator, entry)

    @property
    def is_on(self) -> bool:
        """Retorna True si el sensor de lluvia tiene bloqueado el auto riego."""
        return self.coordinator.client.is_lluvia_bloqueado()


class HidromoticCloudConfigErrorBinarySensor(
    CoordinatorEntity[HidromoticCoordinator], BinarySensorEntity
):
    """Indicate whether the Cloud gateway rejected a configuration update."""

    _attr_has_entity_name = True
    _attr_device_class = BinarySensorDeviceClass.PROBLEM
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_name = "Error de configuración Cloud"
    _attr_translation_key = "cloud_config_error"

    def __init__(
        self, coordinator: HidromoticCoordinator, entry: HidromoticConfigEntry
    ) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_cloud_config_error"
        self._attr_device_info = hidromotic_device_info(coordinator, entry)

    @property
    def available(self) -> bool:
        return (
            self.coordinator.client.connection_type == CONNECTION_TYPE_CLOUD
            and super().available
        )

    @property
    def is_on(self) -> bool:
        return bool(self.coordinator.client.data.get("config_error"))

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        error = self.coordinator.client.data.get("config_error")
        return error if isinstance(error, dict) else {}


class HidromoticTankBaseBinarySensor(
    CoordinatorEntity[HidromoticCoordinator], BinarySensorEntity
):
    """Base representation of a Hidromotic tank binary sensor."""

    _attr_has_entity_name = True
    _attr_device_class = BinarySensorDeviceClass.MOISTURE

    def __init__(
        self,
        coordinator: HidromoticCoordinator,
        entry: HidromoticConfigEntry,
        tank_id: int,
        tank_data: Mapping[str, Any],
        sensor_type: str,
        name_suffix: str,
    ) -> None:
        super().__init__(coordinator)
        self._tank_id = tank_id

        base_label = tank_data.get("label") or f"Tanque {tank_id + 1}"
        self._attr_unique_id = f"{entry.entry_id}_tank_{tank_id}_{sensor_type}"
        self._attr_name = f"{base_label} {name_suffix}"

        self._attr_device_info = hidromotic_device_info(coordinator, entry)

    @property
    def available(self) -> bool:
        tanks = self.coordinator.get_tanks()
        tank = tanks.get(self._tank_id)
        if tank is not None and output_is_available(tank):
            nivel = tank.get("nivel", 0xFF)
            return nivel != 0xFF and nivel not in (2, 3) and super().available
        return False


class HidromoticPhysicalInputSensor(
    CoordinatorEntity[HidromoticCoordinator], BinarySensorEntity
):
    """Representación de una entrada digital física del hardware (E1 - E4)."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: HidromoticCoordinator,
        entry: HidromoticConfigEntry,
        input_id: int,
        input_data: Mapping[str, Any],
    ) -> None:
        super().__init__(coordinator)
        self._input_id = input_id

        tipo_name = input_data.get("tipo_name", f"Entrada {input_id + 1}")
        self._attr_unique_id = f"{entry.entry_id}_input_{input_id}"
        self._attr_name = f"Entrada {input_id + 1} ({tipo_name})"
        self._attr_translation_key = "physical_input"
        self._attr_translation_placeholders = {
            "number": str(input_id + 1),
            "type": str(tipo_name),
        }

        tipo = input_data.get("tipo", 0)
        if tipo in (1, 2):
            self._attr_device_class = BinarySensorDeviceClass.MOISTURE
        elif tipo in (11, 12):
            self._attr_device_class = BinarySensorDeviceClass.PROBLEM
        else:
            self._attr_device_class = BinarySensorDeviceClass.CONNECTIVITY

        self._attr_device_info = hidromotic_device_info(coordinator, entry)

    @property
    def is_on(self) -> bool:
        inputs = self.coordinator.client.data.get("inputs", {})
        inp = inputs.get(self._input_id)
        if inp:
            return inp.get("estado", False)
        return False
