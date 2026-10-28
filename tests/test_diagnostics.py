"""Tests for privacy-preserving Wolt diagnostics."""

import json
from datetime import timedelta
from unittest.mock import Mock

from homeassistant.const import CONF_NAME
from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.wait_for_wolt.const import (
    CONF_BEARER_TOKEN,
    CONF_CLIENT_ID,
    CONF_REFRESH_TOKEN,
    CONF_SESSION_ID,
    CONF_VENUE_IDS,
    DOMAIN,
)
from custom_components.wait_for_wolt.coordinator import (
    WoltCoordinatorData,
    WoltRuntimeData,
)
from custom_components.wait_for_wolt.diagnostics import (
    async_get_config_entry_diagnostics,
)


async def test_diagnostics_expose_counts_without_credentials_or_order_pii(
    hass: HomeAssistant,
) -> None:
    """Keep diagnostics useful without serializing private Wolt payloads."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={
            CONF_NAME: "Private account name",
            CONF_SESSION_ID: "private-session-id",
            CONF_BEARER_TOKEN: "private-access-token",
            CONF_CLIENT_ID: "private-client-id",
            CONF_REFRESH_TOKEN: "private-refresh-token",
            "legacy_location_entities": ["private-purchase-id"],
            "future_secret": {"value": "private-access-token"},
        },
        options={CONF_VENUE_IDS: ["private-venue-slug"]},
    )
    coordinator = Mock()
    coordinator.data = WoltCoordinatorData(
        orders={
            "private-purchase-id": {
                "purchase_id": "private-purchase-id",
                "address": "Private address",
            }
        },
        active_order_ids=frozenset({"private-purchase-id"}),
        details={
            "private-purchase-id": {
                "driver_name": "Private courier",
                "items": [{"name": "Private item"}],
            }
        },
    )
    coordinator.last_update_success = True
    coordinator.rich_tracking_failures = {
        "private-purchase-id": ("authentication", 403),
        "private-other-order": ("invalid_payload", None),
    }
    coordinator.update_interval = timedelta(seconds=30)
    entry.runtime_data = WoltRuntimeData(Mock(), coordinator)

    diagnostics = await async_get_config_entry_diagnostics(hass, entry)
    serialized = json.dumps(diagnostics)

    for private_value in (
        "Private account name",
        "private-session-id",
        "private-access-token",
        "private-client-id",
        "private-refresh-token",
        "private-venue-slug",
        "private-purchase-id",
        "Private address",
        "Private courier",
        "Private item",
    ):
        assert private_value not in serialized
    assert diagnostics["tracking"] == {
        "named_active_order_count": 0,
        "pickup_coordinate_sources": {},
        "rich_failure_categories": {"authentication": 1, "invalid_payload": 1},
        "rich_http_status_counts": {"403": 1},
    }
    assert diagnostics["coordinator"] == {
        "last_update_success": True,
        "known_order_count": 1,
        "active_order_count": 1,
        "rich_detail_count": 1,
        "update_interval_seconds": 30,
    }


async def test_diagnostics_before_first_snapshot(hass: HomeAssistant) -> None:
    """An unloaded/failed first poll has no snapshot and no private data to emit."""
    entry = MockConfigEntry(domain=DOMAIN, data={})
    coordinator = Mock(data=None, update_interval=None, last_update_success=False)
    coordinator.rich_tracking_failures = {}
    entry.runtime_data = WoltRuntimeData(Mock(), coordinator)
    result = await async_get_config_entry_diagnostics(hass, entry)
    assert result["coordinator"]["known_order_count"] == 0
    assert result["coordinator"]["active_order_count"] == 0
    assert result["coordinator"]["update_interval_seconds"] is None
    assert result["tracking"]["named_active_order_count"] == 0


async def test_diagnostics_count_sources_without_values(hass: HomeAssistant) -> None:
    """Unknown future source/reason strings are not a path for payload leakage."""
    entry = MockConfigEntry(domain=DOMAIN, data={})
    coordinator = Mock(last_update_success=True, update_interval=timedelta(seconds=30))
    coordinator.rich_tracking_failures = {
        "private-id": ("private-error", "private-status")
    }
    coordinator.data = WoltCoordinatorData(
        orders={"private-id": {"venue": {"name": "Private cafe"}}},
        active_order_ids=frozenset({"private-id"}),
        details={},
        pickups={
            "private-id": {
                "latitude": 12.345,
                "longitude": 67.89,
                "coordinate_source": "wolt_order_details",
            },
            "other": {"latitude": 12.345, "longitude": 67.89},
            "future": {
                "latitude": 12.345,
                "longitude": 67.89,
                "coordinate_source": "Private source",
            },
        },
    )
    entry.runtime_data = WoltRuntimeData(Mock(), coordinator)
    result = await async_get_config_entry_diagnostics(hass, entry)
    assert result["tracking"] == {
        "named_active_order_count": 1,
        "pickup_coordinate_sources": {"wolt_order_details": 1, "wolt_venue_json_ld": 1},
        "rich_failure_categories": {},
        "rich_http_status_counts": {},
    }
    serialized = json.dumps(result)
    assert "private" not in serialized.lower()
    assert "12.345" not in serialized
    assert "67.89" not in serialized
