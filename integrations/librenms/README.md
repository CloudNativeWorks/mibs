# LibreNMS

## CertAutoPilot notifications

LibreNMS logs a notification it has no handler for as one Info line in the
device's event log, whatever its severity, and with
`snmptraps.eventlog_detailed` on it writes every object as JSON, where
non-ASCII text is escaped (`gün` becomes `gün`). The handler in this
directory gives every CertAutoPilot notification a readable line at its own
severity:

| CertAutoPilot notification | LibreNMS severity |
|---|---|
| `certAutoPilotCertIssued`, `certAutoPilotCertRenewed`, `certAutoPilotDistSucceeded` (they clear an earlier notification) | Ok |
| severity `critical(3)` | Error |
| severity `warning(2)` | Warning |
| every other one | Info |

Example (a real notification, LibreNMS 26.11.0):

```text
Certificate Expiring Soon: snmp-demo2.lab.test | certificate: SNMP demo 2 (1 gün) | 1 day(s) left | project: demo | node: dev-env
```

LibreNMS keeps no alarm state from notifications: a clearing notification
is logged as Ok, it does not close the earlier line.

### Files

| File | Goes to (LibreNMS source tree) |
|---|---|
| `CertAutoPilotNotification.php` | `LibreNMS/Snmptrap/Handlers/` |
| `snmptraps-entries.php` | its 37 lines into the `trap_handlers` array of `config/snmptraps.php` |
| `CertAutoPilotNotificationTest.php` | `tests/Feature/SnmpTraps/` |
| `../../mibs/CLOUDNATIVEWORKS-MIB.mib`, `CERTAUTOPILOT-MIB.mib` | `mibs/cloudnativeworks/` (without the `.mib` extension) |

LibreNMS finds a trap handler only through `config/snmptraps.php`, which is
part of its code: the handler is not part of a LibreNMS release yet. Until
it is, an installation adds the files itself and keeps them across
upgrades. With the official Docker image, mount the handler and a copy of
the image's `config/snmptraps.php` with the lines added into the
`librenms`, `dispatcher` and `snmptrapd` containers, and put the MIB files
in a directory named by `SNMP_EXTRA_MIB_DIRS`:

```yaml
    volumes:
      - "./librenms:/data"
      - "./overrides/CertAutoPilotNotification.php:/opt/librenms/LibreNMS/Snmptrap/Handlers/CertAutoPilotNotification.php:ro"
      - "./overrides/snmptraps.php:/opt/librenms/config/snmptraps.php:ro"
```

Make a new copy of `config/snmptraps.php` from each LibreNMS release you
upgrade to: the mounted copy replaces the release's own list.

Notifications are matched to a device by their source address: add the
CertAutoPilot node (or the address of the NAT in front of it) as a device.
CertAutoPilot answers no SNMP requests, so add it as a ping-only device.

The LibreNMS `snmptrapd` sidecar takes one SNMPv3 user, created with
`createUser -e 0x$SNMP_ENGINEID`: use an SNMPv3 **trap** channel in
CertAutoPilot and set `SNMP_ENGINEID` to the channel's engine ID (or use
SNMPv2c).

### Tested

Against LibreNMS 26.11.0: the five tests in
`CertAutoPilotNotificationTest.php` and LibreNMS's EES power alarm trap
tests pass with its PHPUnit, and its other snmptrap tests give the same
result with and without the handler (two deliberate faults in the handler — severity mapping,
clearing list — each failed them); `pint --test` and `phpstan` report
nothing; real CertAutoPilot notifications (test, distribution failed and
succeeded, certificate expiring) arrived through the Docker `snmptrapd`
sidecar and were logged as shown above.

## Device discovery

No CloudNativeWorks module defines objects that can be read with GET yet
(CertAutoPilot only sends notifications), so there are no OS discovery or
polling definitions.
