"""Tests for hiding and dynamically adding disabled CHI outputs."""

import unittest
from unittest.mock import MagicMock, patch

from homeassistant.const import EntityCategory
from homeassistant.helpers.entity_registry import (
    RegistryEntryDisabler,
    RegistryEntryHider,
)

from custom_components.hidromotic import number, sensor, switch
from custom_components.hidromotic.entity_helpers import (
    enable_diagnostic_entities,
    output_is_available,
    schedule_is_available,
    update_output_entity_visibility,
)


class HidromoticEntityVisibilityTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        self.hass = MagicMock()
        self.entry = MagicMock()
        self.entry.entry_id = "entry-1"
        self.entry.title = "CHI"
        self.entry.async_on_unload = MagicMock()
        self.coordinator = MagicMock()
        self.entry.runtime_data = self.coordinator
        self.coordinator.async_add_listener = MagicMock(return_value=MagicMock())
        self.coordinator.client.data = {"is_mini": True}
        self.registry = MagicMock()
        self.registry.async_get_entity_id.return_value = None
        self.registry.async_get.return_value = None
        self.registry_patch = patch(
            "custom_components.hidromotic.entity_helpers.er.async_get",
            return_value=self.registry,
        )
        self.registry_patch.start()
        self.addCleanup(self.registry_patch.stop)

    def test_output_availability_uses_disabled_state(self) -> None:
        self.assertFalse(output_is_available(None))
        self.assertFalse(output_is_available({"estado": 7}))
        self.assertTrue(output_is_available({"estado": 0}))
        self.assertTrue(output_is_available({"estado": 0, "enabled": 0}))
        self.assertTrue(output_is_available({"estado": 0, "enabled": 1}))

    def test_schedule_availability_uses_configured_zone_durations(self) -> None:
        self.assertFalse(schedule_is_available(None))
        self.assertFalse(
            schedule_is_available(
                {"estado": 0, "enabled": 0, "zonas": {"duracion_1": 0}}
            )
        )
        self.assertTrue(
            schedule_is_available(
                {"estado": 0, "enabled": 0, "zonas": {"duracion_1": 10}}
            )
        )
        self.assertFalse(
            schedule_is_available(
                {"estado": 7, "enabled": 1, "zonas": {"duracion_1": 10}}
            )
        )

    def test_registry_visibility_preserves_user_hidden_setting(self) -> None:
        self.registry.async_get_entity_id.return_value = "switch.chi_zone_1"
        registry_entry = MagicMock(hidden_by=None)
        self.registry.async_get.return_value = registry_entry

        update_output_entity_visibility(self.hass, "switch", "entry-1_zone_0", False)
        self.registry.async_update_entity.assert_called_once_with(
            "switch.chi_zone_1", hidden_by=RegistryEntryHider.INTEGRATION
        )

        registry_entry.hidden_by = RegistryEntryHider.INTEGRATION
        update_output_entity_visibility(self.hass, "switch", "entry-1_zone_0", True)
        self.registry.async_update_entity.assert_called_with(
            "switch.chi_zone_1", hidden_by=None
        )

        registry_entry.hidden_by = RegistryEntryHider.USER
        self.registry.async_update_entity.reset_mock()
        update_output_entity_visibility(self.hass, "switch", "entry-1_zone_0", True)
        self.registry.async_update_entity.assert_not_called()

    def test_enable_diagnostic_entities_preserves_user_choice(self) -> None:
        integration_disabled = MagicMock(
            config_entry_id="entry-1",
            entity_category=EntityCategory.DIAGNOSTIC,
            disabled_by=RegistryEntryDisabler.INTEGRATION,
        )
        user_disabled = MagicMock(
            config_entry_id="entry-1",
            entity_category=EntityCategory.DIAGNOSTIC,
            disabled_by=RegistryEntryDisabler.USER,
        )
        other_entry = MagicMock(
            config_entry_id="entry-2",
            entity_category=EntityCategory.DIAGNOSTIC,
            disabled_by=RegistryEntryDisabler.INTEGRATION,
        )
        normal_entity = MagicMock(
            config_entry_id="entry-1",
            entity_category=None,
            disabled_by=RegistryEntryDisabler.INTEGRATION,
        )
        self.registry.entities = {
            "sensor.integration_disabled": integration_disabled,
            "sensor.user_disabled": user_disabled,
            "sensor.other_entry": other_entry,
            "switch.normal": normal_entity,
        }

        enable_diagnostic_entities(self.hass, self.entry)

        self.registry.async_update_entity.assert_called_once_with(
            "sensor.integration_disabled", disabled_by=None
        )

    async def test_switches_skip_disabled_outputs_and_add_them_when_enabled(
        self,
    ) -> None:
        zones = {0: {"estado": 7}, 1: {"estado": 0}}
        self.coordinator.get_zones.return_value = zones
        self.coordinator.get_tanks.return_value = {}
        self.coordinator.get_pools.return_value = {}
        self.coordinator.get_mangueras.return_value = {}
        self.coordinator.get_ciclon.return_value = {}
        self.coordinator.get_riegos.return_value = {}
        add_entities = MagicMock()

        with (
            patch(
                "custom_components.hidromotic.switch.HidromoticZoneSwitch"
            ) as zone_switch,
            patch("custom_components.hidromotic.switch.HidromoticAutoRiegoSwitch"),
        ):
            await switch.async_setup_entry(self.hass, self.entry, add_entities)

            self.assertEqual(
                [call.args[2] for call in zone_switch.call_args_list],
                [1],
            )
            zones[0]["estado"] = 0
            self.coordinator.async_add_listener.call_args.args[0]()

            self.assertEqual(
                [call.args[2] for call in zone_switch.call_args_list],
                [1, 0],
            )

    async def test_duration_controls_skip_disabled_outputs_until_enabled(self) -> None:
        zones = {0: {"estado": 7}}
        pools = {0: {"estado": 7}}
        self.coordinator.get_zones.return_value = zones
        self.coordinator.get_pools.return_value = pools
        add_entities = MagicMock()

        with (
            patch(
                "custom_components.hidromotic.number.HidromoticZoneDurationNumber"
            ) as zone_number,
            patch(
                "custom_components.hidromotic.number.HidromoticPoolDurationNumber"
            ) as pool_number,
        ):
            await number.async_setup_entry(self.hass, self.entry, add_entities)

            zone_number.assert_not_called()
            pool_number.assert_not_called()
            zones[0]["estado"] = 0
            pools[0]["estado"] = 0
            self.coordinator.async_add_listener.call_args.args[0]()

            zone_number.assert_called_once()
            pool_number.assert_called_once()

    async def test_schedule_controls_require_schedule_and_zone_enabled(self) -> None:
        self.coordinator.get_pools.return_value = {}
        self.coordinator.get_zones.return_value = {
            0: {"estado": 7},
            1: {"estado": 7},
        }
        schedules = {
            0: {
                "estado": 0,
                "enabled": 0,
                "zonas": {"duracion_1": 10, "duracion_2": 20},
            }
        }
        self.coordinator.get_tanks.return_value = {}
        self.coordinator.get_riegos.return_value = schedules
        add_entities = MagicMock()

        with patch(
            "custom_components.hidromotic.number.HidromoticScheduleZoneDurationNumber"
        ) as schedule_number:
            await number.async_setup_entry(self.hass, self.entry, add_entities)
            schedule_number.assert_not_called()

            self.coordinator.get_zones.return_value[1]["estado"] = 0
            self.coordinator.async_add_listener.call_args.args[0]()
            schedule_number.assert_called_once()
            self.assertEqual(schedule_number.call_args.args[3], 1)

            self.coordinator.get_zones.return_value[0]["estado"] = 0
            self.coordinator.async_add_listener.call_args.args[0]()
            self.assertEqual(schedule_number.call_count, 2)
            self.assertEqual(schedule_number.call_args.args[3], 0)

    async def test_schedule_entities_are_not_added_or_stay_hidden_when_disabled(
        self,
    ) -> None:
        schedules = {0: {"estado": 0, "enabled": 0, "zonas": {"duracion_1": 10}}}
        self.coordinator.get_zones.return_value = {}
        self.coordinator.get_tanks.return_value = {}
        self.coordinator.get_pools.return_value = {}
        self.coordinator.get_mangueras.return_value = {}
        self.coordinator.get_ciclon.return_value = {}
        self.coordinator.get_riegos.return_value = schedules
        add_switches = MagicMock()
        add_sensors = MagicMock()

        with (
            patch("custom_components.hidromotic.switch.HidromoticRiegoSwitch"),
            patch("custom_components.hidromotic.switch.HidromoticAutoRiegoSwitch"),
            patch(
                "custom_components.hidromotic.sensor.HidromoticScheduleRemainingSensor"
            ) as remaining_sensor,
        ):
            await switch.async_setup_entry(self.hass, self.entry, add_switches)
            await sensor.async_setup_entry(self.hass, self.entry, add_sensors)
            remaining_sensor.assert_called_once()
            self.assertEqual(add_switches.call_count, 2)

            schedules[0]["zonas"]["duracion_1"] = 0
            switch_listener = self.coordinator.async_add_listener.call_args_list[
                -2
            ].args[0]
            sensor_listener = self.coordinator.async_add_listener.call_args_list[
                -1
            ].args[0]
            switch_listener()
            sensor_listener()
            self.assertEqual(remaining_sensor.call_count, 1)

    async def test_tank_sensors_skip_disabled_tanks_until_enabled(self) -> None:
        tanks = {0: {"estado": 7}, 1: {"estado": 0}}
        self.coordinator.get_tanks.return_value = tanks
        add_entities = MagicMock()

        with (
            patch(
                "custom_components.hidromotic.sensor.HidromoticTankLevelSensor"
            ) as level_sensor,
            patch(
                "custom_components.hidromotic.sensor.HidromoticTankEmptyStateSensor"
            ) as empty_sensor,
            patch(
                "custom_components.hidromotic.sensor.HidromoticTankFullStateSensor"
            ) as full_sensor,
        ):
            await sensor.async_setup_entry(self.hass, self.entry, add_entities)

            self.assertEqual(level_sensor.call_count, 1)
            self.assertEqual(empty_sensor.call_count, 1)
            self.assertEqual(full_sensor.call_count, 1)
            tanks[0]["estado"] = 0
            self.coordinator.async_add_listener.call_args.args[0]()

            self.assertEqual(level_sensor.call_count, 2)
            self.assertEqual(empty_sensor.call_count, 2)
            self.assertEqual(full_sensor.call_count, 2)
