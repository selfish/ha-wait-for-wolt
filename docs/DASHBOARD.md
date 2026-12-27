# Dashboards, notifications and troubleshooting

The [README map example](../README.md#active-order-map-example) is adapted from a
real auto-entities dashboard, not a list of one customer's purchase IDs. It tracks
new and simultaneous orders automatically. Only auto-entities is required for that
example; card-mod, custom CSS and other dashboard layout cards are not.

## Venue names and versions

`venue_name` is the validated venue label, not customer free text. Prefer it in
notifications. The delivery entity's friendly name also includes the venue unless
you have given it a custom name. Custom names and entity IDs survive updates.
Map-marker `options.name` overrides this label: remove generic names if you want
to distinguish two orders from different venues.

**A successful download is not a running upgrade.** The Marketplace or HACS `installed_version`
and the files on disk can be newer than Python modules still running in HA.
After installing an update, restart Home Assistant. An entry reload alone is not
a reliable way to replace imported Python modules. Check the version in the
integration's downloaded diagnostics (`integration_manifest.version`), the entry's
loaded state, and a successful poll. Do not delete/recreate entities or remove the
integration to repair a missed restart.

## Notifications without false arrival alerts

- Select active delivery entities or the typed status entity; don't use a
  single fixed purchase ID. Multiple simultaneous orders need independent state.
- Use `venue_name`, with `Wolt` only as the missing-label fallback. Do not parse the
  human-readable friendly name for machine logic.
- `is_arriving_soon` means a known ETA of **at most three minutes** while active.
  A missing ETA is not zero. Use a rising edge or a per-order notification tag to
  avoid repeating an alert on every 30-second poll.
- If you intentionally use a different ETA threshold, guard conversion with
  `is_number` or `float(none)`. Never default an unknown ETA to `0`.
- GPS distance is optional: the courier may be withheld or not delivering this
  purchase yet. Only use `dropoff_distance_meters` after checking it is numeric;
  do not require GPS for ETA-based alerts.
- Define variables before referencing them. Keep dependent variables in subsequent
  `variables` actions, rather than assuming a sibling variable was evaluated first.
  This matters for templates such as `distance_meters` → `distance_text`.
- An event-triggered automation can reference `trigger.event`; a time-pattern
  trigger cannot. If an automation has both, guard the trigger type before reading
  event-only fields. Never manually run a notification automation to test it unless
  its dry-run behavior is explicit.
- Keep door actions as explicit user actions. Do not turn an arrival signal into
  automatic unlocking or opening.

A safe ETA expression in an automation's template context is:

```jinja
{% set minutes = states(delivery_entity) | float(none) %}
{{ state_attr(delivery_entity, 'order_status_type') == 'IN_PROGRESS'
   and minutes is not none and 0 <= minutes <= 3 }}
```

Here `delivery_entity` must be the actual per-order delivery-minutes entity ID
selected by your automation. This is an expression, not a complete automation.

## Read the map correctly

Pickup coordinates prefer the authenticated order's `venue_coordinates`. Public
venue JSON-LD is only a fallback. Destination coordinates come from Wolt's actual
order geometry, never from `zone.home`; courier coordinates stay suppressed when
Wolt says the driver is not delivering your order. Coordinates and route metadata
are cleared for inactive/terminal orders. Entity-level disablement and global
tracking consent remain authoritative.

The README example intentionally uses `hours_to_show: 0` so it does not display
historical courier trails. This is a display setting, **not** a retention setting.
Exclude sensitive route entities from recorder separately if desired. Renaming
an entity does not change its integration ownership, so the example continues to
find it. No dashboard can show a legitimate marker when Wolt has not supplied its
coordinates.

## Useful diagnostics, not private payload dumps

Download diagnostics from the integration's menu before opening a support issue.
The custom `data` section contains operational summaries, not raw orders:

- `polls`: successes, failures by category and HTTP status, last success in UTC,
  consecutive failures, retry delay, recovery count and last outage duration in
  seconds. Counters reset when the entry loads.
- `retention`: retained and confirmed terminal counts, age threshold, and the
  eligible count at the last cleanup check. Use the action preview for a current
  count after reference and customization checks.

- `coordinator`: success, known/active order counts, rich-detail count and interval.
- `tracking.named_active_order_count`: separates missing venue payloads from
  dashboard label overrides.
- `tracking.pickup_coordinate_sources`: counts canonical order geometry versus
  public JSON-LD fallback, without coordinates or venue identifiers.
- `tracking.rich_failure_categories` and `rich_http_status_counts`: distinguish
  authentication/403, rate limits/429, connectivity and changed payloads. Counts
  persist during backoff and clear on recovery or terminal cleanup. They describe
  the optional tracking endpoint, not primary account authentication.

The existing warning is emitted once per outage, not every active poll. Safe
DEBUG logs add only category and HTTP status; they never stringify exceptions,
request URLs, response bodies, cookies or tokens. Optional rich failures can
recover while the primary summary keeps working. A historical error count alone
is not evidence of a current outage: check its last timestamp and current poll.

Review the entire downloaded diagnostics envelope before sharing: Home Assistant
adds framework metadata outside this integration's sanitized `data` section (counts, timestamps and settings).
Never post a HAR, raw payload, private location screenshot or credential dump.

## References

- [Home Assistant map card](https://www.home-assistant.io/dashboards/map/)
- [auto-entities](https://github.com/thomasloven/lovelace-auto-entities)
- [Installation troubleshooting](INSTALLATION.md)
- [Verified data sources](DATA_SOURCES.md)
