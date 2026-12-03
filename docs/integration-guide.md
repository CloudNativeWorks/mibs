# Monitoring integration guide

How to load the CloudNativeWorks MIB modules into common monitoring
systems.

> `CERTAUTOPILOT-MIB` defines the notifications CertAutoPilot sends through
> its SNMP notification channel; see [Receiving CertAutoPilot
> notifications](#receiving-certautopilot-notifications). No module defines
> objects that can be read with GET yet, so there is nothing to poll.
> Product-specific templates are added under
> [`integrations/`](../integrations/) when the products implement them.

In every case, load `CLOUDNATIVEWORKS-MIB` together with the product
modules, since product modules import from it. The standard modules they
import (`SNMPv2-SMI`, `SNMPv2-TC`, `SNMPv2-CONF`, `SNMP-FRAMEWORK-MIB`)
ship with Net-SNMP and most SNMP management tools.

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
OIDs. For CertAutoPilot notifications, the template in
[`integrations/zabbix/`](../integrations/zabbix/) opens a problem for the
ones that need attention and closes it when the clearing notification for
the same resource arrives.

## LibreNMS

Place the modules in a vendor directory under LibreNMS's `mibs/` tree (for
example `mibs/cloudnativeworks/`). Without a handler, LibreNMS logs every
CertAutoPilot notification as one Info line; the trap handler in
[`integrations/librenms/`](../integrations/librenms/) logs a readable line at
the notification's own severity. Device discovery definitions are added when
products expose objects.

## PRTG

Import the modules with the Paessler MIB Importer and save the resulting
`.oidlib` into PRTG's `snmplibs` folder, then use the SNMP Library sensor.
See [`integrations/prtg/`](../integrations/prtg/).

## Receiving CertAutoPilot notifications

CertAutoPilot sends one notification per event through an SNMP
notification channel: SNMPv2c or SNMPv3, as a trap (not acknowledged) or
an inform (acknowledged; CertAutoPilot retries until the receiver answers
or the attempts run out). The notification OID names the event, for
example `CERTAUTOPILOT-MIB::certAutoPilotCertExpiringSoon`, and the
variable bindings follow the `OBJECTS` clause of the module.

The examples below are Net-SNMP `snmptrapd.conf` lines, checked against
Net-SNMP 5.9.4 (Ubuntu 24.04) and 5.9.5.2. Values in angle brackets are
placeholders.

```text
# SNMPv2c
authCommunity log <community>

# SNMPv3 trap: CertAutoPilot is the authoritative engine. Use the engine ID
# shown on the CertAutoPilot channel.
createUser -e 0x<engine-id> <user> SHA-256 "<auth-passphrase>" AES "<priv-passphrase>"
authUser log <user> priv

# SNMPv3 inform: the receiver is the authoritative engine, no -e.
createUser <user> SHA-256 "<auth-passphrase>" AES "<priv-passphrase>"
authUser log <user> priv
```

- `authUser` takes one user per line.
- Authentication protocols: `SHA`, `SHA-224`, `SHA-256`, `SHA-384`,
  `SHA-512`. Privacy: `AES` (AES-128) and, when Net-SNMP is built with
  Blumenthal AES support, `AES192` and `AES256`. The Ubuntu 24.04 package
  supports them; the Homebrew build does not (`unknown privProtocol`).
- A trap with a wrong community or passphrase, and an SNMPv2c inform with a
  wrong community, is dropped without a log line; the inform then times out
  on the sender. An SNMPv3 inform with an unknown user or a wrong
  passphrase is answered with a report at once, and CertAutoPilot records
  it as refused credentials (not retried).
- For SNMPv3 traps the receiver checks the sender's engine time (RFC 3414,
  a window of about 150 seconds). Keep the clocks of every CertAutoPilot
  node synchronised with NTP, or use informs.
- Load the CloudNativeWorks modules in the receiver (`-M +:/path/to/mibs
  -m +CERTAUTOPILOT-MIB`, or the installation steps above). Without them,
  text objects are shown as `Hex-STRING`, because they are UTF-8.
- The receiver sees the source address after any NAT on the way; the
  `certAutoPilotNodeName` object names the CertAutoPilot node that sent
  the notification.

Monitoring systems that take traps from `snmptrapd` (Zabbix, LibreNMS,
PRTG and others) need the same modules loaded where they decode the
traps.

## Verifying a loaded MIB

Any Net-SNMP-based system can be checked with:

```sh
snmptranslate -m ALL -On ELCHI-MIB::elchiObjects
# .1.3.6.1.4.1.67885.1.1
snmptranslate -m ALL -On CERTAUTOPILOT-MIB::certAutoPilotCertExpiringSoon
# .1.3.6.1.4.1.67885.2.0.3
```
