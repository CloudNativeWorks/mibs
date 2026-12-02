# MIB development guide

How to add definitions to CloudNativeWorks MIB modules. Read
[oid-allocation.md](oid-allocation.md) first. The governing standards are:

- [RFC 2578](https://www.rfc-editor.org/rfc/rfc2578): Structure of Management Information Version 2 (SMIv2)
- [RFC 2579](https://www.rfc-editor.org/rfc/rfc2579): Textual Conventions for SMIv2
- [RFC 2580](https://www.rfc-editor.org/rfc/rfc2580): Conformance Statements for SMIv2
- [RFC 3411](https://www.rfc-editor.org/rfc/rfc3411): An Architecture for Describing SNMP Management Frameworks
- [RFC 4181](https://www.rfc-editor.org/rfc/rfc4181): Guidelines for Authors and Reviewers of MIB Documents
- [RFC 3584](https://www.rfc-editor.org/rfc/rfc3584): Coexistence between SNMP versions

## 1. Ground rules

- **Only define what a product implements or has specified.** No
  placeholder objects, speculative metrics or sample notifications.
- **SMIv2 only.** No SMIv1 constructs (`ACCESS`, `STATUS mandatory`,
  `TRAP-TYPE`), no proprietary macros. **(enforced)**
- **ASCII only, no tabs.** One module per file, named `<MODULE-NAME>.mib`. **(enforced)**
- **Reuse standard textual conventions** before defining new ones:
  `SNMPv2-TC` (`DisplayString`, `TruthValue`, `TimeStamp`, `DateAndTime`,
  `RowStatus`, `StorageType`, ...), `SNMP-FRAMEWORK-MIB`
  (`SnmpAdminString`), `INET-ADDRESS-MIB` (`InetAddressType`,
  `InetAddress`, `InetPortNumber`), `HCNUM-TC` (`CounterBasedGauge64`),
  `IANA-*` modules. A new convention goes into `CLOUDNATIVEWORKS-TC-MIB`
  only if two or more products need it; otherwise it stays in the product
  module.
- **Imports.** Product modules import their branch anchor and
  `cnwModuleIds` from `CLOUDNATIVEWORKS-MIB`. The dependency graph is
  acyclic, and production modules never import experimental modules.
  **(enforced)** A new standard import needs an entry in
  [`scripts/base-mibs.txt`](../scripts/base-mibs.txt); never commit
  third-party MIB files.

## 2. Naming

- Descriptors start with the product prefix (`elchi`, `certAutoPilot`,
  `clusterEye`, `mergePilot`; `cnw` for shared definitions), use lower
  camel case, contain only letters and digits, and are unique across all
  CloudNativeWorks modules. Keep them at most 32 characters (RFC 2578
  section 3.1).
- Tables end in `Table`, rows in `Entry`, and the row type in `Entry` with
  an uppercase first letter (`ElchiListenerEntry`).
- Notification names describe the event (`elchiListenerDown`), not the
  transport ("trap").

## 3. Scalars

A scalar object is registered at an OID such as `elchiObjects.1.1`; its
single **instance** is that OID plus `.0` (RFC 2578 section 7.7). Agents
answer GET for `....1.1.0`, not `....1.1`. The `.0` instance suffix is
never registered.

## 4. Data types

| Type | Use | Notes |
|---|---|---|
| `Counter32` | Monotonic count (events, bytes, packets) | Wraps from 2^32-1 to 0. Managers compute deltas between polls. The absolute value has no meaning. At 1 Gbit/s, a byte counter wraps in about 34 seconds. |
| `Counter64` | Monotonic count that can wrap within an hour at the expected rate | Not available to SNMPv1. Prefer it for byte and packet counts of high-speed paths (RFC 2863 section 3.1.6). |
| `Gauge32` | Value that rises and falls (current connections, queue depth) | Non-negative, latches at 2^32-1 rather than wrapping. Use `CounterBasedGauge64` (HCNUM-TC) when 32 bits are not enough. |
| `Integer32` | Signed values and enumerations | Always give a range or enumerated values. |
| `Unsigned32` | Non-negative values that are not counters | |
| `TimeTicks` | Elapsed time, in hundredths of a second | Wraps after about 497 days. Prefer `TimeStamp` (value of `sysUpTime`) to record when an event happened. |
| `DisplayString` / `SnmpAdminString` | Text | Give a size limit. `SnmpAdminString` is UTF-8. |
| `OCTET STRING` | Binary data | Give a size limit. |

Counter rules:

- A counter never decreases and is never reset by a manager. If the
  underlying count can restart (process restart, reconfiguration), define
  a **discontinuity indicator**, such as a `TimeStamp` object or
  `sysUpTime`, and refer to it in the counter's DESCRIPTION (RFC 2578
  section 7.1.6).
- Do not expose rates, averages or percentages as counters. Expose the raw
  counter and let the manager compute rates, or use a gauge with an
  explicit interval in its DESCRIPTION.
- Every object's DESCRIPTION states its unit (or use the `UNITS` clause),
  its source, and the behavior when the value is unavailable.

## 5. Tables

- Index columns are `not-accessible` unless the table has no other columns.
  Index values have bounded ranges (for example `Unsigned32 (1..4294967295)`).
- Prefer simple integer indexes. A string index needs a size limit,
  because each index component becomes part of the instance OID (128
  sub-identifiers in total).
- **The INDEX clause and the semantics of index values are part of the
  published contract.** Changing them is a breaking change: create a new
  table with a new OID and deprecate the old one.
- Writable tables use `RowStatus` (and `StorageType` where persistence
  matters). Read-only monitoring tables need neither.
- Do not reuse an index value for a different entity while managers may
  still hold the old one; document the index assignment rules in the
  `Entry` DESCRIPTION.

## 6. Notifications

- Register notifications as `<product>Notifications.N`; the `.0` parent
  keeps SNMPv1 trap translation lossless. **(enforced)**
- List in `OBJECTS` only the varbinds a receiver needs to act; every
  listed object must be readable (`accessible-for-notify` or higher).
- Describe the trigger, the clear condition (if any), and rate limiting:
  agents must not flood receivers when a condition flaps.
- Every notification belongs to a `NOTIFICATION-GROUP`.

## 7. Conformance

- Every object belongs to at least one `OBJECT-GROUP` under
  `<product>Groups`, and every notification to a `NOTIFICATION-GROUP`
  (RFC 2580). smilint reports objects that are not in any group.
- Each product module has a `MODULE-COMPLIANCE` under
  `<product>Compliances` once it has objects. When requirements change,
  add a new compliance statement and deprecate the old one; do not edit a
  published one.

## 8. Changing a published module

Allowed (RFC 2578 section 10):

- Adding objects, notifications, groups and compliance statements.
- Clarifying a DESCRIPTION without changing meaning.
- Adding enumeration values to an INTEGER (managers must tolerate unknown
  values; note this in the DESCRIPTION).
- Increasing a size or range limit when no implementation depends on the
  old one, or extending a table's columns.
- Changing STATUS from `current` to `deprecated` or `obsolete`.

Not allowed (allocate a new OID instead):

- Changing an OID, a descriptor, a SYNTAX base type, an INDEX, or the
  meaning of a value.
- Removing a definition. Retired definitions stay in the module with
  STATUS `obsolete`.
- Changing `MAX-ACCESS` in a way that breaks existing managers.

`make validate` runs `smidiff` between every released revision and the
working tree and fails on incompatible changes.

## 9. Revisions

Every change to a module adds a `REVISION` clause (newest first) and
updates `LAST-UPDATED` to the same timestamp (UTC, `YYYYMMDDHHMMZ`). The
revision DESCRIPTION names what was added, deprecated or obsoleted. See
[versioning.md](versioning.md) for how revisions relate to releases.

## 10. Checklist

1. Definitions added to the module, with REVISION and LAST-UPDATED.
2. Matching entries added to `registry/oid-registry.yaml`, with
   `introduced_version` set to the next release.
3. Objects and notifications placed in groups and compliance statements.
4. `CHANGELOG.md` updated under `[Unreleased]`.
5. `make validate` and `make test` pass.
