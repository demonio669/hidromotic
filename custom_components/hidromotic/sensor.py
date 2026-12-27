"""Sensor platform for Hidromotic tanks, pump, and system diagnostics."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.const import (
    PERCENTAGE,
    EntityCategory,
    UnitOfInformation,
    UnitOfTime,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import HidromoticConfigEntry
from .const import (
    CONNECTION_TYPE_CLOUD,
    PUMP_NO_WATER,
    PUMP_OFF,
    PUMP_ON,
    PUMP_RECOVERY,
    TANK_EMPTY,
    TANK_FULL,
    TANK_MEDIUM,
)
from .coordinator import HidromoticCoordinator
from .entity_helpers import (
    hidromotic_device_info,
    output_is_available,
    update_output_entity_visibility,
)

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: HidromoticConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Hidromotic sensors from a config entry."""
    coordinator = entry.runtime_data

    entities: list[SensorEntity] = [
        HidromoticPumpSensor(coordinator, entry),
        HidromoticPumpMarchaSensor(coordinator, entry),
        HidromoticConnectionModeSensor(coordinator, entry),
        HidromoticCloudUsernameSensor(coordinator, entry),
        HidromoticWifiSSIDSensor(coordinator, entry),
        HidromoticIPAddressSensor(coordinator, entry),
        HidromoticWifiSignalSensor(coordinator, entry),
        HidromoticWifiConnectedTimeSensor(coordinator, entry),
        HidromoticWifiSntpSensor(coordinator, entry),
        HidromoticWifiDhcpSensor(coordinator, entry),
        HidromoticWifiGatewaySensor(coordinator, entry),
        HidromoticMqttConnectedTimeSensor(coordinator, entry),
        HidromoticMacAddressSensor(coordinator, entry),
        HidromoticTypeSensor(coordinator, entry),
        HidromoticPicVersionSensor(coordinator, entry),
        HidromoticChipIDSensor(coordinator, entry),
        HidromoticPicDateSensor(coordinator, entry),
        HidromoticDeviceIdSensor(coordinator, entry),
        HidromoticEspVersionSensor(coordinator, entry),
        HidromoticOtaSensor(coordinator, entry),
        HidromoticOsVersionSensor(coordinator, entry),
        HidromoticActiveSlotSensor(coordinator, entry),
        HidromoticFreeMemorySensor(coordinator, entry),
        HidromoticMinFreeMemorySensor(coordinator, entry),
        HidromoticAccessPointSsidSensor(coordinator, entry),
        HidromoticAccessPointIpSensor(coordinator, entry),
        HidromoticBatterySensor(coordinator, entry),
        HidromoticUptimeSensor(coordinator, entry),
        HidromoticMessageCounterSensor(coordinator, entry),
        HidromoticUartResetCountSensor(coordinator, entry),
        HidromoticEspResetCountSensor(coordinator, entry),
        HidromoticActiveScheduleSensor(coordinator, entry),
        HidromoticActiveZoneSensor(coordinator, entry),
    ]

    added_tanks: set[int] = set()
    added_riegos: set[int] = set()

    @callback
    def async_add_tank_sensors() -> None:
        """Add sensors for newly discovered tanks."""
        tanks = coordinator.get_tanks()
        riegos = coordinator.get_riegos()
        new_entities: list[SensorEntity] = []

        for tank_id, tank_data in tanks.items():
            available = output_is_available(tank_data)
            for unique_id in (
                f"{entry.entry_id}_tank_{tank_id}_level",
                f"{entry.entry_id}_tank_{tank_id}_empty",
                f"{entry.entry_id}_tank_{tank_id}_full",
            ):
                update_output_entity_visibility(hass, "sensor", unique_id, available)
            if available and tank_id not in added_tanks:
                added_tanks.add(tank_id)
                new_entities.append(
                    HidromoticTankLevelSensor(coordinator, entry, tank_id, tank_data)
                )
                new_entities.append(
                    HidromoticTankEmptyStateSensor(
                        coordinator, entry, tank_id, tank_data
                    )
                )
                new_entities.append(
                    HidromoticTankFullStateSensor(
                        coordinator, entry, tank_id, tank_data
                    )
                )

        for riego_id, riego_data in riegos.items():
            unique_id = f"{entry.entry_id}_riego_{riego_id}_remaining"
            available = output_is_available(riego_data)
            update_output_entity_visibility(hass, "sensor", unique_id, available)
            if not available or riego_id in added_riegos:
                continue
            added_riegos.add(riego_id)
            new_entities.append(
                HidromoticScheduleRemainingSensor(
                    coordinator, entry, riego_id, riego_data
                )
            )

        if new_entities:
            async_add_entities(new_entities)

    async_add_entities(entities)
    async_add_tank_sensors()
    entry.async_on_unload(coordinator.async_add_listener(async_add_tank_sensors))


