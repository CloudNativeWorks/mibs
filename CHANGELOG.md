# Changelog

All notable changes to this repository are documented here. The format
follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the
repository is versioned with [Semantic Versioning](https://semver.org/)
as described in [docs/versioning.md](docs/versioning.md).

Allocations are listed by symbolic name and numeric OID so that every
published allocation can be traced to the release that introduced it.

## [Unreleased]

## [0.5.0] - 2027-01-02

### Added

- `CERTAUTOPILOT-MIB`: `certAutoPilotAcmeAccountCreated`
  (`1.3.6.1.4.1.67885.2.0.70`), `certAutoPilotAcmeOrderFailed`
  (`1.3.6.1.4.1.67885.2.0.71`) and `certAutoPilotAcmeCertWithheld`
  (`1.3.6.1.4.1.67885.2.0.72`), the ACME server notifications of
  CertAutoPilot 1.8.4, in the new `certAutoPilotAcmeServerGroup`
  (`1.3.6.1.4.1.67885.2.2.2.6`), and `certAutoPilotCompliance5`
  (`1.3.6.1.4.1.67885.2.2.1.5`), which requires it. New `REVISION`
  `202701020352Z`; no object changed.
- `integrations/librenms/snmptraps-entries.php`: the three notifications.

### Deprecated

- `certAutoPilotCompliance4` (`1.3.6.1.4.1.67885.2.2.1.4`), superseded by
  `certAutoPilotCompliance5`.

## [0.4.0] - 2026-12-30

### Added

- `CERTAUTOPILOT-MIB`: `certAutoPilotDomainCheckProblem`
  (`1.3.6.1.4.1.67885.2.0.45`), the domain check notification of
  CertAutoPilot 1.8.4, in the new `certAutoPilotDomainCheckGroup`
  (`1.3.6.1.4.1.67885.2.2.2.5`), and `certAutoPilotCompliance4`
  (`1.3.6.1.4.1.67885.2.2.1.4`), which requires it. New `REVISION`
  `202612301637Z`; no object changed.
- `integrations/librenms/snmptraps-entries.php`: the notification.

### Deprecated

- `certAutoPilotCompliance3` (`1.3.6.1.4.1.67885.2.2.1.3`), superseded by
  `certAutoPilotCompliance4`.

## [0.3.0] - 2026-12-28

### Added

- `CERTAUTOPILOT-MIB`: `certAutoPilotDistOrderStopped`
  (`1.3.6.1.4.1.67885.2.0.35`), the deploy order notification of
  CertAutoPilot 1.8.4, in the new `certAutoPilotOrderNotificationsGroup`
  (`1.3.6.1.4.1.67885.2.2.2.4`), and `certAutoPilotCompliance3`
  (`1.3.6.1.4.1.67885.2.2.1.3`), which requires it. New `REVISION`
  `202612281506Z`; no object changed.
- `integrations/librenms/snmptraps-entries.php`: the notification.

### Deprecated

- `certAutoPilotCompliance2` (`1.3.6.1.4.1.67885.2.2.1.2`), superseded by
  `certAutoPilotCompliance3`.

## [0.2.0] - 2026-12-09

### Added

- `CERTAUTOPILOT-MIB`: the SPKI pinning notifications of CertAutoPilot
  1.8.0 — `certAutoPilotPinSetChanged` (`1.3.6.1.4.1.67885.2.0.12`),
  `certAutoPilotPinBackupLow` (`.13`), `certAutoPilotPinRotationBlocked`
  (`.14`), `certAutoPilotPinKeyCompromised` (`.15`),
  `certAutoPilotPinReleaseNeeded` (`.16`) and `certAutoPilotPinRotationDone`
  (`.17`), in the new `certAutoPilotPinNotificationsGroup`
  (`1.3.6.1.4.1.67885.2.2.2.3`), and `certAutoPilotCompliance2`
  (`1.3.6.1.4.1.67885.2.2.1.2`), which requires it. New `REVISION`
  `202612091921Z`; no object changed.
- `integrations/librenms/snmptraps-entries.php`: the six notifications.

### Deprecated

- `certAutoPilotCompliance` (`1.3.6.1.4.1.67885.2.2.1.1`), superseded by
  `certAutoPilotCompliance2`.

## [0.1.3] - 2026-12-08

### Changed

- `CERTAUTOPILOT-MIB`: the description of `certAutoPilotDiscCertChanged`
  (`1.3.6.1.4.1.67885.2.0.61`) now says when it is sent since CertAutoPilot
  1.7.9 — a server name that begins to serve a certificate of another key
  type, or goes back for the first time to a certificate it served by
  turns, and one notification per server name. New `REVISION`
  `202612081732Z`; no object or notification changed.

## [0.1.2] - 2026-12-03

### Added

- `integrations/librenms/`: a LibreNMS trap handler for every
  CertAutoPilot notification (readable line, severity from
  `certAutoPilotSeverity`, clearing notifications as Ok), its configuration
  lines and tests; tested against LibreNMS 26.11.0.
- `integrations/zabbix/`: the Zabbix 7.0 template *CertAutoPilot by SNMP
  traps* — problems for the notifications that need attention, closed by
  the clearing notification of the same resource; tested against Zabbix
  7.0.32.

## [0.1.1] - 2026-12-03

### Changed

- `CERTAUTOPILOT-MIB`: clearer descriptions of `certAutoPilotResourceId`
  (an identifier longer than 64 octets is sent as a SHA-256 digest, never
  cut), `certAutoPilotDetailUrl` (when it is empty),
  `certAutoPilotCertificateName` and `certAutoPilotPrimaryDomain` (the agent
  may shorten them) and `certAutoPilotDaysLeft` (rounded up while valid,
  `-1` right after expiry, never `0`). New `REVISION` `202612030709Z`; no
  object or notification changed.

### Fixed

- `docs/integration-guide.md`: an SNMPv3 inform with an unknown user or a
  wrong passphrase is answered with a report at once; it does not time out.

## [0.1.0] - 2026-12-02

The first release.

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
  `Identities` `.3`).
- `CERTAUTOPILOT-MIB`: the notifications of CertAutoPilot's SNMP
  notification channel, one per event type, under
  `certAutoPilotNotifications` (`1.3.6.1.4.1.67885.2.0`): `.1` to `.11`
  certificates, `.20` and `.21` the chain catalogue, `.30` to `.34`
  distribution and jobs, `.40` to `.44` tracked domains, `.50` to `.54`
  approvals, `.60` to `.67` discovery and `.99` the test notification.
  The objects they carry, all `accessible-for-notify`, under
  `certAutoPilotEventObjects` (`.2.1.1`, objects `.1` to `.15`), the
  groups `certAutoPilotEventObjectsGroup` (`.2.2.2.1`) and
  `certAutoPilotNotificationsGroup` (`.2.2.2.2`), and the compliance
  statement `certAutoPilotCompliance` (`.2.2.1.1`).
- `scripts/base-mibs.txt`: `SNMP-FRAMEWORK-MIB` (RFC 3411), imported for
  `SnmpAdminString`.
- OID registry (`registry/oid-registry.yaml`) and its JSON Schema.
- Validation tooling, tests, CI and release workflows.
