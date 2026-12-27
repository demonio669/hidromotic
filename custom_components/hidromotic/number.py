"""Number platform for Hidromotic output durations.

Este módulo crea entidades tipo 'number' ÚNICAMENTE para:
1. Ajustar el tiempo de llenado/filtrado de las Piletas en minutos.
2. Ajustar la duración de las zonas (0 a 9999 minutos).
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from homeassistant.components.number import NumberEntity
from homeassistant.const import UnitOfTime
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import HidromoticConfigEntry
from .coordinator import HidromoticCoordinator
from .entity_helpers import (
    hidromotic_device_info,
    output_is_available,
    schedule_is_available,
    update_output_entity_visibility,
)

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant,
    entry: HidromoticConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Hidromotic duration numbers from a config entry."""
    coordinator = entry.runtime_data
    added_pools: set[int] = set()
    added_zones: set[int] = set()
    added_tanks: set[int] = set()
    added_schedule_zones: set[tuple[int, int]] = set()

    @callback
    def async_add_number_entities() -> None:
        """Add duration controls for pools and irrigation zones."""
        pools = coordinator.get_pools()
        zones = coordinator.get_zones()
        tanks = coordinator.get_tanks()
        riegos = coordinator.get_riegos()
        new_entities: list[NumberEntity] = []

        # 1. Controles de tiempo para Piletas
        for pool_id, pool_data in pools.items():
            unique_id = f"{entry.entry_id}_pool_{pool_id}_duration_set"
            available = output_is_available(pool_data)
            update_output_entity_visibility(hass, "number", unique_id, available)
            if available and pool_id not in added_pools:
                added_pools.add(pool_id)
                new_entities.append(
                    HidromoticPoolDurationNumber(coordinator, entry, pool_id, pool_data)
                )

        for tank_id, tank_data in tanks.items():
            unique_id = f"{entry.entry_id}_tank_{tank_id}_duration_set"
            available = output_is_available(tank_data)
            update_output_entity_visibility(hass, "number", unique_id, available)
            if available and tank_id not in added_tanks:
                added_tanks.add(tank_id)
                new_entities.append(
                    HidromoticTankDurationNumber(coordinator, entry, tank_id, tank_data)
                )

        # 2. Controles de duración de las salidas de zona, no de los programas.
        for zone_id, zone_data in zones.items():
            unique_id = f"{entry.entry_id}_zone_{zone_id}_duration_set"
            available = output_is_available(zone_data)
            update_output_entity_visibility(hass, "number", unique_id, available)
            if available and zone_id not in added_zones:
                added_zones.add(zone_id)
                new_entities.append(
                    HidromoticZoneDurationNumber(coordinator, entry, zone_id, zone_data)
                )

        for riego_id, riego_data in riegos.items():
            zones_data = riego_data.get("zonas", {})
            for zone_index in range(len(zones_data)):
                key = f"duracion_{zone_index + 1}"
                if key not in zones_data:
                    continue
                unique_id = (
                    f"{entry.entry_id}_riego_{riego_id}_zone_{zone_index}_duration_set"
                )
                available = (
                    schedule_is_available(riego_data)
                    and output_is_available(zones.get(zone_index))
                    and zones_data[key] > 0
                )
                update_output_entity_visibility(hass, "number", unique_id, available)
                if available and (riego_id, zone_index) not in added_schedule_zones:
                    added_schedule_zones.add((riego_id, zone_index))
                    new_entities.append(
                        HidromoticScheduleZoneDurationNumber(
                            coordinator,
                            entry,
                            riego_id,
                            zone_index,
                            riego_data,
                        )
                    )

        if new_entities:
            async_add_entities(new_entities)

    async_add_number_entities()
    entry.async_on_unload(coordinator.async_add_listener(async_add_number_entities))


class HidromoticPoolDurationNumber(
    CoordinatorEntity[HidromoticCoordinator], NumberEntity
):
    """Control numérico para ajustar la duración de la pileta/piscina."""

    _attr_has_entity_name = True
    _attr_native_unit_of_measurement = UnitOfTime.MINUTES
    _attr_native_min_value = 1
    _attr_native_max_value = 9999
    _attr_native_step = 1
    _attr_icon = "mdi:timer-cog"

    def __init__(
        self,
        coordinator: HidromoticCoordinator,
        entry: HidromoticConfigEntry,
        pool_id: int,
        pool_data: Mapping[str, Any],
    ) -> None:
        super().__init__(coordinator)
        self._pool_id = pool_id

        self._attr_unique_id = f"{entry.entry_id}_pool_{pool_id}_duration_set"
        base_label = pool_data.get("label") or f"Piscina {pool_id + 1}"
        self._attr_name = f"{base_label} Tiempo de Llenado"
        self._attr_translation_key = "pool_duration"
        self._attr_translation_placeholders = {"label": str(base_label)}

        self._attr_device_info = hidromotic_device_info(coordinator, entry)

    @property
    def available(self) -> bool:
        pools = self.coordinator.get_pools()
        pool = pools.get(self._pool_id)
        if not output_is_available(pool):
            return False
        return super().available

    @property
    def native_value(self) -> float | None:
        pool = self.coordinator.get_pools().get(self._pool_id)
        if pool:
            return float(pool.get("duracion", 0))
        return None

    async def async_set_native_value(self, value: float) -> None:
        minutes = int(value)
        await self.coordinator.client.set_output_duration(
            "pools", self._pool_id, minutes
        )