class HidromoticDiagnosticBaseSensor(
    CoordinatorEntity[HidromoticCoordinator], SensorEntity
):
    """Clase base para todos los sensores de diagnóstico del sistema."""

    _attr_has_entity_name = True
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(
        self,
        coordinator: HidromoticCoordinator,
        entry: HidromoticConfigEntry,
        sensor_type: str,
        name: str,
    ) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_{sensor_type}"
        self._attr_name = name
        self._attr_translation_key = sensor_type
        self._attr_entity_registry_enabled_default = sensor_type in {
            "battery",
            "cloud_username",
            "connection_mode",
            "device_id",
            "esp_version",
            "ip_address",
            "os_version",
            "pump_marcha",
            "uptime",
            "wifi_signal",
            "wifi_ssid",
        }
        self._attr_device_info = hidromotic_device_info(coordinator, entry)


class HidromoticPumpSensor(CoordinatorEntity[HidromoticCoordinator], SensorEntity):
    """Sensor para el estado general de la bomba."""

    _attr_has_entity_name = True
    _attr_icon = "mdi:pump"

    def __init__(
        self,
        coordinator: HidromoticCoordinator,
        entry: HidromoticConfigEntry,
    ) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_pump_status"
        self._attr_name = "Estado de bomba"
        self._attr_translation_key = "pump_status"
        self._attr_device_info = hidromotic_device_info(coordinator, entry)

    @property
    def native_value(self) -> str:
        pump = self.coordinator.get_pump()
        estado = pump.get("estado", 0)
        status_map = {
            PUMP_OFF: "off",
            PUMP_ON: "on",
            PUMP_RECOVERY: "recovery",
            PUMP_NO_WATER: "no_water",
        }
        return status_map.get(estado, f"unknown_{estado}")


class HidromoticPumpMarchaSensor(HidromoticDiagnosticBaseSensor):
    """Sensor 'Bomba Marcha' (minutos)."""

    _attr_icon = "mdi:timer-outline"
    _attr_native_unit_of_measurement = UnitOfTime.MINUTES
    _attr_device_class = SensorDeviceClass.DURATION
    _attr_state_class = SensorStateClass.TOTAL_INCREASING

    def __init__(
        self, coordinator: HidromoticCoordinator, entry: HidromoticConfigEntry
    ) -> None:
        super().__init__(coordinator, entry, "pump_marcha", "Bomba Marcha")

    @property
    def native_value(self) -> int:
        return self.coordinator.get_pump().get("marcha", 0)


class HidromoticConnectionModeSensor(HidromoticDiagnosticBaseSensor):
    def __init__(
        self, coordinator: HidromoticCoordinator, entry: HidromoticConfigEntry
    ) -> None:
        super().__init__(coordinator, entry, "connection_mode", "Modo de conexión")

    @property
    def native_value(self) -> str:
        if self.coordinator.client.connection_type == CONNECTION_TYPE_CLOUD:
            return "Cloud"
        return "Local"


class HidromoticCloudUsernameSensor(HidromoticDiagnosticBaseSensor):
    def __init__(
        self, coordinator: HidromoticCoordinator, entry: HidromoticConfigEntry
    ) -> None:
        super().__init__(coordinator, entry, "cloud_username", "Usuario Hidromotic")

    @property
    def native_value(self) -> str:
        return self.coordinator.client.account_username or "No aplica"


