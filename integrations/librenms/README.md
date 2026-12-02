# LibreNMS

**Status: no discovery definitions yet.** No CloudNativeWorks module
defines objects that can be read with GET yet (CertAutoPilot only sends
notifications).

This directory will hold LibreNMS OS discovery and polling definitions
(keyed on product `sysObjectID` values under each product's `Identities`
branch) once products implement SNMP agents.

Until then, see [docs/integration-guide.md](../../docs/integration-guide.md#librenms)
for loading the MIB modules.
