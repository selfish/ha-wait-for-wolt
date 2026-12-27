"""Real Core registry lifecycle and cross-entry isolation with synthetic orders."""

from datetime import timedelta
from unittest.mock import AsyncMock, Mock, patch

import pytest
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.wait_for_wolt.api import WoltApi, WoltConnectionError
from custom_components.wait_for_wolt.const import DOMAIN
from custom_components.wait_for_wolt.retention import (
    history_proves_terminal,
    registry_groups,
)

OID = "a" * 24
OTHER = "b" * 24


def order(oid, state="IN_PROGRESS"):
    return {
        "purchase_id": oid,
        "venue": {"name": "Example"},
        "telemetry": {"order_status_type": state},
        "items": [{"count": 2}],
    }


@pytest.fixture
async def orders():
    with (
        patch.object(
            WoltApi, "fetch_orders", AsyncMock(return_value=[order(OID)])
        ) as api,
        patch.object(
            WoltApi,
            "fetch_order_details",
            AsyncMock(
                return_value={
                    "venue_coordinates": [34, 12],
                    "_drivers": [{"location": [35, 13], "delivering_your_order": True}],
                }
            ),
        ),
    ):
        yield api


async def setup(hass, **options):
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={"bearer_token": "synthetic", "refresh_token": "synthetic"},
        options=options,
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def finish(hass, entry, orders):
    orders.return_value = [order(OID, "DELIVERED")]
    await entry.runtime_data.coordinator.async_refresh()
    await hass.async_block_till_done()
    retention = entry.runtime_data.retention
    assert OID in retention.since
    assert (await retention.cleanup())["eligible_orders"] == 0
    retention.since[OID] -= 8 * 86400
    return retention


@pytest.mark.parametrize(
    ("maps", "money", "size"), [(False, False, 3), (True, False, 5), (True, True, 8)]
)
async def test_purge_whole_order_and_rediscover_only_when_active(
    hass, orders, maps, money, size
):
    entry = await setup(hass, tracking_maps=maps, financial_sensors=money)
    groups = registry_groups(hass, entry)
    assert len(groups[OID]) == size
    assert all(r.disabled_by is None for r in groups[OID])
    device_id = next(r.device_id for r in groups[OID] if r.device_id)
    retention = await finish(hass, entry, orders)

    async def service(**kwargs):
        return await hass.services.async_call(
            DOMAIN,
            "cleanup_orders",
            {"config_entry_id": entry.entry_id, **kwargs},
            blocking=True,
            return_response=True,
        )

    report = await service()
    assert report["eligible_entities"] == size and report["removed_entities"] == 0
    assert OID not in str(report) and "Example" not in str(report)
    assert registry_groups(hass, entry) == groups
    assert (await service(dry_run=False))["removed_entities"] == size
    await hass.async_block_till_done()
    assert not registry_groups(hass, entry) and not retention.since
    assert dr.async_get(hass).async_get(device_id) is None
    assert all(hass.states.get(row.entity_id) is None for row in groups[OID])
    assert (await service(dry_run=False))["removed_orders"] == 0
    await entry.runtime_data.coordinator.async_refresh()
    await hass.async_block_till_done()
    assert not registry_groups(hass, entry)
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert not registry_groups(hass, entry)
    orders.return_value = [order(OID)]
    await entry.runtime_data.coordinator.async_refresh()
    await hass.async_block_till_done()
    assert {r.entity_id for r in registry_groups(hass, entry)[OID]} == {
        r.entity_id for r in groups[OID]
    }