class HidromoticWifiSSIDSensor(HidromoticDiagnosticBaseSensor):
    def __init__(
        self, coordinator: HidromoticCoordinator, entry: HidromoticConfigEntry
    ) -> None:
        super().__init__(coordinator, entry, "wifi_ssid", "Red Wifi")

    @property
    def native_value(self) -> str:
        return self.coordinator.client.data.get("wifi_ssid", "unknown")


class HidromoticIPAddressSensor(HidromoticDiagnosticBaseSensor):
    def __init__(
        self, coordinator: HidromoticCoordinator, entry: HidromoticConfigEntry
    ) -> None:
        super().__init__(coordinator, entry, "ip_address", "IP")

    @property
    def native_value(self) -> str:
        return self.coordinator.client.data.get("wifi_ip", "unknown")


class HidromoticWifiSignalSensor(HidromoticDiagnosticBaseSensor):
    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(
        self, coordinator: HidromoticCoordinator, entry: HidromoticConfigEntry
    ) -> None:
        super().__init__(coordinator, entry, "wifi_signal", "Nivel de señal")

    @property
    def native_value(self) -> int:
        return self.coordinator.client.data.get("wifi_signal", 0)


class HidromoticWifiConnectedTimeSensor(HidromoticDiagnosticBaseSensor):
    _attr_icon = "mdi:wifi-clock"
    _attr_native_unit_of_measurement = UnitOfTime.SECONDS
    _attr_device_class = SensorDeviceClass.DURATION
    _attr_state_class = SensorStateClass.TOTAL_INCREASING

    def __init__(
        self, coordinator: HidromoticCoordinator, entry: HidromoticConfigEntry
    ) -> None:
        super().__init__(coordinator, entry, "wifi_connected_time", "Tiempo conectado")

    @property
    def native_value(self) -> int:
        return self.coordinator.client.data.get("wifi_routertime", 0)


class HidromoticWifiSntpSensor(HidromoticDiagnosticBaseSensor):
    def __init__(
        self, coordinator: HidromoticCoordinator, entry: HidromoticConfigEntry
    ) -> None:
        super().__init__(coordinator, entry, "wifi_sntp", "SNTP")

    @property
    def native_value(self) -> str:
        return str(self.coordinator.client.data.get("wifi_sntp", "unknown")).upper()


class HidromoticWifiDhcpSensor(HidromoticDiagnosticBaseSensor):
    def __init__(
        self, coordinator: HidromoticCoordinator, entry: HidromoticConfigEntry
    ) -> None:
        super().__init__(coordinator, entry, "wifi_dhcp", "DHCP")

    @property
    def native_value(self) -> str:
        return self.coordinator.client.data.get("wifi_dhcp", "unknown")


class HidromoticWifiGatewaySensor(HidromoticDiagnosticBaseSensor):
    def __init__(
        self, coordinator: HidromoticCoordinator, entry: HidromoticConfigEntry
    ) -> None:
        super().__init__(coordinator, entry, "wifi_gateway", "GW")

    @property
    def native_value(self) -> str:
        return self.coordinator.client.data.get("wifi_gateway", "unknown")


class HidromoticMqttConnectedTimeSensor(HidromoticDiagnosticBaseSensor):
    _attr_icon = "mdi:timer-outline"
    _attr_native_unit_of_measurement = UnitOfTime.SECONDS
    _attr_device_class = SensorDeviceClass.DURATION
    _attr_state_class = SensorStateClass.TOTAL_INCREASING

    def __init__(
        self, coordinator: HidromoticCoordinator, entry: HidromoticConfigEntry
    ) -> None:
        super().__init__(
            coordinator, entry, "mqtt_connected_time", "Tiempo conectado MQTT"
        )

    @property
    def native_value(self) -> int | None:
        value = self.coordinator.client.data.get("mqtt_connected_time")
        return value if isinstance(value, int) else None


