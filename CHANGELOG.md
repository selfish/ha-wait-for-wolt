# Changelog

All notable changes to Wait for Wolt will be documented here.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).
Release numbers follow semantic major/minor/patch intent; prereleases use PEP 440
spellings such as `0.1.0b1` so Home Assistant and Python tooling agree.

## [Unreleased]

## [0.1.0b5] — 2026-12-27

- **Upgrade notice:** completed order devices and their sensors now retire after
  seven days of confirmed completion. Configure 0 to keep them. Existing orders
  start their clock on upgrade. Preview `wait_for_wolt.cleanup_orders` before
  optionally using older Recorder evidence. Back up before removing anything.
- Create three sensors per new order by default. Item quantity moves to status;
  financial sensors are opt-in. Preserve existing entity settings and identity.
- Keep confirmed terminal facts stable through outages, clear live location data
  when unavailable, bound retries and report connection loss/recovery once.
- Add Marketplace installation guidance, light and dark branding and a packaged
  Core smoke test for first setup, reauthentication and retirement.

- Add count-only tracking diagnostics for canonical venue labels, pickup sources,
  optional-endpoint failure categories and HTTP statuses. Preserve backoff and
  clear failure summaries on recovery/terminal cleanup; never log exception text.
- Add a tested dynamic active-order map example adapted from a real dashboard,
  including simultaneous orders, renamed entities, missing GPS and live-only pins.
- Document arrival-notification safeguards, the installed-versus-loaded version
  distinction, and an evidence-based HACS default-list preparation checklist.
- Prefer validated `order_details.venue_coordinates` for the opt-in pickup pin.
  Public venue JSON-LD remains a fallback when order geometry is unavailable;
  valid order geometry avoids the extra request and public-page redirects.
- Preserve location consent, terminal cleanup, stable entity IDs and explicit
  coordinate-source metadata. Courier selection is unchanged.

## [0.1.0b4] — 2026-10-16

- Restore the canonical `venue.name` as the scalar `venue_name` attribute used by
  existing notifications; distinguish delivery and route labels by venue.
- Name per-order devices after their venue while preserving entity/unique IDs,
  user customizations, automation prefixes, and location consent.
- Cover simultaneous venues, reload identity continuity, and independent terminal
  cleanup with synthetic Home Assistant lifecycle tests. Venue labels are visible
  in HA and may be stored by recorder; diagnostics remain count-only.

## [0.1.0b3] — 2026-09-25

- Include an explicit, checksum-pinned, reversible administrator repair for the
  HACS 2.0.5 release-ZIP URL defect. The integration never patches HACS itself.
  A subsequent normal HACS installation reconciles its version ledger.

- Reject boolean, non-finite, overflowing and out-of-range public venue coordinates
  rather than publishing invalid pickup locations or interrupting polling.
- Document the HACS 2.0.5 release-asset URL defect, verified manual installation
  fallback and distinction between installed component and HACS version metadata.

## [0.1.0b2] — 2026-09-25

- Restrict registry discovery to canonical purchase identities and add source-verified order facts and route coordinates.
- Prefer the live-verified purchase-tracking path endpoint; retain query-form fallback only for 404/405.
- Add product quantity and opt-in order total/delivery fee/service fee sensors, with strict currency and amount validation.
- Use Wolt's actual GeoJSON dropoff point with existing per-entity location consent; never substitute Home coordinates.
- Keep payment time as an attribute, ambiguous amounts and missing venue availability unknown, and terminal routes inactive without stale locations.

## [0.1.0b1] - 2026-09-25

### Added

- Typed delivery-minute compatibility sensors, opt-in courier/pickup locations,
  and an explicitly labeled optional Home destination reference.
- Per-entity, per-order legacy location consent; disabled-state preservation.
- Adversarial migration, privacy, terminal cleanup and multi-entry tests.
- Fully resolved HA 2026.7.0 and 2026.9.3 test environments.