@pytest.mark.parametrize(
    "block",
    [
        "name",
        "label",
        "device",
        "reference",
        "external",
        "shared",
        "stale",
        "missing",
        "active",
        "invalid",
        "off",
        "failed",
        "disabled",
        "alias",
        "renamed",
        "prefixed_rename",
        "exposed",
    ],
)
async def test_cleanup_fails_closed(hass, orders, block):
    entry = await setup(
        hass, tracking_maps=True, retention_days=0 if block == "off" else 7
    )
    r = await finish(hass, entry, orders)
    rows = registry_groups(hass, entry)[OID]
    reg = er.async_get(hass)
    devices = dr.async_get(hass)
    eid = rows[0].entity_id
    did = next(row.device_id for row in rows if row.device_id)
    if block == "name":
        reg.async_update_entity(eid, name="Keep this")
    if block == "renamed":
        reg.async_update_entity(eid, new_entity_id="sensor.saved_order")
    if block == "prefixed_rename":
        reg.async_update_entity(eid, new_entity_id="sensor.wolt_my_saved_order")
    if block == "exposed":
        reg.async_update_entity_options(eid, "cloud.alexa", {"should_expose": True})
    if block == "label":
        reg.async_update_entity(eid, labels={"keep"})
    if block == "device":
        devices.async_update_device(did, name_by_user="my device")
    if block == "external":
        reg.async_get_or_create("sensor", "other", "external", device_id=did)
    if block == "alias":
        reg.async_get_or_create("sensor", DOMAIN, "wolt_" + OID, config_entry=entry)
    if block == "shared":
        other = MockConfigEntry(domain=DOMAIN, data={})
        other.add_to_hass(hass)
        if hasattr(devices, "async_get_device_by_identifier"):
            devices.async_update_device(did, new_config_entry_id=other.entry_id)
        else:
            devices.async_update_device(did, add_config_entry_id=other.entry_id)
    if block in ("missing", "active", "invalid"):
        orders.return_value = (
            []
            if block == "missing"
            else [order(OID, "IN_PROGRESS" if block == "active" else "???")]
        )
        await r.coordinator.async_refresh()
        if block != "missing":
            assert OID not in r.since
    if block == "stale":
        r.coordinator.last_success -= timedelta(minutes=5)
    if block == "failed":
        r.coordinator.last_update_success = False
    if block == "disabled":
        reg.async_update_entity(eid, hidden_by=er.RegistryEntryHider.USER)
    before = {
        (r.entity_id, r.config_entry_id, r.device_id, r.id)
        for r in reg.entities.values()
        if r.platform == DOMAIN
    }
    if block in ("failed", "stale"):
        with pytest.raises(ServiceValidationError):
            await r.cleanup(dry_run=False)
    else:
        with patch(
            "custom_components.wait_for_wolt.retention.references",
            AsyncMock(return_value=eid if block == "reference" else ""),
        ):
            assert (await r.cleanup(dry_run=False))["removed_orders"] == 0
    assert {
        (r.entity_id, r.config_entry_id, r.device_id, r.id)
        for r in reg.entities.values()
        if r.platform == DOMAIN
    } == before
    assert devices.async_get(did)
    assert before


async def test_clock_and_legacy_disabled_sensor_survive_reload(hass, orders):
    entry = await setup(hass)
    reg = er.async_get(hass)
    saved = reg.async_get_or_create(
        "sensor",
        DOMAIN,
        f"{entry.entry_id}_{OID}_item_count",
        config_entry=entry,
        disabled_by=er.RegistryEntryDisabler.USER,
        suggested_object_id="wolt_order_example_item_count",
    )
    retention = await finish(hass, entry, orders)
    await retention.store.async_save(dict(retention.since))
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert retention.closed
    assert reg.async_get(saved.entity_id).disabled_by == er.RegistryEntryDisabler.USER
    r = entry.runtime_data.retention
    assert r.since == retention.since
    await r.sweep(dt_util.utcnow())
    await hass.async_block_till_done()
    assert not registry_groups(hass, entry)


async def test_cannot_apply_superseded_snapshot(hass, orders):
    entry = await setup(hass)
    r = await finish(hass, entry, orders)

    async def race(*args):
        orders.return_value = [order(OID)]
        await r.coordinator.async_refresh()
        return ""

    with (
        patch("custom_components.wait_for_wolt.retention.references", race),
        pytest.raises(ServiceValidationError),
    ):
        await r.cleanup(dry_run=False)
    assert registry_groups(hass, entry)[OID]


async def test_outage_does_not_toggle_history_or_publish_stale_routes(hass, orders):
    orders.return_value = [order(OID), order(OTHER)]
    entry = await setup(hass, tracking_maps=True)
    orders.return_value = [order(OID, "DELIVERED"), order(OTHER)]
    coordinator = entry.runtime_data.coordinator
    await coordinator.async_refresh()
    rows = registry_groups(hass, entry)

    def states(oid):
        return {r.entity_id: hass.states.get(r.entity_id) for r in rows[oid]}

    before = states(OID)
    assert any("latitude" in s.attributes for s in states(OTHER).values())
    orders.side_effect = WoltConnectionError("synthetic")
    await coordinator.async_refresh()
    assert not coordinator.last_update_success
    assert all(
        s.state == "unavailable" and "latitude" not in s.attributes
        for s in states(OTHER).values()
    )
    assert before == states(OID)
    orders.side_effect = None
    await coordinator.async_refresh()
    assert before == states(OID) and coordinator.recoveries == 1
    assert coordinator.poll_errors == {"connection": 1}


@pytest.mark.parametrize(
    ("seq", "ok"),
    [
        ([], False),
        (["delivered"], True),
        (["unknown"], False),
        (["delivered", "unavailable", "delivered"], True),
        (["delivered", "preparing", "delivered"], False),
    ],
)
def test_history_migration_evidence(seq, ok):
    cutoff = dt_util.utcnow() - timedelta(days=7)
    rows = [
        Mock(state=s, last_changed=cutoff + timedelta(days=i))
        for i, s in enumerate(seq)
    ]
    assert history_proves_terminal(rows, cutoff) is ok
    assert not history_proves_terminal(rows, cutoff - timedelta(seconds=1))