class HidromoticOsVersionSensor(HidromoticDiagnosticBaseSensor):
    def __init__(
        self, coordinator: HidromoticCoordinator, entry: HidromoticConfigEntry
    ) -> None:
        super().__init__(coordinator, entry, "os_version", "OS")

    @property
    def native_value(self) -> str:
        return self.coordinator.client.data.get("mg_version", "unknown")


class HidromoticActiveSlotSensor(HidromoticDiagnosticBaseSensor):
    def __init__(
        self, coordinator: HidromoticCoordinator, entry: HidromoticConfigEntry
    ) -> None:
        super().__init__(coordinator, entry, "active_slot", "Slot activo")

    @property
    def native_value(self) -> int | str:
        return self.coordinator.client.data.get("active_slot", "unknown")


class HidromoticMemorySensor(HidromoticDiagnosticBaseSensor):
    _attr_native_unit_of_measurement = UnitOfInformation.BYTES
    _attr_device_class = SensorDeviceClass.DATA_SIZE
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(
        self,
        coordinator: HidromoticCoordinator,
        entry: HidromoticConfigEntry,
        data_key: str,
        unique_id: str,
        name: str,
    ) -> None:
        super().__init__(coordinator, entry, unique_id, name)
        self._data_key = data_key

    @property
    def native_value(self) -> int | None:
        value = self.coordinator.client.data.get(self._data_key)
        return value if isinstance(value, int) else None


class HidromoticFreeMemorySensor(HidromoticMemorySensor):
    def __init__(
        self, coordinator: HidromoticCoordinator, entry: HidromoticConfigEntry
    ) -> None:
        super().__init__(coordinator, entry, "ram_free", "ram_free", "Memoria libre")


class HidromoticMinFreeMemorySensor(HidromoticMemorySensor):
    def __init__(
        self, coordinator: HidromoticCoordinator, entry: HidromoticConfigEntry
    ) -> None:
        super().__init__(
            coordinator, entry, "ram_min_free", "ram_min_free", "Memoria libre mínima"
        )


class HidromoticAccessPointSsidSensor(HidromoticDiagnosticBaseSensor):
    def __init__(
        self, coordinator: HidromoticCoordinator, entry: HidromoticConfigEntry
    ) -> None:
        super().__init__(coordinator, entry, "wifi_ap_ssid", "AP SSID")

    @property
    def native_value(self) -> str:
        return self.coordinator.client.data.get("wifi_ap_ssid", "unknown")


class HidromoticAccessPointIpSensor(HidromoticDiagnosticBaseSensor):
    def __init__(
        self, coordinator: HidromoticCoordinator, entry: HidromoticConfigEntry
    ) -> None:
        super().__init__(coordinator, entry, "wifi_ap_ip", "AP IP")

    @property
    def native_value(self) -> str:
        return self.coordinator.client.data.get("wifi_ap_ip", "unknown")


class HidromoticMacAddressSensor(HidromoticDiagnosticBaseSensor):
    def __init__(
        self, coordinator: HidromoticCoordinator, entry: HidromoticConfigEntry
    ) -> None:
        super().__init__(coordinator, entry, "mac_address", "Mac addr")

    @property
    def native_value(self) -> str:
        return self.coordinator.client.data.get("mac", "unknown")


class HidromoticTypeSensor(HidromoticDiagnosticBaseSensor):
    def __init__(
        self, coordinator: HidromoticCoordinator, entry: HidromoticConfigEntry
    ) -> None:
        super().__init__(coordinator, entry, "device_type", "Tipo")

    @property
    def native_value(self) -> str:
        return self.coordinator.client.data.get("pic_name", "CHI Smart")


class HidromoticPicVersionSensor(HidromoticDiagnosticBaseSensor):
    def __init__(
        self, coordinator: HidromoticCoordinator, entry: HidromoticConfigEntry
    ) -> None:
        super().__init__(coordinator, entry, "pic_version", "Version PIC")

    @property
    def native_value(self) -> int | str:
        return self.coordinator.client.data.get("pic_version", "unknown")