- Offline Home Assistant tests with synthetic fixtures.
- Ruff, locked Python tooling, Hassfest, HACS validation, Dependabot, and exact-commit review packages.
- MIT license and contributor/security guidance.
- A Home Assistant-independent Wolt API client with typed authentication,
  connectivity, rate-limit, and payload errors.
- Rich purchase-tracking endpoint support with current and legacy response-shape
  compatibility.
- A shared `DataUpdateCoordinator` with dynamic order discovery and Home
  Assistant reauthentication support.
- Privacy-preserving diagnostics that expose operational counts without order,
  courier, venue, account-name, or credential values.
- Typed per-purchase status and ETA entities with English and Hebrew UI translations.
- A local Wolt wordmark-derived `W` icon, deterministic release archive, SHA-256 checksum, and
  guarded tag-to-GitHub-Release workflow.

### Changed

- Wolt analytics session ID is optional.
- Active-order discovery accepts Wolt's current `purchase_id` field.
- Access tokens are refreshed only after an unauthorized response, using Wolt's current web refresh flow.
- Completed order history is filtered out before entities are created.
- Legacy YAML configuration is imported once into a durable config entry and is
  deprecated as a runtime credential source.
- The minimum supported Home Assistant version is now 2026.7.0, matching the
  tested Python and Home Assistant environment.
- Authenticated polling adapts from one minute while idle to 30 seconds while
  an order is active; venue polling uses a conservative five-minute interval.
- Credential inputs are password-masked, and options no longer prefill saved
  access or refresh tokens.
- Order status entities use stable normalized enum values, config-entry-scoped
  unique IDs, and a shared per-purchase device.
- The public display name is now **Wait for Wolt**, with clearer documentation
  of the integration's current order, ETA, venue, and privacy boundaries.
- Setup validates credentials before saving an entry. A refresh token can now
  bootstrap the access token, so the short-lived access token is optional.

### Fixed

- New orders are discovered within one minute so short-lived orders do not slip
  between idle polling cycles and miss Home Assistant automations.
- Optional rich-tracking authentication or rate-limit failures no longer stop
  the integration after the primary order summary has succeeded.

- Credential-only options edits now reload the running API client.
- Concurrent unauthorized requests share one serialized token refresh instead
  of racing rotating refresh tokens.
- Malformed JSON responses become typed payload errors instead of escaping the
  integration update path.
- Optional rich tracking failures now preserve the usable order summary instead
  of making every order entity unavailable.
- Venue sensors now preserve an explicit closed status even when broader venue
  metadata still reports the venue online.
- Authoritative telemetry states other than `IN_PROGRESS` can no longer fall
  through to legacy heuristics and create false active-order entities.
- Present but incomplete or malformed telemetry is also treated as authoritative
  and cannot fall through to active-looking legacy hints.
- Telemetry now remains authoritative over conflicting stale display text in status
  entities, while `IN_PROGRESS` still permits non-final rich display details.
- Duration-like or implausible numeric ETA values are rejected instead of becoming
  bogus Unix-epoch timestamps.
- Existing legacy or scoped order entities are restored after restart even when the
  retained order has already reached a final state.
- User-facing order device names and entity attributes no longer expose order IDs or
  venue labels.
- Loaded-entry reauthentication now schedules exactly one reload instead of
  duplicating the immediate post-credential-update polling cycle.
- Existing delivery/minutes entities migrate to scoped delivery identities without
  becoming status sensors or losing registry customizations.
- Terminal summaries always win over stale rich details, and optional tracking
  failures back off without breaking summary entities.
- Fixed-name HACS release ZIP and checksums make tagged releases installable.

### Security

- Rotated credentials are persisted without being logged.
- Documentation and tests explicitly prohibit real Wolt or Home Assistant secrets.
- Venue-update warnings no longer include configured venue slugs.
- Order entities no longer expose item lists, payment values, addresses, or raw
  tracking payloads as state attributes.

[Unreleased]: https://github.com/selfish/ha-wait-for-wolt/compare/v0.1.0b1...HEAD
[0.1.0b1]: https://github.com/selfish/ha-wait-for-wolt/releases/tag/v0.1.0b1
