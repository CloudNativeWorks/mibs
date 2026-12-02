# Prometheus (snmp_exporter)

**Status: no generator configuration yet.** No CloudNativeWorks product
exposes data through SNMP, and the MIB modules define no managed objects,
so there is nothing for `snmp_exporter` to walk.

This directory will hold `generator.yml` fragments for the
[snmp_exporter generator](https://github.com/prometheus/snmp_exporter/tree/main/generator)
once products release SNMP objects.

Until then, see [docs/integration-guide.md](../../docs/integration-guide.md#prometheus-snmp_exporter)
for loading the MIB modules.
