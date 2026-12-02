# Zabbix

**Status: no templates yet.** No CloudNativeWorks module defines objects
that can be read with GET yet (CertAutoPilot only sends notifications), so there is
nothing for a Zabbix template to collect.

This directory will hold Zabbix templates (YAML export format) for each
product once its SNMP objects are released. Each template will name the
MIB module revision and repository release it was built against.

Until then, see [docs/integration-guide.md](../../docs/integration-guide.md#zabbix)
for loading the MIB modules into Zabbix.
