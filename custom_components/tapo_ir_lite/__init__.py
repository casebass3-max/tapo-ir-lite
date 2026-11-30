"""Tapo IR Lite: send-only IR keys over the core TP-Link hub session."""
from __future__ import annotations

import asyncio
import json
import logging
from typing import Any

from homeassistant.config_entries import (
    SIGNAL_CONFIG_ENTRY_CHANGED,
    ConfigEntry,
    ConfigEntryChange,
    ConfigEntryState,
)
from homeassistant.const import EVENT_HOMEASSISTANT_STOP
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.device_registry import DeviceEntry
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.typing import ConfigType

from .const import (
    CONF_NAME_OVERRIDES,
    CONF_SCAN_INTERVAL,
    CONF_TPLINK_ENTRY_ID,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    PLATFORMS,
    REPAIR_SHARED_PARENT_UNAVAILABLE,
)
from .coordinator import TapoIrCoordinator
from .errors import TapoIrError
from .shared_api import TapoIrSharedApi

_LOGGER = logging.getLogger(__name__)

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


def _parse_overrides(raw: str | dict[str, Any] | None) -> dict[str, str]:
    if not raw:
        return {}
    if isinstance(raw, dict):
        return {str(key): str(value) for key, value in raw.items()}
    try:
        parsed = json.loads(raw)
    except (TypeError, ValueError):
        _LOGGER.warning("Ignoring malformed name_overrides")
        return {}
    if not isinstance(parsed, dict):
        _LOGGER.warning("Ignoring non-object name_overrides")
        return {}
    return {str(key): str(value) for key, value in parsed.items()}


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Resume dependent entries promptly when a TP-Link hub recovers."""

    @callback
    def _async_parent_entry_changed(
        change: ConfigEntryChange,
        parent_entry: ConfigEntry,
    ) -> None:
        if (
            change is not ConfigEntryChange.UPDATED
            or parent_entry.domain != "tplink"
            or parent_entry.state is not ConfigEntryState.LOADED
        ):
            return
        for child_entry in hass.config_entries.async_entries(DOMAIN):
            if (
                child_entry.data.get(CONF_TPLINK_ENTRY_ID) == parent_entry.entry_id
                and child_entry.state.recoverable
                and child_entry.state
                not in {
                    ConfigEntryState.LOADED,
                    ConfigEntryState.SETUP_IN_PROGRESS,
                }
            ):
                hass.config_entries.async_schedule_reload(child_entry.entry_id)

    unsubscribe = async_dispatcher_connect(
        hass,
        SIGNAL_CONFIG_ENTRY_CHANGED,
        _async_parent_entry_changed,
    )
    hass.bus.async_listen_once(
        EVENT_HOMEASSISTANT_STOP,
        lambda _event: unsubscribe(),
    )
    return True


def _build_api(
    hass: HomeAssistant,
    entry: ConfigEntry,
    overrides: dict[str, str],
) -> TapoIrSharedApi:
    return TapoIrSharedApi(hass, entry.data[CONF_TPLINK_ENTRY_ID], overrides)


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up one shared Tapo IR hub."""
    overrides = _parse_overrides(entry.options.get(CONF_NAME_OVERRIDES))
    api = _build_api(hass, entry, overrides)
    try:
        await api.async_connect()
    except TapoIrError as err:
        ir.async_create_issue(
            hass,
            DOMAIN,
            f"{REPAIR_SHARED_PARENT_UNAVAILABLE}_{entry.entry_id}",
            is_fixable=False,
            severity=ir.IssueSeverity.WARNING,
            translation_key=REPAIR_SHARED_PARENT_UNAVAILABLE,
            translation_placeholders={"hub": entry.title},
        )
        raise ConfigEntryNotReady(str(err)) from err

    coordinator = TapoIrCoordinator(
        hass,
        entry,
        api,
        entry.options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL),
    )
    try:
        await coordinator.async_config_entry_first_refresh()
    except (Exception, asyncio.CancelledError):
        await coordinator.async_shutdown()
        raise
    ir.async_delete_issue(
        hass,
        DOMAIN,
        f"{REPAIR_SHARED_PARENT_UNAVAILABLE}_{entry.entry_id}",
    )
    entry.runtime_data = coordinator

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_update_listener))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload platforms and resources owned by one config entry."""
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        coordinator: TapoIrCoordinator = entry.runtime_data
        await coordinator.async_shutdown()
    return unloaded


async def async_remove_config_entry_device(
    hass: HomeAssistant,
    entry: ConfigEntry,
    device_entry: DeviceEntry,
) -> bool:
    """Allow removal only after a hub or remote is no longer reported."""
    coordinator = getattr(entry, "runtime_data", None)
    if not isinstance(coordinator, TapoIrCoordinator):
        return False
    active_ids = {coordinator.hub_id, *(coordinator.data or {})}
    integration_ids = {
        identifier
        for identifier in device_entry.identifiers
        if identifier[0] in {DOMAIN, coordinator.identifier_domain}
    }
    return bool(integration_ids) and all(
        identifier[1] not in active_ids for identifier in integration_ids
    )


async def async_remove_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
) -> None:
    """Remove config-entry-scoped repair issues."""
    ir.async_delete_issue(
        hass,
        DOMAIN,
        f"{REPAIR_SHARED_PARENT_UNAVAILABLE}_{entry.entry_id}",
    )


async def _async_update_listener(
    hass: HomeAssistant, entry: ConfigEntry
) -> None:
    await hass.config_entries.async_reload(entry.entry_id)
