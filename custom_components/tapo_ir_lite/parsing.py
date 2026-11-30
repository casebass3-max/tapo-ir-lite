"""Pure parsing helpers for Tapo H1xx IR child records (no network code)."""
from __future__ import annotations

import base64
from typing import Any

from .ac import parse_ac_status
from .const import IR_CATEGORY
from .naming import (
    humanize_key_label,
    humanize_remote_name,
    slugify,
)


def parse_child_devices(
    raw: dict[str, Any],
    overrides: dict[str, str] | None = None,
) -> list[dict[str, Any]]:
    """Normalize child remotes and their key metadata."""
    devices: list[dict[str, Any]] = []
    for child in raw.get("child_device_list", []):
        if child.get("category") != IR_CATEGORY or not child.get("device_id"):
            continue

        device_id = str(child["device_id"])
        key_list = child.get("key_list") or []
        remote_name = humanize_remote_name(
            device_id,
            child.get("nickname"),
            [str(key.get("name", "")) for key in key_list],
            overrides,
        )
        keys: list[dict[str, Any]] = []
        used_labels: dict[str, int] = {}
        used_legacy_slugs: dict[str, int] = {}
        for position, key in enumerate(key_list, start=1):
            protocol_name = str(key.get("name") or f"key_{position}")
            label, label_source = humanize_key_label(
                protocol_name, key.get("display_name"), position
            )
            label_key = label.casefold()
            used_labels[label_key] = used_labels.get(label_key, 0) + 1
            if used_labels[label_key] > 1:
                label = f"{label} ({used_labels[label_key]})"
            raw_display_name = key.get("display_name", "")
            try:
                legacy_label = (
                    base64.b64decode(raw_display_name).decode("utf-8")
                    or protocol_name
                )
            except Exception:
                legacy_label = raw_display_name or protocol_name
            legacy_slug = slugify(legacy_label)
            used_legacy_slugs[legacy_slug] = (
                used_legacy_slugs.get(legacy_slug, 0) + 1
            )
            if used_legacy_slugs[legacy_slug] > 1:
                legacy_slug = (
                    f"{legacy_slug}_{used_legacy_slugs[legacy_slug]}"
                )
            parsed_key: dict[str, Any] = {
                "name": protocol_name,
                "id": key.get("id"),
                "label": label,
                "label_source": label_source,
                "slug": slugify(label),
                "legacy_slug": legacy_slug,
                "icon": pick_icon(label),
                "order": key.get("order", position),
                "type": key.get("type"),
            }
            keys.append(parsed_key)

        device: dict[str, Any] = {
            "device_id": device_id,
            "name": remote_name,
            "slug": slugify(remote_name),
            "model": child.get("model"),
            "category": child.get("category"),
            "key_count": child.get("key_sum", len(keys)),
            "keys": keys,
        }
        if child.get("model") == "AC":
            device["ac_state"] = parse_ac_status(child)
        devices.append(device)

    devices.sort(key=lambda device: device["name"].casefold())
    return devices


_ICON_HINTS: tuple[tuple[str, str], ...] = (
    ("power", "mdi:power"),
    ("mute", "mdi:volume-mute"),
    ("temperature up", "mdi:thermometer-plus"),
    ("temperature down", "mdi:thermometer-minus"),
    ("cool", "mdi:snowflake"),
    ("heat", "mdi:fire"),
    ("fan", "mdi:fan"),
    ("source", "mdi:import"),
    ("input", "mdi:import"),
    ("settings", "mdi:cog"),
    ("menu", "mdi:menu"),
    ("back", "mdi:arrow-left-circle"),
    ("return", "mdi:arrow-left-circle"),
    ("ok", "mdi:checkbox-marked-circle"),
    ("up", "mdi:chevron-up"),
    ("down", "mdi:chevron-down"),
    ("left", "mdi:chevron-left"),
    ("right", "mdi:chevron-right"),
    ("volume up", "mdi:volume-plus"),
    ("volume down", "mdi:volume-minus"),
    ("channel up", "mdi:plus"),
    ("channel down", "mdi:minus"),
)


def pick_icon(label: str) -> str:
    """Choose a conservative Material Design icon from a normalized label."""
    lowered = label.casefold()
    for hint, icon in _ICON_HINTS:
        if lowered == hint:
            return icon
    for hint, icon in _ICON_HINTS:
        if f" {hint} " in f" {lowered} ":
            return icon
    return "mdi:remote"
