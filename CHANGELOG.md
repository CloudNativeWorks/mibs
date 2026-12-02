# Changelog

All notable changes to this repository are documented here. The format
follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the
repository is versioned with [Semantic Versioning](https://semver.org/)
as described in [docs/versioning.md](docs/versioning.md).

Allocations are listed by symbolic name and numeric OID so that every
published allocation can be traced to the release that introduced it.

## [Unreleased]

Planned as the first release, `0.1.0`.

### Added

- `CLOUDNATIVEWORKS-MIB`: enterprise root `cloudNativeWorks`
  (`1.3.6.1.4.1.67885`) and company-level branches `elchi` (`.1`),
  `certAutoPilot` (`.2`), `clusterEye` (`.3`), `mergePilot` (`.4`),
  `cnwCommon` (`.100`), `cnwModuleIds` (`.100.1`) and
  `cnwExperimental` (`.200`).
- `CLOUDNATIVEWORKS-TC-MIB`: module identity `cnwTcMIB` (`.100.1.1`).
  It defines no textual conventions yet.
- `ELCHI-MIB`, `CERTAUTOPILOT-MIB`, `CLUSTEREYE-MIB`, `MERGEPILOT-MIB`:
  module identities (`.100.1.2` to `.100.1.5`) and the registration
  structure of each product branch (`Notifications` `.0`, `Objects` `.1`,
  `Conformance` `.2` with `Compliances` `.2.1` and `Groups` `.2.2`,
  `Identities` `.3`). No managed objects or notifications are defined.
- OID registry (`registry/oid-registry.yaml`) and its JSON Schema.
- Validation tooling, tests, CI and release workflows.
