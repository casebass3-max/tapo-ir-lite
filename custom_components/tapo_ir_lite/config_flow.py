"""Config and options flows for Tapo IR Lite (shared session only)."""
from __future__ import annotations

import json
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.core import callback
from homeassistant.helpers.selector import (
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    SelectOptionDict,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from .const import (
    CONF_NAME_OVERRIDES,
    CONF_SCAN_INTERVAL,
    CONF_TPLINK_ENTRY_ID,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    MIN_SCAN_INTERVAL,
)
from .shared_api import SharedHub, discover_shared_hubs


def _options_schema() -> vol.Schema:
    return vol.Schema(
        {
            vol.Required(CONF_SCAN_INTERVAL): NumberSelector(
                NumberSelectorConfig(
                    min=MIN_SCAN_INTERVAL,
                    max=3600,
                    step=10,
                    mode=NumberSelectorMode.BOX,
                    unit_of_measurement="s",
                )
            ),
            vol.Optional(CONF_NAME_OVERRIDES): TextSelector(
                TextSelectorConfig(type=TextSelectorType.TEXT, multiline=True)
            ),
        }
    )


def _shared_schema(hubs: list[SharedHub]) -> vol.Schema:
    options = [
        SelectOptionDict(
            value=hub.entry_id,
            label=f"{hub.name} ({hub.host or 'local'})",
        )
        for hub in hubs
    ]
    return vol.Schema(
        {
            vol.Required(CONF_TPLINK_ENTRY_ID): SelectSelector(
                SelectSelectorConfig(
                    options=options,
                    mode=SelectSelectorMode.DROPDOWN,
                )
            )
        }
    )


def _validate_overrides(raw: str) -> str | None:
    raw = (raw or "").strip()
    if not raw:
        return None
    try:
        parsed = json.loads(raw)
    except ValueError:
        return "invalid_overrides"
    return None if isinstance(parsed, dict) else "invalid_overrides"


class TapoIrConfigFlow(ConfigFlow, domain=DOMAIN):
    """Pick a hub already loaded by the core TP-Link integration.

    There is deliberately no credential form: if no shared hub exists the
    flow aborts instead of asking for a Tapo password.
    """

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        hubs = discover_shared_hubs(self.hass)
        if not hubs:
            return self.async_abort(reason="no_shared_hub")
        if user_input is not None:
            selected = user_input[CONF_TPLINK_ENTRY_ID]
            hub = next((item for item in hubs if item.entry_id == selected), None)
            if hub is None:
                return self.async_show_form(
                    step_id="user",
                    data_schema=_shared_schema(hubs),
                    errors={"base": "shared_hub_unavailable"},
                )
            await self.async_set_unique_id(hub.hub_id)
            self._abort_if_unique_id_configured()
            return self.async_create_entry(
                title=hub.name,
                data={CONF_TPLINK_ENTRY_ID: hub.entry_id},
            )
        return self.async_show_form(
            step_id="user",
            data_schema=_shared_schema(hubs),
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        entry = self._get_reconfigure_entry()
        hubs = discover_shared_hubs(self.hass)
        if not hubs:
            return self.async_abort(reason="no_shared_hub")
        if user_input is not None:
            selected = user_input[CONF_TPLINK_ENTRY_ID]
            hub = next((item for item in hubs if item.entry_id == selected), None)
            if hub is None:
                return self.async_show_form(
                    step_id="reconfigure",
                    data_schema=_shared_schema(hubs),
                    errors={"base": "shared_hub_unavailable"},
                )
            await self.async_set_unique_id(hub.hub_id)
            self._abort_if_unique_id_mismatch(reason="wrong_hub")
            return self.async_update_reload_and_abort(
                entry,
                data={**entry.data, CONF_TPLINK_ENTRY_ID: selected},
            )
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=self.add_suggested_values_to_schema(
                _shared_schema(hubs),
                {CONF_TPLINK_ENTRY_ID: entry.data[CONF_TPLINK_ENTRY_ID]},
            ),
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return TapoIrOptionsFlow()


class TapoIrOptionsFlow(OptionsFlow):
    """Configure scan interval and explicit remote-name overrides."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            if error := _validate_overrides(
                user_input.get(CONF_NAME_OVERRIDES, "")
            ):
                errors["base"] = error
            else:
                return self.async_create_entry(
                    title="",
                    data={
                        CONF_SCAN_INTERVAL: int(user_input[CONF_SCAN_INTERVAL]),
                        CONF_NAME_OVERRIDES: (
                            user_input.get(CONF_NAME_OVERRIDES, "") or ""
                        ).strip(),
                    },
                )
        suggested = {
            CONF_SCAN_INTERVAL: self.config_entry.options.get(
                CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL
            ),
            CONF_NAME_OVERRIDES: self.config_entry.options.get(
                CONF_NAME_OVERRIDES, ""
            ),
        }
        if user_input:
            suggested.update(user_input)
        return self.async_show_form(
            step_id="init",
            data_schema=self.add_suggested_values_to_schema(
                _options_schema(), suggested
            ),
            errors=errors,
        )
