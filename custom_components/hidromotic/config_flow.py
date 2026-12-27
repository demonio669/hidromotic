"""Config flow for Hidromotic integration."""

from __future__ import annotations

import asyncio
import logging
from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_USERNAME
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import TextSelector

from .client import HidromoticClient, normalize_device_identifier
from .cloud_client import HidromoticCloudClient
from .const import (
    CONF_CONNECTION_TYPE,
    CONNECTION_TYPE_CLOUD,
    CONNECTION_TYPE_LOCAL,
    DOMAIN,
    INITIAL_DATA_WAIT_SECONDS,
)

_LOGGER = logging.getLogger(__name__)

STEP_USER_DATA_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_CONNECTION_TYPE, default=CONNECTION_TYPE_LOCAL): vol.In(
            [CONNECTION_TYPE_LOCAL, CONNECTION_TYPE_CLOUD]
        ),
    }
)
STEP_LOCAL_DATA_SCHEMA = vol.Schema({vol.Required(CONF_HOST): str})
STEP_CLOUD_DATA_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_USERNAME): str,
        vol.Required(CONF_PASSWORD): TextSelector({"type": "password"}),
    }
)


async def validate_input(
    hass: HomeAssistant,
    data: dict[str, Any],
    expected_device_id: str | None = None,
) -> dict[str, Any]:
    """Validate the user input allows us to connect."""
    session = async_get_clientsession(hass)
    connection_type = data.get(CONF_CONNECTION_TYPE, CONNECTION_TYPE_LOCAL)
    if connection_type == CONNECTION_TYPE_CLOUD:
        client_kwargs: dict[str, Any] = {"session": session}
        if expected_device_id is not None:
            client_kwargs["device_id"] = expected_device_id
        client = HidromoticCloudClient(
            data[CONF_USERNAME], data[CONF_PASSWORD], **client_kwargs
        )
    else:
        client = HidromoticClient(data[CONF_HOST], session=session)

    try:
        if not await client.connect():
            if client.authentication_failed is True:
                raise InvalidAuth
            raise CannotConnect

        try:
            await asyncio.wait_for(
                asyncio.gather(
                    client.data_ready.wait(),
                    client.device_id_ready.wait(),
                ),
                timeout=INITIAL_DATA_WAIT_SECONDS,
            )
        except TimeoutError:
            _LOGGER.error("Timeout esperando configuración e ID del dispositivo")
            raise CannotConnect from None

        if connection_type == CONNECTION_TYPE_CLOUD and expected_device_id is None:
            await asyncio.sleep(0.25)

        device_id = normalize_device_identifier(client.data.get("device_id"))
        if device_id is None:
            _LOGGER.error("El dispositivo no informó un ID válido")
            raise CannotConnect

        is_mini = client.data.get("is_mini", False)
        name = "CHI Smart Mini" if is_mini else "CHI Smart"
        title = (
            f"{name} (Cloud)"
            if connection_type == CONNECTION_TYPE_CLOUD
            else f"{name} ({data[CONF_HOST]})"
        )

    finally:
        await client.disconnect()

    result: dict[str, Any] = {
        "title": title,
        "device_id": device_id,
    }
    if connection_type == CONNECTION_TYPE_CLOUD:
        discovered = getattr(client, "available_device_ids", set())
        if isinstance(discovered, set) and len(discovered) > 1:
            result["device_ids"] = sorted(discovered)
    return result


class HidromoticConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Hidromotic."""

    VERSION = 1

    async def async_step_reauth(self, entry_data: dict[str, Any]) -> ConfigFlowResult:
        """Start reauthentication for a Cloud account."""
        entry = self._get_reauth_entry()
        if entry.data.get(CONF_CONNECTION_TYPE) != CONNECTION_TYPE_CLOUD:
            return self.async_abort(reason="reauth_not_required")
        self._reauth_username = entry.data[CONF_USERNAME]
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Confirm the new Cloud password."""
        entry = self._get_reauth_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            data = {
                CONF_CONNECTION_TYPE: CONNECTION_TYPE_CLOUD,
                CONF_USERNAME: user_input[CONF_USERNAME],
                CONF_PASSWORD: user_input[CONF_PASSWORD],
            }
            try:
                await validate_input(self.hass, data, entry.unique_id)
            except InvalidAuth:
                errors["base"] = "invalid_auth"
            except CannotConnect:
                errors["base"] = "cannot_connect"
            except Exception:
                _LOGGER.exception("Unexpected exception while reauthenticating")
                errors["base"] = "unknown"
            else:
                return self.async_update_reload_and_abort(entry, data=data)

        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_USERNAME, default=entry.data[CONF_USERNAME]): str,
                    vol.Required(CONF_PASSWORD): TextSelector({"type": "password"}),
                }
            ),
            errors=errors,
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Choose a connection method when reconfiguring an existing device."""
        entry = self._get_reconfigure_entry()
        if user_input is not None:
            if user_input[CONF_CONNECTION_TYPE] == CONNECTION_TYPE_CLOUD:
                return await self.async_step_reconfigure_cloud()
            return await self.async_step_reconfigure_local()

        return self.async_show_form(
            step_id="reconfigure",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_CONNECTION_TYPE,
                        default=entry.data.get(
                            CONF_CONNECTION_TYPE, CONNECTION_TYPE_LOCAL
                        ),
                    ): vol.In([CONNECTION_TYPE_LOCAL, CONNECTION_TYPE_CLOUD]),
                }
            ),
        )

    async def async_step_reconfigure_local(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Update the direct connection host."""
        entry = self._get_reconfigure_entry()
        schema = vol.Schema(
            {vol.Required(CONF_HOST, default=entry.data.get(CONF_HOST, "")): str}
        )
        return await self._async_reconfigure_connection(
            user_input, CONNECTION_TYPE_LOCAL, schema, "reconfigure_local"
        )

    async def async_step_reconfigure_cloud(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Update the Hidromotic Cloud account credentials."""
        entry = self._get_reconfigure_entry()
        schema = vol.Schema(
            {
                vol.Required(
                    CONF_USERNAME, default=entry.data.get(CONF_USERNAME, "")
                ): str,
                vol.Required(CONF_PASSWORD): TextSelector({"type": "password"}),
            }
        )
        return await self._async_reconfigure_connection(
            user_input, CONNECTION_TYPE_CLOUD, schema, "reconfigure_cloud"
        )

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Choose local or cloud connectivity."""
        if user_input is not None:
            if user_input[CONF_CONNECTION_TYPE] == CONNECTION_TYPE_CLOUD:
                return await self.async_step_cloud()
            return await self.async_step_local()

        return self.async_show_form(
            step_id="user",
            data_schema=STEP_USER_DATA_SCHEMA,
        )

    async def async_step_local(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Configure a direct connection to the CHI."""
        return await self._async_finish_connection(
            user_input,
            CONNECTION_TYPE_LOCAL,
            STEP_LOCAL_DATA_SCHEMA,
            "local",
        )

    async def async_step_cloud(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Configure a connection through the Hidromotic account cloud."""
        return await self._async_finish_connection(
            user_input,
            CONNECTION_TYPE_CLOUD,
            STEP_CLOUD_DATA_SCHEMA,
            "cloud",
        )

    async def _async_finish_connection(
        self,
        user_input: dict[str, Any] | None,
        connection_type: str,
        schema: vol.Schema,
        step_id: str,
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            data = {CONF_CONNECTION_TYPE: connection_type, **user_input}
            try:
                info = await validate_input(self.hass, data)
            except InvalidAuth:
                errors["base"] = "invalid_auth"
            except CannotConnect:
                errors["base"] = "cannot_connect"
            except Exception:
                _LOGGER.exception("Unexpected exception")
                errors["base"] = "unknown"
            else:
                device_ids = info.get("device_ids", [])
                if connection_type == CONNECTION_TYPE_CLOUD and len(device_ids) > 1:
                    self._pending_cloud_data = data
                    self._pending_cloud_device_ids = device_ids
                    return await self.async_step_select_cloud_device()
                await self.async_set_unique_id(info["device_id"])
                self._abort_if_unique_id_configured(updates=data)
                return self.async_create_entry(title=info["title"], data=data)

        return self.async_show_form(
            step_id=step_id,
            data_schema=schema,
            errors=errors,
        )

    async def async_step_select_cloud_device(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Select a CHI when an account exposes multiple devices."""
        if user_input is not None:
            data = self._pending_cloud_data
            errors: dict[str, str] = {}
            try:
                info = await validate_input(
                    self.hass, data, expected_device_id=user_input["device_id"]
                )
            except InvalidAuth:
                errors["base"] = "invalid_auth"
            except CannotConnect:
                errors["base"] = "cannot_connect"
            except Exception:
                _LOGGER.exception("Unexpected exception selecting Cloud device")
                errors["base"] = "unknown"
            else:
                await self.async_set_unique_id(info["device_id"])
                self._abort_if_unique_id_configured(updates=data)
                return self.async_create_entry(title=info["title"], data=data)
            return self.async_show_form(
                step_id="select_cloud_device",
                data_schema=vol.Schema(
                    {vol.Required("device_id"): vol.In(self._pending_cloud_device_ids)}
                ),
                errors=errors,
            )

        return self.async_show_form(
            step_id="select_cloud_device",
            data_schema=vol.Schema(
                {vol.Required("device_id"): vol.In(self._pending_cloud_device_ids)}
            ),
        )

    async def _async_reconfigure_connection(
        self,
        user_input: dict[str, Any] | None,
        connection_type: str,
        schema: vol.Schema,
        step_id: str,
    ) -> ConfigFlowResult:
        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            data = {CONF_CONNECTION_TYPE: connection_type, **user_input}
            try:
                info = await validate_input(
                    self.hass,
                    data,
                    entry.unique_id
                    if connection_type == CONNECTION_TYPE_CLOUD
                    else None,
                )
            except InvalidAuth:
                errors["base"] = "invalid_auth"
            except CannotConnect:
                errors["base"] = "cannot_connect"
            except Exception:
                _LOGGER.exception("Unexpected exception while reconfiguring")
                errors["base"] = "unknown"
            else:
                if entry.unique_id != info["device_id"]:
                    errors["base"] = "different_device"
                else:
                    return self.async_update_reload_and_abort(
                        entry,
                        data=data,
                        title=info["title"],
                    )

        return self.async_show_form(
            step_id=step_id,
            data_schema=schema,
            errors=errors,
        )


class CannotConnect(HomeAssistantError):
    """Error to indicate we cannot connect."""


class InvalidAuth(HomeAssistantError):
    """Error to indicate that Cloud authentication failed."""
