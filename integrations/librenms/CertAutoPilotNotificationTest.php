<?php

/*
 * CertAutoPilotNotificationTest.php
 *
 * This program is free software: you can redistribute it and/or modify
 * it under the terms of the GNU General Public License as published by
 * the Free Software Foundation, either version 3 of the License, or
 * (at your option) any later version.
 *
 * This program is distributed in the hope that it will be useful,
 * but WITHOUT ANY WARRANTY; without even the implied warranty of
 * MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.See the
 * GNU General Public License for more details.
 *
 * You should have received a copy of the GNU General Public License
 * along with this program. If not, see <https://www.gnu.org/licenses/>.
 *
 * Tests for CloudNativeWorks CertAutoPilot notifications (CERTAUTOPILOT-MIB).
 * The trap bodies are what snmptrapd handed LibreNMS for notifications
 * CertAutoPilot sent.
 *
 * @package LibreNMS
 * @link https://www.librenms.org
 */

namespace LibreNMS\Tests\Feature\SnmpTraps;

use LibreNMS\Enum\Severity;

final class CertAutoPilotNotificationTest extends SnmpTrapTestCase
{
    public function testCertificateExpiringSoonIsAnError(): void
    {
        $this->assertTrapLogsMessage(<<<'TRAP'
{{ hostname }}
UDP: [{{ ip }}]:59201->[172.18.0.6]:162
DISMAN-EVENT-MIB::sysUpTimeInstance 0:1:05:04.16
SNMPv2-MIB::snmpTrapOID.0 CERTAUTOPILOT-MIB::certAutoPilotCertExpiringSoon
CERTAUTOPILOT-MIB::certAutoPilotEventType.0 cert.expiring_soon
CERTAUTOPILOT-MIB::certAutoPilotSeverity.0 critical
CERTAUTOPILOT-MIB::certAutoPilotEventId.0 6b111f66f73fda2fc6cf0cf2
CERTAUTOPILOT-MIB::certAutoPilotEventTime.0 2026-12-3,7:51:0.0,+0:0
CERTAUTOPILOT-MIB::certAutoPilotProjectName.0 demo
CERTAUTOPILOT-MIB::certAutoPilotResourceType.0 certificate
CERTAUTOPILOT-MIB::certAutoPilotResourceId.0 6b111e77f73fda2fc6cf0cbc
CERTAUTOPILOT-MIB::certAutoPilotResourceName.0 SNMP demo (2 gün)
CERTAUTOPILOT-MIB::certAutoPilotSummary.0 "Certificate Expiring Soon: snmp-demo.lab.test"
CERTAUTOPILOT-MIB::certAutoPilotDetailUrl.0 ""
CERTAUTOPILOT-MIB::certAutoPilotNodeName.0 dev-env
CERTAUTOPILOT-MIB::certAutoPilotCertificateName.0 SNMP demo (2 gün)
CERTAUTOPILOT-MIB::certAutoPilotPrimaryDomain.0 snmp-demo.lab.test
CERTAUTOPILOT-MIB::certAutoPilotExpiresAt.0 2026-12-5,7:47:2.0,+0:0
CERTAUTOPILOT-MIB::certAutoPilotDaysLeft.0 2 days
TRAP,
            'Certificate Expiring Soon: snmp-demo.lab.test | certificate: SNMP demo (2 gün) | 2 day(s) left | project: demo | node: dev-env',
            'Could not handle certAutoPilotCertExpiringSoon',
            [Severity::Error],
        );
    }

    public function testDistributionFailedIsAWarning(): void
    {
        $this->assertTrapLogsMessage(<<<'TRAP'
{{ hostname }}
UDP: [{{ ip }}]:59201->[172.18.0.6]:162
DISMAN-EVENT-MIB::sysUpTimeInstance 0:1:01:08.18
SNMPv2-MIB::snmpTrapOID.0 CERTAUTOPILOT-MIB::certAutoPilotDistFailed
CERTAUTOPILOT-MIB::certAutoPilotEventType.0 distribution.failed
CERTAUTOPILOT-MIB::certAutoPilotSeverity.0 warning
CERTAUTOPILOT-MIB::certAutoPilotEventId.0 6b111e7af73fda2fc6cf0cd4
CERTAUTOPILOT-MIB::certAutoPilotProjectName.0 demo
CERTAUTOPILOT-MIB::certAutoPilotResourceType.0 distribution
CERTAUTOPILOT-MIB::certAutoPilotResourceId.0 6b111e77f73fda2fc6cf0cc6
CERTAUTOPILOT-MIB::certAutoPilotResourceName.0 snmp-demo.lab.test (webhook)
CERTAUTOPILOT-MIB::certAutoPilotSummary.0 Distribution Failed: snmp-demo.lab.test
CERTAUTOPILOT-MIB::certAutoPilotNodeName.0 dev-env
CERTAUTOPILOT-MIB::certAutoPilotDaysLeft.0 2 days
TRAP,
            'Distribution Failed: snmp-demo.lab.test | distribution: snmp-demo.lab.test (webhook) | 2 day(s) left | project: demo | node: dev-env',
            'Could not handle certAutoPilotDistFailed',
            [Severity::Warning],
        );
    }

