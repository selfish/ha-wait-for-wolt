# HACS default-list preparation

Wait for Wolt is currently installed as a **custom repository**. Passing the HACS
Action is not default-list inclusion, nor proof of the downloader working. No
submission has been made by this checklist.

## Current upstream requirements

Checked against [HACS inclusion documentation](https://www.hacs.xyz/docs/publish/include/)
on 2026-10-28:

- Public, active GitHub repository with description, issues and topics.
- Identifiable OSI-approved license (this repository uses MIT).
- Valid integration manifest, unique domain and `hacs.json` with a name.
- Local `custom_components/wait_for_wolt/brand/icon.png` **or** a matching HA brands
  entry. The local brand path is supported; an upstream brands PR is not mandatory
  when the local icon satisfies the validator. Original visual design remains a
  project quality gate, separate from the file-existence check.
- Passing HACS Action **without ignores** and Hassfest; then a full GitHub release,
  not just a Git tag. HACS documents a release requirement; our decision to wait
  for a stable release is a project release gate, not a quoted HACS rule.
- Submission by the owner/major contributor, from a personal fork with maintainer
  edits enabled. Add `selfish/ha-wait-for-wolt` alphabetically to `integration` in
  a new branch from current `hacs/default` `master`, and fill out its actual PR
  template truthfully. Do not use a prohibited personal credential to submit it.
- Country restrictions must be declared when applicable. The implementation is
  not Israel-specific, so no country restriction is claimed. Actual testing in
  other markets remains limited; do not present that as worldwide validation.

Repository structure, MIT licensing, full beta releases, Hassfest and no-ignore
HACS checks are in place. That is a preparation baseline, **not an assertion that
all submission gates are closed**. CI links, release SHA and canary evidence must
refer to the exact candidate being submitted, not an older passing build.

## Project gates before submission

Track these in [issue #42](https://github.com/selfish/ha-wait-for-wolt/issues/42):

- [ ] Demonstrate clean install/upgrade with an **unmodified supported HACS**.
  Production has used a documented explicit HACS 2.0.5 downloader repair. A local
  patch is not a prerequisite we should ask new users to accept silently.
- [ ] Finish original small-size/light/dark branding and sanitized screenshots.
  Existing icon-file validation alone is not visual-design review.
- [ ] Exercise new-user refresh-token setup and forced reauthentication. Current
  setup is browser-token based, not Wolt-supported OAuth or phone/email login.
- [ ] Observe discovery, named simultaneous orders, ETA/arrival, allowed route
  points, terminal cleanup and notification consumers on the exact stable candidate.
  Do not order food or expose a withheld courier merely to satisfy a test gate.
- [ ] Verify backup, published ZIP/checksum, normal HACS install, persisted ledger,
  loaded manifest version after restart, and rollback. Installed files and the
  HACS ledger are not proof that the new Python code is running.
- [ ] Publish a stable full release with candidate-specific evidence, then obtain
  the owner's sign-off on the factual submission. Do not submit an upstream PR
  under an identity lacking owner/major-contributor authority.

## Candidate evidence template

Record only non-sensitive outcomes:

```text
Candidate tag / main SHA:
HACS Action and Hassfest URLs (no ignored checks):
Release ZIP checksum verified:
Fresh HACS version / unmodified install and upgrade result:
HA version / loaded manifest version after restart:
Backup and rollback verified:
Real-order naming / ETA / route / terminal / notification results:
Remaining limits:
```

Never attach real order IDs, addresses, coordinates, customer items, HARs or
credentials to the public submission. Review screenshots and the full HA
diagnostics envelope before sharing them. Upstream review may take months; that
is not a reason to submit inaccurate claims or skip operational verification.
