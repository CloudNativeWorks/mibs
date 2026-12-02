# CloudNativeWorks SNMP MIBs and OID Registry

This is the official repository of the SNMP MIB modules and the Object
Identifier (OID) registry of **CloudNativeWorks**
(Cloud Native Teknoloji Bilisim ve Danismanlik Ticaret ve Sanayi A.S.).

CloudNativeWorks builds cloud-native infrastructure software: Elchi,
CertAutoPilot, ClusterEye and MergePilot. This repository is the single
authority for every OID allocated below the CloudNativeWorks enterprise
number. Monitoring systems load the MIB modules from here, and product
teams request their OIDs here.

> **Current status.** `CERTAUTOPILOT-MIB` defines the notifications of
> CertAutoPilot's SNMP notification channel (SNMPv2c or SNMPv3, trap or
> inform) and the objects they carry. No module defines objects that can be
> read with GET yet, and the other product modules define the OID structure
> only. Objects are added, and announced in the [changelog](CHANGELOG.md),
> as each product's SNMP support is specified.

## Enterprise number

| | |
|---|---|
| Organization | Cloud Native Teknoloji Bilisim ve Danismanlik Ticaret ve Sanayi A.S. (CloudNativeWorks) |
| IANA Private Enterprise Number | **67885** |
| Enterprise root OID | `1.3.6.1.4.1.67885` (`iso.org.dod.internet.private.enterprises.67885`) |
| IANA registry | <https://www.iana.org/assignments/enterprise-numbers/> |
| Website | <https://cloudnativeworks.com> |

## OID allocations

| OID | Name | Purpose | MIB module |
|---|---|---|---|
| `1.3.6.1.4.1.67885` | `cloudNativeWorks` | Enterprise root | `CLOUDNATIVEWORKS-MIB` |
| `.67885.1` | `elchi` | Elchi | `ELCHI-MIB` |
| `.67885.2` | `certAutoPilot` | CertAutoPilot | `CERTAUTOPILOT-MIB` |
| `.67885.3` | `clusterEye` | ClusterEye | `CLUSTEREYE-MIB` |
| `.67885.4` | `mergePilot` | MergePilot | `MERGEPILOT-MIB` |
| `.67885.100` | `cnwCommon` | Shared definitions | `CLOUDNATIVEWORKS-MIB` |
| `.67885.100.1` | `cnwModuleIds` | MODULE-IDENTITY registrations | `CLOUDNATIVEWORKS-MIB` |
| `.67885.200` | `cnwExperimental` | Experimental, never used in production | `CLOUDNATIVEWORKS-MIB` |

All other sub-identifiers are unallocated. Every product branch has the
same layout:

| Sub-ID | Purpose |
|---|---|
| `.0` | Notifications |
| `.1` | Managed objects |
| `.2` | Conformance (`.2.1` compliances, `.2.2` groups) |
| `.3` | Product identities (for example `sysObjectID` values) |

The complete list, with status and history, is
[`registry/oid-registry.yaml`](registry/oid-registry.yaml). The
allocation policy is described in [docs/oid-allocation.md](docs/oid-allocation.md).

## Repository layout

| Path | Contents |
|---|---|
| `mibs/` | MIB modules (SMIv2). File name = module name + `.mib` |
| `registry/` | OID registry and its JSON Schema |
| `docs/` | Allocation policy, MIB development, versioning, integration guides |
| `integrations/` | Scope of monitoring-system integrations |
| `scripts/` | Validation and packaging tooling (`mibctl.py`) |
| `tests/` | Automated tests, including negative scenarios |

## Installing the MIB modules

