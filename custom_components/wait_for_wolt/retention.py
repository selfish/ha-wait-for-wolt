"""Retire complete purchase groups, never an arbitrary sensor or a missing order."""

from __future__ import annotations

import asyncio
import logging
import re
from collections import defaultdict
from collections.abc import Callable
from datetime import datetime, timedelta
from functools import partial

import voluptuous as vol
from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.core import HomeAssistant, ServiceCall, SupportsResponse, callback
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.helpers.service import async_register_admin_service
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util
from homeassistant.util import slugify

from .const import DOMAIN
from .coordinator import confirmed_terminal
from .facts import venue_name
from .privacy import is_purchase_id

_LOGGER = logging.getLogger(__name__)
ROLES = frozenset(
    {
        "status",
        "eta",
        "delivery",
        "pickup",
        "destination",
        "item_count",
        "total",
        "delivery_fee",
        "service_fee",
    }
)
FINAL_STATES = frozenset({"delivered", "cancelled", "failed"})


def store_for(hass, entry):
    return Store(hass, 1, f"{DOMAIN}.terminal.{entry.entry_id}", private=True)


def registry_groups(hass, entry):
    """Use the owner and exact identity, not a prefix match against friendly IDs."""
    groups = defaultdict(list)
    prefix = f"{entry.entry_id}_"
    for row in er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id):
        if (
            row.platform != DOMAIN
            or row.domain != "sensor"
            or not row.unique_id.startswith(prefix)
        ):
            continue
        oid, _, role = row.unique_id[len(prefix) :].partition("_")
        if is_purchase_id(oid) and role in ROLES:
            groups[oid].append(row)
    return groups


def history_proves_terminal(states, cutoff: datetime) -> bool:
    """A terminal state at the boundary, with no intervening active status."""
    return bool(
        states
        and states[0].last_changed <= cutoff
        and states[0].state in FINAL_STATES
        and all(s.state in FINAL_STATES or s.state == "unavailable" for s in states)
    )


async def past_completions(hass, groups, cutoff):
    """Optional, explicitly requested one-time migration. Never query payment or GPS."""
    if "recorder" not in hass.config.components:
        raise ServiceValidationError("Recorder is required for history verification")
    from homeassistant.components.recorder import get_instance, history

    sensors = {
        r.entity_id: oid
        for oid, rows in groups.items()
        for r in rows
        if r.unique_id.endswith("_status")
    }
    if not sensors:
        return set()
    result = await get_instance(hass).async_add_executor_job(
        partial(
            history.get_significant_states,
            hass,
            cutoff,
            entity_ids=list(sensors),
            no_attributes=True,
        )
    )
    return {
        oid
        for eid, oid in sensors.items()
        if history_proves_terminal(result.get(eid), cutoff)
    }


async def references(hass):
    """Include literal dashboard and template targets missed by Core's related search."""
    from homeassistant.components.lovelace.const import LOVELACE_DATA, ConfigNotFound

    text = []
    if (data := hass.data.get(LOVELACE_DATA)) is not None:
        for dashboard in list(data.dashboards.values()):
            try:
                text.append(str(await dashboard.async_load(False)))
            except ConfigNotFound:
                continue  # an unconfigured/auto-generated dashboard
    elif "lovelace" in hass.config.components:
        raise HomeAssistantError("Dashboard references unavailable")
    for domain in ("automation", "script"):
        if (component := hass.data.get(domain)) is not None:
            text.extend(str(getattr(e, "raw_config", None)) for e in component.entities)
    return "\n".join(text)


def order_device(devices, entry, oid):
    identifier = (DOMAIN, f"{entry.entry_id}:{oid}")
    if hasattr(devices, "async_get_device_by_identifier"):
        return devices.async_get_device_by_identifier(identifier, entry.entry_id)
    return devices.async_get_device(identifiers={identifier})


def default_identity(row, entry, oid, device):
    """Only retire generated IDs, including HA collision suffixes and old generic names."""
    role = row.unique_id[len(entry.entry_id) + len(oid) + 2 :]
    label = venue_name(entry.runtime_data.coordinator.data.orders[oid])
    if role in {"pickup", "delivery", "destination"}:
        names = {f"Wolt {role} order", f"Wolt {role} {label or 'order'}"}
    else:
        suffix = {"eta": "Estimated arrival", "total": "Order total"}.get(
            role, role.replace("_", " ")
        )
        names = {
            f"{name} {suffix}"
            for name in ("Wolt order", device.name, f"Wolt order {label or ''}")
            if name
        }
    return any(
        re.fullmatch(
            r"sensor\." + re.escape(slugify(name)) + r"(?:_[0-9]+)?", row.entity_id
        )
        for name in names
    )


