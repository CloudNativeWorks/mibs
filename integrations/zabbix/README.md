# Zabbix

**Status: no templates yet.** No CloudNativeWorks product exposes data
through SNMP, and the MIB modules define no managed objects, so there is
nothing for a Zabbix template to collect.

This directory will hold Zabbix templates (YAML export format) for each
product once its SNMP objects are released. Each template will name the
MIB module revision and repository release it was built against.

Until then, see [docs/integration-guide.md](../../docs/integration-guide.md#zabbix)
for loading the MIB modules into Zabbix.
