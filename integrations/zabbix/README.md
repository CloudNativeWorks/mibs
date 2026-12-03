# Zabbix

## CertAutoPilot notifications

`certautopilot_snmp_traps.yaml` is a Zabbix 7.0 template, **CertAutoPilot by
SNMP traps**. One SNMP trap item (`snmptrap["CERTAUTOPILOT-MIB::certAutoPilot"]`,
log) keeps every CertAutoPilot notification; six triggers open problems:

| Trigger | Opens on | Severity | Closed by |
|---|---|---|---|
| Certificate needs attention (critical) | `certAutoPilotCertExpiringSoon`, `…CertExpired`, `…CertRenewalFailed` with severity `critical(3)` | High | `certAutoPilotCertRenewed` of the same certificate |
| Certificate needs attention | the same with severity `info(1)` or `warning(2)` | Warning | `certAutoPilotCertRenewed` of the same certificate |
| Certificate issuance failed | `certAutoPilotCertIssuanceFailed` | Average | `certAutoPilotCertIssued` of the same certificate |
| Distribution failed | `certAutoPilotDistFailed`, `…DistRollbackFailed` | Average | `certAutoPilotDistSucceeded` of the same distribution |
| CertAutoPilot critical event | any other notification with severity `critical(3)` | High | by hand |
| CertAutoPilot warning event | any other notification with severity `warning(2)` | Warning | by hand |

Every problem is named by the notification's `certAutoPilotSummary` and
tagged `resource` (`certAutoPilotResourceId`), `resource_type` and
`project`. A clearing notification closes only the problems whose
`resource` tag has the same value (event correlation by tag value), so
renewing one certificate does not close another's problem. Each matching
notification opens its own problem (multiple problem events); problems can
be closed by hand.

### Setup

1. The snmptrapd that writes Zabbix's trap file needs the CertAutoPilot MIB
   modules (`mibs/` of this repository and the four base modules named in
   `scripts/base-mibs.txt`) and the CertAutoPilot user. With the official
   `zabbix/zabbix-snmptraps` image, mount the modules on
   `/var/lib/zabbix/mibs` and add the user in
   `/var/lib/zabbix/snmptrapd_config/snmptrapd_custom.conf`:

   ```text
   # SNMPv3 trap channel: the engine ID shown on the CertAutoPilot channel
   createUser -e 0x<engine-id> <user> SHA-256 <auth-passphrase> AES <priv-passphrase>
   authUser log,execute <user> priv
   ```

   The image listens on UDP 1162 and accepts the SNMPv2c community
   `public` by default.
2. Import the template (**Data collection → Templates → Import**).
3. Create a host for CertAutoPilot with an **SNMP interface** whose address
   is where the notifications come from — the CertAutoPilot node, or the
   NAT address in front of it — and link the template. CertAutoPilot answers
   no SNMP requests; the interface is only used to match notifications.

### Tested

Against Zabbix 7.0.32 (`zabbix/zabbix-*:ubuntu-7.0.32`, PostgreSQL 16): the
template imports through the API; real CertAutoPilot notifications arrived
over SNMPv3; a failed distribution opened *Distribution failed* (Average),
the same distribution succeeding closed it, and a certificate one day before
expiry opened *Certificate needs attention (critical)* (High).

## Polling

No CloudNativeWorks module defines objects that can be read with GET yet,
so there are no polling templates.