class HidromoticChipIDSensor(HidromoticDiagnosticBaseSensor):
    def __init__(
        self, coordinator: HidromoticCoordinator, entry: HidromoticConfigEntry
    ) -> None:
        super().__init__(coordinator, entry, "chip_id", "Chip ID")

    @property
    def native_value(self) -> str:
        pic_id = self.coordinator.client.data.get("pic_id", "")
        rev = self.coordinator.client.data.get("pic_rev", "")
        return f"{pic_id}, {rev}" if pic_id else "unknown"


class HidromoticPicDateSensor(HidromoticDiagnosticBaseSensor):
    def __init__(
        self, coordinator: HidromoticCoordinator, entry: HidromoticConfigEntry
    ) -> None:
        super().__init__(coordinator, entry, "pic_fecha", "PIC Fecha")

    @property
    def native_value(self) -> str:
        return self.coordinator.client.data.get("pic_fecha", "unknown")


class HidromoticDeviceIdSensor(HidromoticDiagnosticBaseSensor):
    def __init__(
        self, coordinator: HidromoticCoordinator, entry: HidromoticConfigEntry
    ) -> None:
        super().__init__(coordinator, entry, "device_id", "ID del dispositivo")

    @property
    def native_value(self) -> str:
        return self.coordinator.client.data.get("device_id", "unknown")


class HidromoticEspVersionSensor(HidromoticDiagnosticBaseSensor):
    def __init__(
        self, coordinator: HidromoticCoordinator, entry: HidromoticConfigEntry
    ) -> None:
        super().__init__(coordinator, entry, "esp_version", "Vesion ESP")

    @property
    def native_value(self) -> str:
        return self.coordinator.client.data.get("fw_version_esp", "unknown")


class HidromoticOtaSensor(HidromoticDiagnosticBaseSensor):
    def __init__(
        self, coordinator: HidromoticCoordinator, entry: HidromoticConfigEntry
    ) -> None:
        super().__init__(coordinator, entry, "ota_status", "OTA")

    @property
    def native_value(self) -> str:
        return str(self.coordinator.client.data.get("ota", "unknown")).upper()


class HidromoticBatterySensor(HidromoticDiagnosticBaseSensor):
    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_device_class = SensorDeviceClass.BATTERY
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(
        self, coordinator: HidromoticCoordinator, entry: HidromoticConfigEntry
    ) -> None:
        super().__init__(coordinator, entry, "battery", "Batería")

    @property
    def native_value(self) -> int | None:
        bateria = self.coordinator.client.data.get("bateria")
        if bateria is None or bateria == 0:
            return None
        return min(bateria, 100)


class HidromoticUptimeSensor(HidromoticDiagnosticBaseSensor):
    _attr_icon = "mdi:clock-start"
    _attr_native_unit_of_measurement = UnitOfTime.SECONDS
    _attr_device_class = SensorDeviceClass.DURATION
    _attr_state_class = SensorStateClass.TOTAL_INCREASING

    def __init__(
        self, coordinator: HidromoticCoordinator, entry: HidromoticConfigEntry
    ) -> None:
        super().__init__(coordinator, entry, "uptime", "Tiempo Energizado")

    @property
    def native_value(self) -> int:
        return self.coordinator.client.data.get("uptime", 0)


class HidromoticMessageCounterSensor(HidromoticDiagnosticBaseSensor):
    _attr_icon = "mdi:counter"
    _attr_state_class = SensorStateClass.TOTAL_INCREASING

    def __init__(
        self, coordinator: HidromoticCoordinator, entry: HidromoticConfigEntry
    ) -> None:
        super().__init__(coordinator, entry, "message_counter", "Contador de mensajes")

    @property
    def native_value(self) -> int:
        return self.coordinator.client.data.get("c_msg", 0)


class HidromoticUartResetCountSensor(HidromoticDiagnosticBaseSensor):
    _attr_icon = "mdi:restart"
    _attr_state_class = SensorStateClass.TOTAL_INCREASING

    def __init__(
        self, coordinator: HidromoticCoordinator, entry: HidromoticConfigEntry
    ) -> None:
        super().__init__(coordinator, entry, "uart_reset_count", "Reintentos UART")

    @property
    def native_value(self) -> int:
        return self.coordinator.client.data.get("uart_reset_count", 0)


