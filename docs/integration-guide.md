# Monitoring integration guide

How to load the CloudNativeWorks MIB modules into common monitoring
systems.

> No CloudNativeWorks product exposes data through SNMP yet, and the
> modules define no managed objects. Loading them today gives OID names,
> not metrics. This guide covers module loading; product-specific
> templates are added under [`integrations/`](../integrations/) when the
> products implement SNMP.

In every case, load `CLOUDNATIVEWORKS-MIB` together with the product
modules, since product modules import from it. The standard modules they
import (`SNMPv2-SMI`, `SNMPv2-TC`, `SNMPv2-CONF`) ship with every SNMP
management tool.

Examples use `192.0.2.10` (RFC 5737 documentation range) and placeholder
credentials. Use SNMPv3 with `authPriv` in production.

## Net-SNMP

```sh
# Use the modules from a directory, for one command
snmptranslate -M +:/path/to/mibs -m ALL -Tp CLOUDNATIVEWORKS-MIB::cloudNativeWorks

# Or install them for the current user
mkdir -p ~/.snmp/mibs && cp /path/to/mibs/*.mib ~/.snmp/mibs/
echo 'mibs +ALL' >> ~/.snmp/snmp.conf
```

Debian and Ubuntu disable MIB loading by default (`mibs :` in
`/etc/snmp/snmp.conf`) and do not ship the IETF modules; install
`snmp-mibs-downloader` or provide the base modules yourself.

## Prometheus (snmp_exporter)

The `snmp_exporter` generator compiles MIBs into a `snmp.yml` module.
Copy the `.mib` files into the generator's MIB directory (or add the
directory to `MIBDIRS`), then reference objects in `generator.yml` by name.
Until the products define objects, there is nothing to walk; see
[`integrations/prometheus/`](../integrations/prometheus/).

## Zabbix

Zabbix uses Net-SNMP to translate OIDs. Copy the `.mib` files into the
Net-SNMP MIB directory of the Zabbix server and proxies (for example
`/usr/share/snmp/mibs`), and restart them. Items can then use symbolic
OIDs. See [`integrations/zabbix/`](../integrations/zabbix/).

## LibreNMS

Place the modules in a vendor directory under LibreNMS's `mibs/` tree (for
example `mibs/cloudnativeworks/`). Device discovery definitions are added
when products expose objects. See [`integrations/librenms/`](../integrations/librenms/).

## PRTG

Import the modules with the Paessler MIB Importer and save the resulting
`.oidlib` into PRTG's `snmplibs` folder, then use the SNMP Library sensor.
See [`integrations/prtg/`](../integrations/prtg/).

## Verifying a loaded MIB

Any Net-SNMP-based system can be checked with:

```sh
snmptranslate -m ALL -On ELCHI-MIB::elchiObjects
# .1.3.6.1.4.1.67885.1.1
```