    public function testRenewedClearsAsOk(): void
    {
        $this->assertTrapLogsMessage(<<<'TRAP'
{{ hostname }}
UDP: [{{ ip }}]:59201->[172.18.0.6]:162
DISMAN-EVENT-MIB::sysUpTimeInstance 0:2:00:00.00
SNMPv2-MIB::snmpTrapOID.0 CERTAUTOPILOT-MIB::certAutoPilotCertRenewed
CERTAUTOPILOT-MIB::certAutoPilotEventType.0 cert.renewed
CERTAUTOPILOT-MIB::certAutoPilotSeverity.0 info
CERTAUTOPILOT-MIB::certAutoPilotProjectName.0 demo
CERTAUTOPILOT-MIB::certAutoPilotResourceType.0 certificate
CERTAUTOPILOT-MIB::certAutoPilotResourceName.0 shop
CERTAUTOPILOT-MIB::certAutoPilotSummary.0 Certificate Renewed: shop.example.com
CERTAUTOPILOT-MIB::certAutoPilotNodeName.0 cap-1
CERTAUTOPILOT-MIB::certAutoPilotDaysLeft.0 90 days
TRAP,
            'Certificate Renewed: shop.example.com | certificate: shop | 90 day(s) left | project: demo | node: cap-1',
            'Could not handle certAutoPilotCertRenewed',
            [Severity::Ok],
        );
    }

    public function testExpiredCountsDaysAgo(): void
    {
        $this->assertTrapLogsMessage(<<<'TRAP'
{{ hostname }}
UDP: [{{ ip }}]:59201->[172.18.0.6]:162
DISMAN-EVENT-MIB::sysUpTimeInstance 0:2:00:00.00
SNMPv2-MIB::snmpTrapOID.0 CERTAUTOPILOT-MIB::certAutoPilotCertExpired
CERTAUTOPILOT-MIB::certAutoPilotEventType.0 cert.expired
CERTAUTOPILOT-MIB::certAutoPilotSeverity.0 critical
CERTAUTOPILOT-MIB::certAutoPilotResourceType.0 certificate
CERTAUTOPILOT-MIB::certAutoPilotResourceName.0 shop
CERTAUTOPILOT-MIB::certAutoPilotSummary.0 Certificate Expired: shop.example.com
CERTAUTOPILOT-MIB::certAutoPilotDaysLeft.0 -3 days
TRAP,
            'Certificate Expired: shop.example.com | certificate: shop | expired 3 day(s) ago',
            'Could not handle certAutoPilotCertExpired',
            [Severity::Error],
        );
    }

    public function testDiscoveryServerAndTestNotification(): void
    {
        $this->assertTrapLogsMessage(<<<'TRAP'
{{ hostname }}
UDP: [{{ ip }}]:59201->[172.18.0.6]:162
DISMAN-EVENT-MIB::sysUpTimeInstance 0:2:00:00.00
SNMPv2-MIB::snmpTrapOID.0 CERTAUTOPILOT-MIB::certAutoPilotDiscKexDowngraded
CERTAUTOPILOT-MIB::certAutoPilotEventType.0 discovery.kex_downgraded
CERTAUTOPILOT-MIB::certAutoPilotSeverity.0 warning
CERTAUTOPILOT-MIB::certAutoPilotResourceType.0 discovered_server
CERTAUTOPILOT-MIB::certAutoPilotResourceName.0 www.example.com:443
CERTAUTOPILOT-MIB::certAutoPilotSummary.0 Quantum-safe key exchange lost: www.example.com:443
CERTAUTOPILOT-MIB::certAutoPilotProjectName.0 demo
TRAP,
            'Quantum-safe key exchange lost: www.example.com:443 | discovered server: www.example.com:443 | project: demo',
            'Could not handle certAutoPilotDiscKexDowngraded',
            [Severity::Warning],
        );

        $this->assertTrapLogsMessage(<<<'TRAP'
{{ hostname }}
UDP: [{{ ip }}]:59201->[172.18.0.6]:162
DISMAN-EVENT-MIB::sysUpTimeInstance 0:1:00:32.10
SNMPv2-MIB::snmpTrapOID.0 CERTAUTOPILOT-MIB::certAutoPilotTestNotification
CERTAUTOPILOT-MIB::certAutoPilotEventType.0 test
CERTAUTOPILOT-MIB::certAutoPilotSeverity.0 info
CERTAUTOPILOT-MIB::certAutoPilotProjectName.0 demo
CERTAUTOPILOT-MIB::certAutoPilotResourceType.0 ""
CERTAUTOPILOT-MIB::certAutoPilotResourceId.0 ""
CERTAUTOPILOT-MIB::certAutoPilotResourceName.0 ""
CERTAUTOPILOT-MIB::certAutoPilotSummary.0 CertAutoPilot Test Notification
CERTAUTOPILOT-MIB::certAutoPilotNodeName.0 dev-env
TRAP,
            'CertAutoPilot Test Notification | project: demo | node: dev-env',
            'Could not handle certAutoPilotTestNotification',
            [Severity::Info],
        );
    }
}