def exposed(hass, entity_id):
    from homeassistant.components.homeassistant.const import DATA_EXPOSED_ENTITIES
    from homeassistant.components.homeassistant.exposed_entities import (
        async_get_entity_settings,
    )

    if DATA_EXPOSED_ENTITIES not in hass.data:
        return "homeassistant" in hass.config.components
    return any(
        v.get("should_expose")
        for v in async_get_entity_settings(hass, entity_id).values()
    )


def protected(hass, entry, oid, rows, text):
    """A single customization, dependency or ambiguous identity protects the whole set."""
    from homeassistant.components.search import ItemType, Searcher
    from homeassistant.helpers.entity import entity_sources

    registry = er.async_get(hass)
    devices = dr.async_get(hass)
    device = order_device(devices, entry, oid)
    if (
        not device
        or (
            device.config_entry_id != entry.entry_id
            or device.composite_device_id is not None
            if hasattr(device, "config_entry_id")
            else device.config_entries != {entry.entry_id}
        )
        or device.name_by_user
        or device.area_id
        or device.labels
        or device.disabled_by
        or device.id in text
        or device.connections
        or len(device.identifiers) != 1
        or device.via_device_id
    ):
        return True
    if hasattr(
        dr, "async_entries_for_parent_device"
    ) and dr.async_entries_for_parent_device(devices, device.id):
        return True
    if not any(
        r.unique_id.endswith("_status") and r.device_id == device.id for r in rows
    ):
        return True
    ids = {r.entity_id for r in rows}
    if any(
        r.entity_id not in ids
        for r in er.async_entries_for_device(
            registry, device.id, include_disabled_entities=True
        )
    ):
        return True
    if any(
        registry.async_get_entity_id("sensor", DOMAIN, f"wolt_{prefix}{oid}")
        for prefix in ("", "pickup_", "destination_")
    ):
        return True
    sources = entity_sources(hass)

    def related(item, target):
        links = Searcher(hass, sources).async_search(item, target)
        return any(
            links.get(k) for k in ("automation", "script", "scene", "group", "person")
        )

    if related(ItemType.DEVICE, device.id):
        return True
    for row in rows:
        if (
            row.device_id not in (None, device.id)
            or row.name
            or row.icon
            or row.labels
            or row.area_id
            or any(isinstance(alias, str) for alias in row.aliases)
            or row.hidden_by
            or row.device_class
            or row.categories
            or not default_identity(row, entry, oid, device)
            or exposed(hass, row.entity_id)
            or row.id in text
            or re.search(r"(?<!\w)" + re.escape(row.entity_id) + r"(?!\w)", text)
            or related(ItemType.ENTITY, row.entity_id)
        ):
            return True
        for key, value in row.options.items():
            if key in ("cloud.google_assistant", "conversation") and value == {
                "should_expose": False
            }:
                continue
            if key == "sensor" and set(value) <= {"suggested_display_precision"}:
                continue
            return True
    return False