Download a release (see [Releases](#releases)) or clone the repository,
then make the `mibs/` directory visible to your SNMP tools. Load
`CLOUDNATIVEWORKS-MIB` together with any product module: product modules
import from it.

**Net-SNMP, per user**

```sh
mkdir -p ~/.snmp/mibs
cp mibs/*.mib ~/.snmp/mibs/
echo 'mibs +ALL' >> ~/.snmp/snmp.conf
```

**Net-SNMP, system-wide** (the directory varies by platform, for example
`/usr/share/snmp/mibs` on Linux):

```sh
sudo cp mibs/*.mib "$(net-snmp-config --default-mibdirs | cut -d: -f1)/"
```

**Without copying**, point Net-SNMP at the directory for a single command:

```sh
snmptranslate -M +:./mibs -m ALL -Tp 1.3.6.1.4.1.67885
```

Net-SNMP finds modules by the name inside the file, so the `.mib`
extension does not matter. Other monitoring systems are covered in
[docs/integration-guide.md](docs/integration-guide.md).

## Net-SNMP examples

These commands work today:

```sh
# Numeric to symbolic
snmptranslate -M +:./mibs -m ALL 1.3.6.1.4.1.67885.1
# CLOUDNATIVEWORKS-MIB::elchi

# Symbolic to numeric
snmptranslate -M +:./mibs -m ALL -On ELCHI-MIB::elchiObjects
# .1.3.6.1.4.1.67885.1.1

# Show the CloudNativeWorks subtree
snmptranslate -M +:./mibs -m ALL -Tp CLOUDNATIVEWORKS-MIB::cloudNativeWorks

# Show a definition
snmptranslate -M +:./mibs -m ALL -Td CLOUDNATIVEWORKS-MIB::cnwExperimental
```

Once a product implements an SNMP agent for its module, it is queried in
the usual way. The address and credentials below are placeholders (the
address is from the documentation range of RFC 5737); prefer SNMPv3 with
authentication and privacy:

```sh
snmpwalk -v3 -l authPriv -u <user> -a SHA-256 -A '<auth-passphrase>' \
         -x AES -X '<priv-passphrase>' \
         -M +:./mibs -m ALL 192.0.2.10 CLOUDNATIVEWORKS-MIB::cloudNativeWorks
```

## Validation

Every change is validated locally and in CI with the same commands.

**Requirements**

- Python 3.10 or later
- Net-SNMP (`snmptranslate`)
- libsmi (`smilint`, `smidump`, `smidiff`)
- `git`, `make`, and network access during `make setup`

| Platform | Install |
|---|---|
| macOS (Homebrew) | `brew install net-snmp libsmi` |
| Debian / Ubuntu | `sudo apt-get install snmp smitools python3-venv` |

The Python packages (PyYAML, jsonschema) are installed into `.venv/` from
the hash-pinned `requirements.txt`. The standard base modules (`SNMPv2-SMI`,
`SNMPv2-TC`, `SNMPv2-CONF`, `SNMP-FRAMEWORK-MIB`) are not stored in this repository: `make setup`
downloads them from a pinned Net-SNMP commit into `.cache/base-mibs/` and
verifies their SHA-256 (see [`scripts/base-mibs.txt`](scripts/base-mibs.txt)).
That way validation uses the same files on every platform, including
Debian and Ubuntu, which do not ship these modules.

**Commands**

| Command | What it does |
|---|---|
| `make setup` | Creates `.venv/`, installs the pinned Python packages, downloads and verifies the base modules, and prints the tool versions. Run it once, and again after `requirements.txt` or `scripts/base-mibs.txt` change. |
| `make validate` | Runs every check: registry schema and allocation rules, `smilint`, import resolution and cycle detection, registry/MIB consistency, Net-SNMP resolution in both directions, and backward compatibility with every released `v*` tag. Set `COMPAT_REFS=origin/main` to also compare with a branch. |
| `make lint` | Runs only the MIB checks (`smilint` and the SMIv2 policy). |
| `make test` | Runs the automated test suite, including negative scenarios. |
| `make package` | Builds the release artifacts in `dist/` and verifies them. Set `VERSION=x.y.z`. |
| `make clean` | Removes `dist/` and Python caches. `make distclean` also removes `.venv/` and `.cache/`. |
| `make help` | Lists the targets. |

`python3 scripts/mibctl.py --help` lists the individual checks.

## Releases

Releases are published on the
[GitHub releases page](https://github.com/CloudNativeWorks/mibs/releases).
Each release contains:

- `cloudnativeworks-mibs-<version>.zip` and `.tar.gz`: MIB modules,
  registry, schema, license files, README and changelog
- every MIB module as an individual file
- `oid-registry.yaml`
- `SHA256SUMS`

Verify a download before use:

```sh
sha256sum -c SHA256SUMS          # Linux
shasum -a 256 -c SHA256SUMS      # macOS
```

Versions follow Semantic Versioning; see [docs/versioning.md](docs/versioning.md).

## Contributing

Contributions are welcome. Read [CONTRIBUTING.md](CONTRIBUTING.md) first.
New product-level allocations and changes to the allocation policy need
maintainer approval. Published OIDs are never changed or reused.

Report security issues as described in [SECURITY.md](SECURITY.md), not in
public issues.

## License

The contents of this repository (MIB modules, OID registry, documentation
and tooling) are licensed under the [Apache License 2.0](LICENSE). See
[NOTICE](NOTICE).

This license covers only what is published in this repository. A public
MIB repository does not make CloudNativeWorks products open source: the
products' source code, their commercial licenses, and the CloudNativeWorks
names, trademarks and logos are not licensed by this repository.