class HidromoticZoneDurationNumber(
    CoordinatorEntity[HidromoticCoordinator], NumberEntity
):
    """Control numérico para ajustar la duración de una salida de zona."""

    _attr_has_entity_name = True
    _attr_native_unit_of_measurement = UnitOfTime.MINUTES
    _attr_native_min_value = 0
    _attr_native_max_value = 9999
    _attr_native_step = 1
    _attr_icon = "mdi:sprinkler-variant"

    def __init__(
        self,
        coordinator: HidromoticCoordinator,
        entry: HidromoticConfigEntry,
        zone_id: int,
        zone_data: Mapping[str, Any],
    ) -> None:
        super().__init__(coordinator)
        self._zone_id = zone_id

        zone_label = zone_data.get("label") or str(zone_id + 1)
        entity_name = (
            zone_label
            if zone_label.casefold().startswith("zona ")
            else f"Zona {zone_label}"
        )
        self._attr_unique_id = f"{entry.entry_id}_zone_{zone_id}_duration_set"
        self._attr_name = f"{entity_name} Duración"
        self._attr_translation_key = "zone_duration"
        self._attr_translation_placeholders = {"label": entity_name}

        self._attr_device_info = hidromotic_device_info(coordinator, entry)

    @property
    def available(self) -> bool:
        zones = self.coordinator.get_zones()
        zone = zones.get(self._zone_id)
        if not output_is_available(zone):
            return False
        return super().available

    @property
    def native_value(self) -> float | None:
        zone = self.coordinator.get_zones().get(self._zone_id)
        if zone is None:
            return None
        return float(zone.get("duracion", 0))

    async def async_set_native_value(self, value: float) -> None:
        minutes = int(value)
        await self.coordinator.client.set_output_duration(
            "zones", self._zone_id, minutes
        )


class HidromoticTankDurationNumber(
    CoordinatorEntity[HidromoticCoordinator], NumberEntity
):
    """Control numérico para ajustar el tiempo de llenado del tanque."""

    _attr_has_entity_name = True
    _attr_native_unit_of_measurement = UnitOfTime.MINUTES
    _attr_native_min_value = 1
    _attr_native_max_value = 9999
    _attr_native_step = 1
    _attr_icon = "mdi:timer-cog"

    def __init__(
        self,
        coordinator: HidromoticCoordinator,
        entry: HidromoticConfigEntry,
        tank_id: int,
        tank_data: Mapping[str, Any],
    ) -> None:
        super().__init__(coordinator)
        self._tank_id = tank_id
        self._attr_unique_id = f"{entry.entry_id}_tank_{tank_id}_duration_set"
        base_label = tank_data.get("label") or f"Tanque {tank_id + 1}"
        self._attr_name = f"{base_label} Tiempo de Llenado"
        self._attr_translation_key = "tank_duration"
        self._attr_translation_placeholders = {"label": str(base_label)}
        self._attr_device_info = hidromotic_device_info(coordinator, entry)

    @property
    def available(self) -> bool:
        tank = self.coordinator.get_tanks().get(self._tank_id)
        return output_is_available(tank) and super().available

    @property
    def native_value(self) -> float | None:
        tank = self.coordinator.get_tanks().get(self._tank_id)
        if tank is None:
            return None
        return float(tank.get("duracion", 0))

    async def async_set_native_value(self, value: float) -> None:
        await self.coordinator.client.set_output_duration(
            "tanks", self._tank_id, int(value)
        )


class HidromoticScheduleZoneDurationNumber(
    CoordinatorEntity[HidromoticCoordinator], NumberEntity
):
    """Adjust the duration of one zone in an irrigation schedule."""

    _attr_has_entity_name = True
    _attr_native_unit_of_measurement = UnitOfTime.MINUTES
    _attr_native_min_value = 0
    _attr_native_max_value = 9999
    _attr_native_step = 1
    _attr_icon = "mdi:timer-cog-outline"

    def __init__(
        self,
        coordinator: HidromoticCoordinator,
        entry: HidromoticConfigEntry,
        riego_id: int,
        zone_index: int,
        riego_data: Mapping[str, Any],
    ) -> None:
        super().__init__(coordinator)
        self._riego_id = riego_id
        self._zone_index = zone_index
        self._attr_unique_id = (
            f"{entry.entry_id}_riego_{riego_id}_zone_{zone_index}_duration_set"
        )
        schedule_label = riego_data.get("label") or f"Riego {riego_id + 1}"
        zone = coordinator.get_zones().get(zone_index)
        zone_label = zone.get("label") if zone else None
        fallback_label = f"Zona {zone_index + 1}"
        if (
            not isinstance(zone_label, str)
            or not zone_label.strip()
            or zone_label.casefold().strip() == fallback_label.casefold()
        ):
            zone_label = fallback_label
        self._attr_name = f"{schedule_label} - {zone_label} Duración"
        self._attr_translation_key = "schedule_zone_duration"
        self._attr_translation_placeholders = {
            "label": str(schedule_label),
            "zone": str(zone_label),
        }
        self._attr_device_info = hidromotic_device_info(coordinator, entry)

    @property
    def available(self) -> bool:
        schedule = self.coordinator.get_riegos().get(self._riego_id)
        zone = self.coordinator.get_zones().get(self._zone_index)
        return (
            schedule_is_available(schedule)
            and output_is_available(zone)
            and bool(
                isinstance(schedule, Mapping)
                and schedule.get("zonas", {}).get(f"duracion_{self._zone_index + 1}", 0)
                > 0
            )
            and super().available
        )

    @property
    def native_value(self) -> float | None:
        schedule = self.coordinator.get_riegos().get(self._riego_id)
        if schedule is None:
            return None
        value = schedule.get("zonas", {}).get(f"duracion_{self._zone_index + 1}")
        return float(value) if isinstance(value, (int, float)) else None

    async def async_set_native_value(self, value: float) -> None:
        await self.coordinator.async_set_riego_zone_duration(
            self._riego_id, self._zone_index, int(value)
        )