class Retention:
    """Persist only first confirmed terminal observation times, scoped per account."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry):
        self.hass = hass
        self.entry = entry
        self.coordinator = entry.runtime_data.coordinator
        self.store = store_for(hass, entry)
        self.since: dict[str, float] = {}
        self.forget: list[Callable[[str], None]] = []
        self.lock = asyncio.Lock()
        self.tracked: set[str] = set()
        self.closed = False

    @property
    def days(self):
        value = self.entry.options.get("retention_days", 7)
        return value if type(value) is int and 0 <= value <= 365 else 0

    async def start(self):
        self.tracked = set(registry_groups(self.hass, self.entry))
        saved = await self.store.async_load() or {}
        self.since = {
            k: t
            for k, t in saved.items()
            if k in self.tracked
            and type(t) in (int, float)
            and 0 < t <= dt_util.utcnow().timestamp()
        }
        self.observe()
        self.entry.async_on_unload(self.coordinator.async_add_listener(self.observe))
        self.entry.async_on_unload(
            async_track_time_interval(self.hass, self.sweep, timedelta(hours=1))
        )
        self.entry.async_on_unload(self.close)

    @callback
    def close(self):
        self.closed = True

    @callback
    def observe(self):
        if self.closed or not self.coordinator.last_update_success:
            return
        data = self.coordinator.data
        self.tracked.update(k for k in data.active_order_ids if is_purchase_id(k))
        now = dt_util.utcnow().timestamp()
        prior = self.since.copy()
        for oid in self.tracked.intersection(data.orders):
            if oid not in data.active_order_ids and confirmed_terminal(
                data.orders[oid]
            ):
                self.since.setdefault(oid, now)
            else:
                self.since.pop(oid, None)
        if prior != self.since:
            self.store.async_delay_save(lambda: dict(self.since), 5)
        self.metrics(now)

    def metrics(self, now):
        self.coordinator.retention_counts.update(
            {
                "retention_days": self.days,
                "retained_orders": len(
                    self.tracked - self.coordinator.data.active_order_ids
                ),
                "confirmed_terminal": len(self.since),
                "past_retention": sum(
                    1
                    for k, t in self.since.items()
                    if self.days
                    and now - t >= self.days * 86400
                    and k in self.coordinator.data.orders
                ),
            }
        )

    async def sweep(self, now):
        if not self.days or self.closed or not self.coordinator.last_update_success:
            return
        if not any(
            now.timestamp() - t >= self.days * 86400 for t in self.since.values()
        ):
            return
        try:
            await self.cleanup(dry_run=False)
        except HomeAssistantError, OSError:
            _LOGGER.info("Order cleanup deferred: snapshot or dependencies unavailable")

    def check_snapshot(self):
        if (
            self.closed
            or self.entry.state is not ConfigEntryState.LOADED
            or not self.coordinator.last_update_success
            or self.coordinator.last_success is None
            or dt_util.utcnow() - self.coordinator.last_success > timedelta(minutes=2)
        ):
            raise ServiceValidationError("A current, successful Wolt poll is required")

    async def cleanup(self, *, dry_run: bool = True, use_history: bool = False):
        async with self.lock:
            self.check_snapshot()
            hass = self.hass
            groups = registry_groups(hass, self.entry)
            cutoff = dt_util.utcnow() - timedelta(days=self.days)
            data = self.coordinator.data
            eligible = {
                k
                for k in groups
                if self.days
                and k in data.orders
                and k not in data.active_order_ids
                and confirmed_terminal(data.orders[k])
            }
            aged = {
                k
                for k in eligible
                if k in self.since and self.since[k] <= cutoff.timestamp()
            }
            if use_history and eligible:
                aged.update(
                    await past_completions(
                        hass, {k: groups[k] for k in eligible}, cutoff
                    )
                )
            text = await references(hass) if aged else ""
            # Re-check after the last await, then validate the entire plan before
            # touching either registry. No await can race the removals below.
            self.check_snapshot()
            if data is not self.coordinator.data or groups != registry_groups(
                hass, self.entry
            ):
                raise ServiceValidationError("Wolt snapshot changed; retry cleanup")
            plans = {
                oid: groups[oid]
                for oid in aged
                if not protected(hass, self.entry, oid, groups[oid], text)
            }
            count = sum(map(len, plans.values()))
            result = {
                "dry_run": dry_run,
                "retention_days": self.days,
                "eligible_orders": len(plans),
                "eligible_entities": count,
                "protected_orders": len(aged) - len(plans),
                "removed_orders": 0,
                "removed_entities": 0,
            }
            self.coordinator.retention_counts["last_check_eligible"] = len(plans)
            if dry_run or not plans:
                return result
            registry = er.async_get(hass)
            devices = dr.async_get(hass)
            for oid, rows in plans.items():
                device = order_device(devices, self.entry, oid)
                for row in rows:
                    registry.async_remove(row.entity_id)
                devices.async_remove_device(device.id)
                for forget in self.forget:
                    forget(oid)
                self.since.pop(oid, None)
                self.tracked.discard(oid)
            self.metrics(dt_util.utcnow().timestamp())
            self.coordinator.retention_counts["last_check_eligible"] = 0
            await self.store.async_save(dict(self.since))
            return {**result, "removed_orders": len(plans), "removed_entities": count}


def register_cleanup(hass):
    async def handle(call: ServiceCall):
        entry = hass.config_entries.async_get_entry(call.data["config_entry_id"])
        if (
            not entry
            or entry.domain != DOMAIN
            or entry.state is not ConfigEntryState.LOADED
        ):
            raise ServiceValidationError("Select a loaded Wait for Wolt account")
        return await entry.runtime_data.retention.cleanup(
            dry_run=call.data["dry_run"], use_history=call.data["use_history"]
        )

    async_register_admin_service(
        hass,
        DOMAIN,
        "cleanup_orders",
        handle,
        vol.Schema(
            {
                vol.Required("config_entry_id"): str,
                vol.Optional("dry_run", default=True): bool,
                vol.Optional("use_history", default=False): bool,
            }
        ),
        supports_response=SupportsResponse.ONLY,
    )
