"""Configure a Frahm amplifier using its LAN credentials."""

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, OptionsFlowWithReload
from homeassistant.const import CONF_HOST
from homeassistant.core import callback
from homeassistant.helpers.selector import (
    BooleanSelector, NumberSelector, NumberSelectorConfig, NumberSelectorMode,
    TextSelector, TextSelectorConfig, TextSelectorType,
)

from .client import FrahmClient, FrahmError
from .const import (
    CONF_DEVICE_ID, CONF_EVENT_MODE, CONF_HEARTBEAT_INTERVAL, CONF_LAST_HOST,
    CONF_LOCAL_KEY, CONF_POLL_INTERVAL, DEFAULT_HEARTBEAT_INTERVAL, DOMAIN,
)

_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_HOST): TextSelector(),
        vol.Required(CONF_DEVICE_ID): TextSelector(),
        vol.Required(CONF_LOCAL_KEY): TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD)),
    }
)


class FrahmConfigFlow(ConfigFlow, domain=DOMAIN):
    """Add and validate a local Tuya 3.4 amplifier."""

    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return FrahmOptionsFlow()

    async def async_step_user(self, user_input=None):
        """Configure the host and device credentials."""
        errors = {}
        if user_input is not None:
            data = {key: value.strip() for key, value in user_input.items()}
            if not all(data.values()):
                return self.async_show_form(
                    step_id="user", data_schema=_SCHEMA, errors={"base": "required_fields"},
                )
            await self.async_set_unique_id(data[CONF_DEVICE_ID])
            self._abort_if_unique_id_configured()
            client = FrahmClient(data[CONF_HOST], data[CONF_DEVICE_ID], data[CONF_LOCAL_KEY])
            try:
                await self.hass.async_add_executor_job(lambda: client.status(discover=False))
            except (FrahmError, OSError):
                errors["base"] = "cannot_connect"
            else:
                return self.async_create_entry(title="Frahm 4500 IoT", data=data)
        return self.async_show_form(step_id="user", data_schema=_SCHEMA, errors=errors)

    async def async_step_reconfigure(self, user_input=None):
        """Update the address manually if UDP discovery is unavailable."""
        entry = self._get_reconfigure_entry()
        errors = {}
        if user_input is not None:
            host = user_input[CONF_HOST].strip()
            if not host:
                errors["base"] = "required_fields"
            else:
                client = FrahmClient(host, entry.data[CONF_DEVICE_ID], entry.data[CONF_LOCAL_KEY])
                try:
                    await self.hass.async_add_executor_job(lambda: client.status(discover=False))
                except FrahmError:
                    errors["base"] = "cannot_connect"
                else:
                    return self.async_update_reload_and_abort(
                        entry, data_updates={CONF_HOST: host, CONF_LAST_HOST: host},
                    )
        schema = vol.Schema({
            vol.Required(CONF_HOST, description={
                "suggested_value": entry.data.get(CONF_LAST_HOST, entry.data[CONF_HOST]),
            }): TextSelector(),
        })
        return self.async_show_form(step_id="reconfigure", data_schema=schema, errors=errors)


class FrahmOptionsFlow(OptionsFlowWithReload):
    """Configure communication without changing the device credentials."""

    async def async_step_init(self, user_input=None):
        errors = {}
        if user_input is not None:
            event_mode = user_input[CONF_EVENT_MODE]
            poll = user_input[CONF_POLL_INTERVAL]
            heartbeat = user_input[CONF_HEARTBEAT_INTERVAL]
            if poll != int(poll) or not (poll == 0 and event_mode or 5 <= poll <= 3600):
                errors[CONF_POLL_INTERVAL] = "invalid_poll_interval"
            if heartbeat != int(heartbeat) or not 5 <= heartbeat <= 30:
                errors[CONF_HEARTBEAT_INTERVAL] = "invalid_heartbeat_interval"
            if not errors:
                return self.async_create_entry(data={
                    CONF_EVENT_MODE: event_mode, CONF_POLL_INTERVAL: int(poll),
                    CONF_HEARTBEAT_INTERVAL: int(heartbeat),
                })
        options = {**self.config_entry.options, **(user_input or {})}
        schema = vol.Schema({
            vol.Required(CONF_EVENT_MODE, default=options.get(CONF_EVENT_MODE, False)): BooleanSelector(),
            vol.Required(CONF_POLL_INTERVAL, default=options.get(CONF_POLL_INTERVAL, 5)): NumberSelector(
                NumberSelectorConfig(min=0, max=3600, step=1, mode=NumberSelectorMode.BOX),
            ),
            vol.Required(
                CONF_HEARTBEAT_INTERVAL,
                default=options.get(CONF_HEARTBEAT_INTERVAL, DEFAULT_HEARTBEAT_INTERVAL),
            ): NumberSelector(NumberSelectorConfig(min=5, max=30, step=1, mode=NumberSelectorMode.BOX)),
        })
        return self.async_show_form(step_id="init", data_schema=schema, errors=errors)
