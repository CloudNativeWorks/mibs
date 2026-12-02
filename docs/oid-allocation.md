# OID allocation policy

This document defines how OIDs below the CloudNativeWorks enterprise root
are allocated, retired and protected. The machine-readable source of truth
is [`registry/oid-registry.yaml`](../registry/oid-registry.yaml); `make
validate` enforces the rules marked **(enforced)**.

## 1. Enterprise root

IANA assigned Private Enterprise Number **67885** to Cloud Native Teknoloji
Bilisim ve Danismanlik Ticaret ve Sanayi A.S. (CloudNativeWorks), following
the procedure of [RFC 9371](https://www.rfc-editor.org/rfc/rfc9371). The
enterprise root OID is:

```
1.3.6.1.4.1.67885
iso(1).org(3).dod(6).internet(1).private(4).enterprises(1).cloudNativeWorks(67885)
```

CloudNativeWorks is the sole allocation authority below this OID. No
allocation outside the root is ever recorded here **(enforced)**.

## 2. Company-level tree

```
cloudNativeWorks          1.3.6.1.4.1.67885        CLOUDNATIVEWORKS-MIB (MODULE-IDENTITY)
├── elchi                 .1                       product branch
├── certAutoPilot         .2                       product branch
├── clusterEye            .3                       product branch
├── mergePilot            .4                       product branch
├── cnwCommon             .100                     shared definitions
│   └── cnwModuleIds      .100.1                   MODULE-IDENTITY registrations
│       ├── cnwTcMIB      .100.1.1                 CLOUDNATIVEWORKS-TC-MIB
│       ├── elchiMIB      .100.1.2                 ELCHI-MIB
│       ├── certAutoPilotMIB .100.1.3              CERTAUTOPILOT-MIB
│       ├── clusterEyeMIB .100.1.4                 CLUSTEREYE-MIB
│       └── mergePilotMIB .100.1.5                 MERGEPILOT-MIB
└── cnwExperimental       .200                     experimental, never production
```

Sub-identifiers not shown are unallocated. By convention, new product
branches take the next free sub-identifier below 100, and new company-level
branches take free sub-identifiers between 101 and 199. Both require
maintainer approval.

## 3. Product branch layout

Each product module defines the same structure below its product branch:

| OID | Descriptor | Contents |
|---|---|---|
| `<product>.0` | `<product>Notifications` | NOTIFICATION-TYPE definitions, `<product>.0.N` |
| `<product>.1` | `<product>Objects` | Managed objects, grouped into sub-branches by area |
| `<product>.2` | `<product>Conformance` | Conformance information |
| `<product>.2.1` | `<product>Compliances` | MODULE-COMPLIANCE statements |
| `<product>.2.2` | `<product>Groups` | OBJECT-GROUP and NOTIFICATION-GROUP definitions |
| `<product>.3` | `<product>Identities` | OBJECT-IDENTITY values, for example `sysObjectID` values of product components |

Notes on the design:

- **Notifications under `.0`.** A notification registered as
  `<product>.0.N` has `0` as its next-to-last sub-identifier, so it maps
  cleanly to an SNMPv1 trap (RFC 3584 section 2.1.2). **(enforced: a
  notification's parent must end in `.0`)**
- **Module identities live in `cnwModuleIds`, not at the product root.**
  The root MIB names each product branch (for example `elchi`). If
  `ELCHI-MIB` also put its MODULE-IDENTITY at the same OID, two
  descriptors would name one OID, and Net-SNMP would translate it to
  whichever module it loaded first. Registering every MODULE-IDENTITY under
  `cnwModuleIds` keeps one descriptor per OID, as Net-SNMP's own
  `netSnmpModuleIDs` branch does. **(enforced: a MODULE-IDENTITY must be
  below `cnwModuleIds`, or below `cnwExperimental` for experimental modules)**
- **Products own their subtree.** A product team allocates below its own
  branch, through a pull request that updates the product module and the
  registry. Its module imports the branch anchor from
  `CLOUDNATIVEWORKS-MIB`. **(enforced: every allocation in a product branch
  carries that product's name)**
- **Managed object areas.** When a product defines objects, it groups them
  in sub-branches of `<product>Objects`, for example system, health,
  performance, statistics, configuration, high availability or licensing.
  Create a sub-branch only when it receives its first real object.

## 4. Allocation statuses

| Status | Meaning |
|---|---|
| `active` | In use by a production module. |
| `reserved` | Held for a specific, approved purpose; not yet defined in any module. `module` may be `null`. |
| `experimental` | Only below `cnwExperimental`. Never used by production modules. |
| `deprecated` | Still defined (STATUS `deprecated` in the MIB) and still supported by agents, but not for new use. |
| `obsolete` | Retired (STATUS `obsolete` in the MIB). Never used again. |

Allowed status changes from one release to the next **(enforced against
every released tag)**:

```
reserved      -> active | obsolete
active        -> deprecated | obsolete
experimental  -> deprecated | obsolete
deprecated    -> obsolete
obsolete      -> (none)
```

The registry status must agree with the MIB: `active` and `experimental`
entries are STATUS `current`, `deprecated` entries STATUS `deprecated`, and
`obsolete` entries STATUS `obsolete`. **(enforced)**

## 5. Rules

Within one registry version **(enforced)**:

1. Every OID is syntactically valid (dotted decimal, at most 128
   sub-identifiers, each at most 4294967295) and lies within the root.
2. No two entries share a numeric OID or a descriptor.
3. `parent` equals the OID without its last sub-identifier, and the parent
   is itself registered (the root's parent is `1.3.6.1.4.1`).
4. Exactly one `root` entry exists; `product` entries sit directly below
   the root.
5. Only allocations below `cnwExperimental` may be `experimental`, and
   everything below it is `experimental`, `deprecated` or `obsolete`. A
   module is either entirely experimental or entirely production.
6. No live (`active`, `reserved`, `experimental`) entry sits below a retired
   parent, and an `obsolete` entry has only `obsolete` children.
7. `deprecation_date` is required for `deprecated` and `obsolete` entries
   and forbidden otherwise; it is not earlier than `allocation_date`.
8. `replacement_oid`, if present, names a registered entry that is not
   retired.

Between a released version and the current registry **(enforced)**:

9. No released entry is removed.
10. `oid`, `name`, `parent`, `product`, `module`, `type`,
    `allocation_date`, `introduced_version` and a set `deprecation_date`
    never change.
11. Status changes follow the table in section 4.
12. A changed `description` is reported as a warning: the reviewer confirms
    that the wording changed and the meaning did not.
13. No released MIB module is removed, and `smidiff` reports no
    incompatible change (RFC 2578 section 10) in any released module.

Between the registry and `mibs/` **(enforced)**:

14. Every definition below the root in `mibs/` has a registry entry with
    the same OID, descriptor, module, kind and status, and every
    non-reserved registry entry is defined in its module.
15. Net-SNMP resolves every registered OID to `MODULE::descriptor` and back.
16. Production modules do not import experimental modules.

Policy rules (reviewed, not machine-checked):

- A published OID is never reused, even after it becomes obsolete, and is
  never given a different meaning. A breaking change gets a new OID.
- Experimental definitions are never promoted in place. The production
  definition gets a new OID in the product branch, and the experimental
  OID is retired.

## 6. Registry fields

| Field | Required | Description |
|---|---|---|
| `oid` | yes | Numeric OID, quoted. |
| `name` | yes | SMIv2 descriptor: starts with a lowercase letter, letters and digits only, at most 64 characters (32 recommended). |
| `parent` | yes | Numeric OID of the parent. |
| `product` | yes | Owning product branch (`elchi`, `certAutoPilot`, `clusterEye`, `mergePilot`) or `shared`. |
| `module` | yes | Defining MIB module; `null` only for `reserved` entries. |
| `type` | yes | `root`, `product`, `branch`, `module-identity`, `identity`, `object`, `notification`, `group`, `compliance` or `capabilities`. |
| `status` | yes | See section 4. |
| `allocation_date` | yes | ISO date of the allocation. |
| `introduced_version` | yes | Repository release that first publishes the entry (`X.Y.Z`). |
| `description` | yes | Short meaning of the OID. |
| `deprecation_date` | for retired entries | ISO date of deprecation or obsoletion. |
| `replacement_oid` | no | OID that replaces a retired entry. |

## 7. Requesting an allocation

1. Open an issue or pull request describing the product need, the
   proposed descriptors and OIDs, and (for objects and notifications) the
   implementation or specification that backs them.
2. Add the definitions to the module and the entries to the registry in
   the same pull request; follow [mib-development.md](mib-development.md).
3. New product branches, new module identities and policy changes need
   maintainer approval before merge.
4. `make validate` and `make test` must pass.