class HidromoticEspResetCountSensor(HidromoticDiagnosticBaseSensor):
    _attr_icon = "mdi:chip"
    _attr_state_class = SensorStateClass.TOTAL_INCREASING

    def __init__(
        self, coordinator: HidromoticCoordinator, entry: HidromoticConfigEntry
    ) -> None:
        super().__init__(coordinator, entry, "esp_reset_count", "Reinicios ESP")

    @property
    def native_value(self) -> int:
        return self.coordinator.client.data.get("esp_reset_count", 0)


class HidromoticActiveScheduleSensor(
    CoordinatorEntity[HidromoticCoordinator], SensorEntity
):
    """Report the currently active irrigation schedule."""

    _attr_has_entity_name = True
    _attr_name = "Programa activo"
    _attr_translation_key = "active_schedule"
    _attr_icon = "mdi:calendar-clock"

    def __init__(
        self, coordinator: HidromoticCoordinator, entry: HidromoticConfigEntry
    ) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_active_schedule"
        self._attr_device_info = hidromotic_device_info(coordinator, entry)

    @property
    def native_value(self) -> str:
        active_id = self.coordinator.client.data.get("active_horario")
        if not isinstance(active_id, int):
            return "Ninguno"
        schedule = self.coordinator.get_riegos().get(active_id)
        if schedule:
            return schedule.get("label") or f"Riego {active_id + 1}"
        return "Ninguno"


class HidromoticActiveZoneSensor(
    CoordinatorEntity[HidromoticCoordinator], SensorEntity
):
    """Report the active zone within the active schedule."""

    _attr_has_entity_name = True
    _attr_name = "Zona de programa activa"
    _attr_translation_key = "active_schedule_zone"
    _attr_icon = "mdi:sprinkler"

    def __init__(
        self, coordinator: HidromoticCoordinator, entry: HidromoticConfigEntry
    ) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_active_schedule_zone"
        self._attr_device_info = hidromotic_device_info(coordinator, entry)

    @property
    def native_value(self) -> str:
        active_id = self.coordinator.client.data.get("active_horario")
        if not isinstance(active_id, int):
            return "Ninguna"
        schedule = self.coordinator.get_riegos().get(active_id)
        if schedule is None:
            return "Ninguna"
        zone_index = schedule.get("active_zona")
        if not isinstance(zone_index, int) or zone_index < 0:
            return "Ninguna"
        return f"Zona {zone_index + 1}"


class HidromoticScheduleRemainingSensor(
    CoordinatorEntity[HidromoticCoordinator], SensorEntity
):
    """Report the remaining time advertised for an irrigation schedule."""

    _attr_has_entity_name = True
    _attr_native_unit_of_measurement = UnitOfTime.SECONDS
    _attr_device_class = SensorDeviceClass.DURATION
    _attr_icon = "mdi:timer-sand"

    def __init__(
        self,
        coordinator: HidromoticCoordinator,
        entry: HidromoticConfigEntry,
        riego_id: int,
        riego_data: Mapping[str, Any],
    ) -> None:
        super().__init__(coordinator)
        self._riego_id = riego_id
        self._attr_unique_id = f"{entry.entry_id}_riego_{riego_id}_remaining"
        label = riego_data.get("label") or f"Riego {riego_id + 1}"
        self._attr_name = f"{label} Tiempo restante"
        self._attr_translation_key = "schedule_remaining"
        self._attr_translation_placeholders = {"label": str(label)}
        self._attr_device_info = hidromotic_device_info(coordinator, entry)

    @property
    def available(self) -> bool:
        return (
            self._riego_id in self.coordinator.get_riegos()
            and output_is_available(self.coordinator.get_riegos().get(self._riego_id))
            and super().available
        )

    @property
    def native_value(self) -> int | None:
        schedule = self.coordinator.get_riegos().get(self._riego_id)
        if schedule is None:
            return None
        value = schedule.get("duracion")
        return value if isinstance(value, int) else None


