# Home Assistant Marketplace catalog submission

[Official catalog guide](https://contributors.home-assistant.io/marketplace/guides/catalog/) · [Integration packaging](https://contributors.home-assistant.io/marketplace/guides/integrations/) · [Validation](https://contributors.home-assistant.io/marketplace/reference/validation/) · [HACS transition](https://hacs.xyz/docs/marketplace/)

Checked 2026-12-27. The built-in Marketplace (Core 2026.11+) kept the HACS catalog and `hacs.json`. **Add from link is not a catalog listing.** A connected GitHub account and HA administrator are needed for a custom repository. Once accepted, existing custom installations become catalog installations automatically.

## Submission procedure

1. Verify the public repository description, topics, issues, README, MIT license, domain, manifest, compatibility floor and local `brand/icon.png`. No Home Assistant or official Wolt mark. The integration is not country-restricted; testing in other markets is limited.
2. Run **HACS validation** (`hacs/action`, category `integration`, no `ignore`) and **Hassfest** on the final main commit. Save both job links. Then publish a full GitHub release, not a bare tag. Verify `wait_for_wolt.zip` from that release. Waiting for a stable version is also a project gate.
3. Check [existing submissions](https://github.com/hacs/default/pulls?q=is%3Apr+ha-wait-for-wolt) and the current [integration list](https://github.com/hacs/default/blob/master/integration). Only the owner or a major contributor may submit. Fork **hacs/default** to that person’s GitHub account, not an organization. Create a branch from current `master` and insert `"selfish/ha-wait-for-wolt"` alphabetically into the root JSON array `integration`. Change nothing else.
4. Open a PR against `hacs/default:master` with maintainer edits enabled. Complete the [live PR template](https://github.com/hacs/default/blob/master/.github/PULL_REQUEST_TEMPLATE.md) truthfully: checklist, release URL and both successful job URLs. **Do not request reviewers.** Review can take months. Fix feedback and mark ready again if moved to draft.

## Project launch gates

Track [issue #42](https://github.com/selfish/ha-wait-for-wolt/issues/42). Exercise the actual Marketplace downloader, fresh install, upgrade, rollback, first-run and reauthentication, a real active delivery, terminal cleanup, map/notification consumers, and sanitized onboarding screenshots. Use the exact candidate for evidence. Simulated API tests, an extracted ZIP and an old patched HACS installation do not replace these checks. Do not create a purchase to test this project.

## Candidate evidence template

Record only non-sensitive outcomes:

```text
Candidate tag / main SHA:
HACS Action and Hassfest URLs (no ignored checks):
Release ZIP checksum verified:
Fresh Marketplace version / unmodified install and upgrade result:
HA version / loaded manifest version after restart:
Backup and rollback verified:
Real-order naming / ETA / route / terminal / notification results:
Remaining limits:
```

Never attach real order IDs, addresses, coordinates, customer items, HARs or
credentials to the public submission. Review screenshots and the full HA
diagnostics envelope before sharing them. Upstream review may take months; that
is not a reason to submit inaccurate claims or skip operational verification.
