"""Default-deny, count-only diagnostics for Wait for Wolt."""

from __future__ import annotations

from collections import Counter
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .facts import venue_name


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: ConfigEntry
) -> dict[str, Any]:
    """Never serialize config data, registry identities or private Wolt payloads."""
    del hass
    coordinator = entry.runtime_data.coordinator
    data = coordinator.data
    interval = coordinator.update_interval
    failures: Counter[str] = Counter()
    statuses: Counter[str] = Counter()
    for category, status in getattr(coordinator, "rich_tracking_failures", {}).values():
        if category in {
            "authentication",
            "rate_limit",
            "http",
            "timeout",
            "connection",
            "invalid_payload",
        }:
            failures[category] += 1
        if type(status) is int and 100 <= status <= 599:
            statuses[str(status)] += 1
    sources: Counter[str] = Counter()
    if data is not None:
        for pickup in data.pickups.values():
            source = pickup.get("coordinate_source") or "wolt_venue_json_ld"
            if source in {"wolt_order_details", "wolt_venue_json_ld"} and all(
                pickup.get(key) is not None for key in ("latitude", "longitude")
            ):
                sources[source] += 1
    operational = {}
    if isinstance(coordinator.poll_successes, int):
        operational = {
            "polls": {
                "successes": coordinator.poll_successes,
                "failures": sum(coordinator.poll_errors.values()),
                "categories": dict(coordinator.poll_errors),
                "http_status_counts": dict(coordinator.poll_statuses),
                "consecutive_failures": coordinator.failures,
                "recoveries": coordinator.recoveries,
                "last_recovery_seconds": coordinator.last_recovery_seconds,
                "retry_seconds": coordinator.retry_seconds,
                "last_success_utc": coordinator.last_success.isoformat()
                if coordinator.last_success
                else None,
            },
            "retention": dict(coordinator.retention_counts),
        }
    return {
        **operational,
        "options": {
            "tracking_maps": entry.options.get(
                "tracking_maps", entry.data.get("tracking_maps")
            )
            is True,
        },
        "coordinator": {
            "last_update_success": coordinator.last_update_success,
            "known_order_count": len(data.orders) if data is not None else 0,
            "active_order_count": len(data.active_order_ids) if data is not None else 0,
            "rich_detail_count": len(data.details) if data is not None else 0,
            "update_interval_seconds": (
                int(interval.total_seconds()) if interval is not None else None
            ),
        },
        "tracking": {
            "named_active_order_count": (
                sum(bool(venue_name(data.orders[key])) for key in data.active_order_ids)
                if data is not None
                else 0
            ),
            "pickup_coordinate_sources": dict(sources),
            "rich_failure_categories": dict(failures),
            "rich_http_status_counts": dict(statuses),
        },
    }
