# Contributing

Thank you for helping maintain the CloudNativeWorks MIBs and OID registry.
OIDs are permanent once published, so this repository is stricter than
most: please read this page before opening a pull request.

## What can be contributed

- Fixes to documentation, tooling and tests.
- Corrections to MIB DESCRIPTION text that do not change meaning.
- New definitions in a product branch, **when they correspond to a real
  product implementation or an approved specification**. Speculative or
  example objects are not accepted.
- Monitoring integrations for objects that products actually expose.

New product branches, new MIB modules (module identities), and changes to
the allocation policy need approval from a maintainer before work starts.
Open an issue first.

## Rules for OID changes

- Never change or remove a published OID, descriptor, parent, module or
  type, and never reuse a deprecated, obsolete or experimental OID. Retire
  a definition with STATUS `deprecated` or `obsolete` instead.
- Update the MIB module and `registry/oid-registry.yaml` in the same pull
  request.
- Add a `REVISION` clause and update `LAST-UPDATED` in every modified
  module.
- Record new and retired allocations in `CHANGELOG.md` under
  `[Unreleased]`.
- Do not add third-party MIB files. Standard modules needed for
  validation are pinned in `scripts/base-mibs.txt`.

Details: [docs/oid-allocation.md](docs/oid-allocation.md) and
[docs/mib-development.md](docs/mib-development.md).

## Workflow

1. Fork the repository and create a branch.
2. `make setup` (see README for the required tools).
3. Make the change.
4. `make validate` and `make test` must pass.
5. Open a pull request and complete the checklist in the template.

CI runs the same checks on Linux and macOS. Every pull request needs a
review from a code owner (`.github/CODEOWNERS`).

## Content that must never be committed

Secrets, credentials or community strings; internal hostnames, endpoints
or private IP addresses; customer information; proprietary product
implementation details. Use the RFC 5737 documentation addresses
(`192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`) and obvious
placeholders in examples.

## License

By contributing, you agree that your contribution is licensed under the
Apache License 2.0, as stated in section 5 of the license.
