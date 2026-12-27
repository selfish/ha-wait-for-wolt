# Development and verification

The test suite is intentionally offline. It must never contact Wolt or require a real
Home Assistant account.

## Prerequisites

- [uv](https://docs.astral.sh/uv/); uv installs the locked Python runtime when needed.
- Docker, only for the optional local Hassfest command.

## Clean-checkout commands

```bash
uv sync --locked
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked pytest
```

Use `uv lock` explicitly when changing dependency pins, and commit the reviewed
`uv.lock` diff. The `--locked` commands fail on stale dependency metadata instead
of silently repairing the lockfile.

Hassfest can also be run with the same official container used by Home Assistant's
GitHub Action:

```bash
docker run --rm \
  -v "$PWD/custom_components:/github/workspace/custom_components:ro" \
  ghcr.io/home-assistant/hassfest
```

The pull-request workflow runs all commands above plus the official HACS repository
validation action. CI action revisions and Python dependencies are pinned; Dependabot
maintains both groups monthly.

HACS brand and repository-topic checks are temporarily ignored because the repository
has no approved brand asset and the automation App cannot edit repository topics. On
pull requests, the workflow verifies the reviewed MIT `LICENSE` file directly because
HACS reads license metadata from the default branch; after merge, the push workflow
validates the repository's detected license through HACS as well.

## Fixture privacy rules

All files in `tests/fixtures/` must be synthetic and reviewable as public data.
Never copy a browser response or Home Assistant storage file into the repository.
Fixtures and test output must not contain:

- cookies, access tokens, refresh tokens, or real session IDs;
- names, phone numbers, email addresses, or delivery addresses;
- account, payment, courier, order, or venue-owner identifiers;
- real order contents, prices, timestamps, or location data.

Use conspicuous values such as `sanitized-order-001`, `sanitized-session-id`, and
`Sanitized Test Venue`. Before committing, inspect the complete staged diff rather
than relying only on automated secret scanning.

## Review artifact

After tests, Hassfest, and HACS validation pass, CI packages the exact pull-request
head commit as `wait_for_wolt-<commit>.zip`. The workflow artifact also includes:

- `wait_for_wolt-<commit>.sha256`, containing the SHA-256 checksum;
- `wait_for_wolt-<commit>.metadata`, identifying the source commit.

CI also exercises the package on a disposable Core 2026.12.3 container, with
synthetic Wolt responses and no account credentials. It does not change a live
system. To run the same flow, including reauthentication and retirement:

```sh
python scripts/build_release.py
docker run --rm --entrypoint python -v "$PWD/scripts/core_smoke.py:/smoke.py:ro" -v "$PWD/dist:/build:ro" ghcr.io/home-assistant/home-assistant:2026.12.3 /smoke.py /build/wait_for_wolt.zip
```

This checks the extracted ZIP, not the Marketplace download or real Wolt login.
