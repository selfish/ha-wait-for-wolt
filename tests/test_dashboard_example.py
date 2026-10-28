"""Execute the actual README map template with Home Assistant helpers."""

from pathlib import Path

import pytest
import yaml
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity import entity_sources
from homeassistant.helpers.template import Template
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.wait_for_wolt.const import DOMAIN


def map_example() -> dict:
    """Keep the tested template and the copy/paste example identical."""
    readme = (Path(__file__).resolve().parents[1] / "README.md").read_text()
    section = readme.split("<!-- active-delivery-map:start -->")[1].split(
        "<!-- active-delivery-map:end -->"
    )[0]
    return yaml.safe_load(section.split("```yaml\n")[1].split("```")[0])


@pytest.mark.parametrize("active_count", [0, 1, 2])
async def test_readme_dynamic_map_filters_routes(
    hass: HomeAssistant,
    active_count: int,
) -> None:
    """Follow renamed IDs and multiple orders, ignoring unavailable/terminal GPS."""
    entry = MockConfigEntry(domain=DOMAIN, data={})
    entry.add_to_hass(hass)
    registry = er.async_get(hass)
    expected = ["zone.home"]
    for order_index in range(3):
        for role in ("courier", "pickup", "destination"):
            entity = registry.async_get_or_create(
                "sensor",
                DOMAIN,
                f"order-{order_index}-{role}",
                config_entry=entry,
                suggested_object_id=f"renamed_{order_index}_{role}",
            )
            attributes = {"route_point_type": role, "order_status_type": "IN_PROGRESS"}
            # Courier still withheld by Wolt. Other active routes have synthetic GPS.
            if role != "courier":
                attributes.update(latitude=12.345, longitude=67.89)
            if order_index >= active_count:
                attributes["order_status_type"] = "DELIVERED"
            elif role != "courier":
                expected.append(entity.entity_id)
            entity_sources(hass)[entity.entity_id] = {"domain": DOMAIN}
            hass.states.async_set(entity.entity_id, "route", attributes)
    config = map_example()
    assert config["card"]["hours_to_show"] == 0
    assert config["card_param"] == "entities"
    result = Template(config["filter"]["template"], hass).async_render()
    assert result == expected


async def test_readme_map_adds_courier_only_when_numeric_gps(
    hass: HomeAssistant,
) -> None:
    """Unknown coordinates never generate a fictional marker at zero."""
    entry = MockConfigEntry(domain=DOMAIN, data={})
    entry.add_to_hass(hass)
    registry = er.async_get(hass)
    entity = registry.async_get_or_create(
        "sensor",
        DOMAIN,
        "courier",
        config_entry=entry,
    )
    attributes = {
        "route_point_type": "courier",
        "order_status_type": "IN_PROGRESS",
        "latitude": "unknown",
        "longitude": None,
    }
    entity_sources(hass)[entity.entity_id] = {"domain": DOMAIN}
    hass.states.async_set(entity.entity_id, "8", attributes)
    template = Template(map_example()["filter"]["template"], hass)
    assert template.async_render() == ["zone.home"]
    attributes.update(latitude=12.345, longitude=67.89)
    hass.states.async_set(entity.entity_id, "8", attributes)
    assert template.async_render() == ["zone.home", entity.entity_id]
    hass.states.async_set(entity.entity_id, "unavailable", attributes)
    assert template.async_render() == ["zone.home"]
