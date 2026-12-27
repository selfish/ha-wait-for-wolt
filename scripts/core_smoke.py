"""Exercise a packaged integration in real Core with synthetic Wolt I/O only."""

import asyncio
import sys
import tempfile
import zipfile
from pathlib import Path
from unittest.mock import AsyncMock, patch

from homeassistant import bootstrap, runner
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util


async def exercise(directory):
    hass = await bootstrap.async_setup_hass(
        runner.RuntimeConfig(config_dir=directory, skip_pip=True)
    )
    assert (
        hass and not hass.config.safe_mode and "marketplace" in hass.config.components
    )
    await hass.async_start()
    try:
        from custom_components.wait_for_wolt.api import WoltApi
        from custom_components.wait_for_wolt.const import DOMAIN

        oid = "a" * 24
        order = {
            "purchase_id": oid,
            "telemetry": {"order_status_type": "IN_PROGRESS"},
            "items": [{"count": 2}],
            "venue": {"name": "Demo Kitchen"},
        }
        with (
            patch.object(
                WoltApi, "fetch_orders", AsyncMock(return_value=[order])
            ) as api,
            patch.object(WoltApi, "fetch_order_details", AsyncMock(return_value={})),
        ):
            result = await hass.config_entries.flow.async_init(
                DOMAIN, context={"source": "user"}
            )
            result = await hass.config_entries.flow.async_configure(
                result["flow_id"],
                {
                    "name": "Test",
                    "refresh_token": "synthetic",
                    "bearer_token": "",
                    "session_id": "",
                    "venue_ids": "",
                },
            )
            assert result["type"] == "create_entry", result["type"]
            entry = result["result"]
            await hass.async_block_till_done()
            assert entry.state.value == "loaded", entry.state
            registry = er.async_get(hass)

            def rows():
                return er.async_entries_for_config_entry(registry, entry.entry_id)

            assert len(rows()) == 3
            assert all(
                "Demo Kitchen" in hass.states.get(row.entity_id).name for row in rows()
            )
            original = {row.entity_id for row in rows()}
            result = await hass.config_entries.flow.async_init(
                DOMAIN,
                context={"source": "reauth", "entry_id": entry.entry_id},
                data=entry.data,
            )
            assert result["step_id"] == "reauth_confirm"
            result = await hass.config_entries.flow.async_configure(
                result["flow_id"], {"refresh_token": "synthetic-replacement"}
            )
            assert result["reason"] == "reauth_successful"
            await hass.async_block_till_done()
            assert (
                entry.data["refresh_token"] == "synthetic-replacement"
                and entry.state.value == "loaded"
            )
            assert original == {row.entity_id for row in rows()}
            api.return_value = [
                {**order, "telemetry": {"order_status_type": "DELIVERED"}}
            ]
            await entry.runtime_data.coordinator.async_refresh()
            r = entry.runtime_data.retention
            r.since[oid] = dt_util.utcnow().timestamp() - 8 * 86400

            async def clean(preview):
                return await hass.services.async_call(
                    DOMAIN,
                    "cleanup_orders",
                    {"config_entry_id": entry.entry_id, "dry_run": preview},
                    blocking=True,
                    return_response=True,
                )

            preview = await clean(True)
            assert preview["eligible_entities"] == 3 and len(rows()) == 3, preview
            assert (await clean(False))["removed_entities"] == 3
            await hass.async_block_till_done()
            assert not rows()
            assert await hass.config_entries.async_reload(entry.entry_id)
            await hass.async_block_till_done()
            assert not rows()
            print(
                "Core smoke OK: setup, reauth, venue names, 3 entities, preview, removal, reload"
            )
    finally:
        await hass.async_stop(force=True)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        with zipfile.ZipFile(sys.argv[1]) as bundle:
            bundle.extractall(Path(tmp) / "custom_components" / "wait_for_wolt")
        (Path(tmp) / "configuration.yaml").write_text(
            "homeassistant:\n  name: Test\nlogger:\n  default: warning\n"
        )
        sys.path.insert(0, tmp)
        asyncio.run(exercise(tmp))