class HidromoticTankLevelSensor(CoordinatorEntity[HidromoticCoordinator], SensorEntity):
    _attr_has_entity_name = True
    _attr_icon = "mdi:water-percent"

    def __init__(
        self,
        coordinator: HidromoticCoordinator,
        entry: HidromoticConfigEntry,
        tank_id: int,
        tank_data: Mapping[str, Any],
    ) -> None:
        super().__init__(coordinator)
        self._tank_id = tank_id

        self._attr_unique_id = f"{entry.entry_id}_tank_{tank_id}_level"
        label = tank_data.get("label") or f"Tanque {tank_id + 1}"
        self._attr_name = f"{label} Nivel"
        self._attr_translation_key = "tank_level"
        self._attr_translation_placeholders = {
            "label": str(tank_data.get("label") or f"Tanque {tank_id + 1}")
        }

        self._attr_device_info = hidromotic_device_info(coordinator, entry)

    @property
    def available(self) -> bool:
        tank = self.coordinator.get_tanks().get(self._tank_id)
        return output_is_available(tank) and super().available

    @property
    def native_value(self) -> str:
        return self.coordinator.client.get_tank_level(self._tank_id)


class HidromoticTankEmptyStateSensor(
    CoordinatorEntity[HidromoticCoordinator], SensorEntity
):
    """Text sensor reporting the tank state as full or empty."""

    _attr_has_entity_name = True
    _attr_icon = "mdi:water-alert"

    def __init__(
        self,
        coordinator: HidromoticCoordinator,
        entry: HidromoticConfigEntry,
        tank_id: int,
        tank_data: Mapping[str, Any],
    ) -> None:
        super().__init__(coordinator)
        self._tank_id = tank_id
        self._attr_unique_id = f"{entry.entry_id}_tank_{tank_id}_empty"
        base_label = tank_data.get("label") or f"Tanque {tank_id + 1}"
        self._attr_name = f"{base_label} Vacío"
        self._attr_translation_key = "tank_empty"
        self._attr_translation_placeholders = {
            "label": str(tank_data.get("label") or f"Tanque {tank_id + 1}")
        }
        self._attr_device_info = hidromotic_device_info(coordinator, entry)

    @property
    def available(self) -> bool:
        tank = self.coordinator.get_tanks().get(self._tank_id)
        if tank is None or not output_is_available(tank):
            return False
        level = tank.get("nivel", 0xFF)
        return level in (TANK_FULL, TANK_EMPTY, TANK_MEDIUM) and super().available

    @property
    def native_value(self) -> str | None:
        tank = self.coordinator.get_tanks().get(self._tank_id)
        if tank is None:
            return None
        is_empty = tank.get("nivel") == TANK_EMPTY
        return "Vacío" if is_empty else "No vacío"


class HidromoticTankFullStateSensor(HidromoticTankEmptyStateSensor):
    """Text sensor reporting the tank state as full or empty."""

    _attr_icon = "mdi:water"

    def __init__(
        self,
        coordinator: HidromoticCoordinator,
        entry: HidromoticConfigEntry,
        tank_id: int,
        tank_data: Mapping[str, Any],
    ) -> None:
        super().__init__(coordinator, entry, tank_id, tank_data)
        self._attr_unique_id = f"{entry.entry_id}_tank_{tank_id}_full"
        base_label = tank_data.get("label") or f"Tanque {tank_id + 1}"
        self._attr_name = f"{base_label} Lleno"
        self._attr_translation_key = "tank_full"
        self._attr_translation_placeholders = {
            "label": str(tank_data.get("label") or f"Tanque {tank_id + 1}")
        }

    @property
    def native_value(self) -> str | None:
        tank = self.coordinator.get_tanks().get(self._tank_id)
        if tank is None:
            return None
        is_full = tank.get("nivel") == TANK_FULL
        return "Lleno" if is_full else "No lleno"
