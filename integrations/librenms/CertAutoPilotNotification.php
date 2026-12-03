<?php

/**
 * CertAutoPilotNotification.php
 *
 * Handles every notification of CloudNativeWorks CertAutoPilot
 * (CERTAUTOPILOT-MIB, enterprise 1.3.6.1.4.1.67885.2): logs the event's
 * summary, the resource it is about, the days left on a certificate, the
 * project and the CertAutoPilot node, at the severity the notification
 * carries. A notification that clears an earlier one (a certificate issued
 * or renewed, a distribution that succeeded) is logged as Ok.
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
 * along with this program.  If not, see <https://www.gnu.org/licenses/>.
 *
 * @link       https://www.librenms.org
 *
 * @copyright  2026 CloudNativeWorks
 */

namespace LibreNMS\Snmptrap\Handlers;

use App\Models\Device;
use LibreNMS\Enum\Severity;
use LibreNMS\Interfaces\SnmptrapHandler;
use LibreNMS\Snmptrap\Trap;

class CertAutoPilotNotification implements SnmptrapHandler
{
    /**
     * Event types that clear an earlier notification about the same
     * resource (see the DESCRIPTION of each notification in CERTAUTOPILOT-MIB).
     */
    private const CLEARING = ['cert.issued', 'cert.renewed', 'distribution.success'];

    /**
     * Handle snmptrap.
     * Data is pre-parsed and delivered as a Trap.
     *
     * @param  Device  $device
     * @param  Trap  $trap
     * @return void
     */
    public function handle(Device $device, Trap $trap)
    {
        $type = $this->value($trap, 'certAutoPilotEventType');
        $summary = $this->value($trap, 'certAutoPilotSummary');
        if ($summary === '') {
            $summary = 'CertAutoPilot ' . ($type !== '' ? $type : $this->notificationName($trap));
        }

        $parts = [$summary];

        $resourceType = $this->value($trap, 'certAutoPilotResourceType');
        $resourceName = $this->value($trap, 'certAutoPilotResourceName');
        if ($resourceType !== '' || $resourceName !== '') {
            $parts[] = trim(str_replace('_', ' ', $resourceType) . ': ' . $resourceName, ': ');
        }

        $daysLeft = $this->daysLeft($trap);
        if ($daysLeft !== null) {
            $parts[] = match (true) {
                $daysLeft < 0 => 'expired ' . abs($daysLeft) . ' day(s) ago',
                default => $daysLeft . ' day(s) left',
            };
        }

        $project = $this->value($trap, 'certAutoPilotProjectName');
        if ($project !== '') {
            $parts[] = 'project: ' . $project;
        }

        $node = $this->value($trap, 'certAutoPilotNodeName');
        if ($node !== '') {
            $parts[] = 'node: ' . $node;
        }

        $trap->log(implode(' | ', $parts), $this->severity($trap, $type));
    }

    private function severity(Trap $trap, string $type): Severity
    {
        if (in_array($type, self::CLEARING, true)) {
            return Severity::Ok;
        }

        $severity = strtolower($this->value($trap, 'certAutoPilotSeverity'));

        return match (true) {
            str_contains($severity, 'critical') || $severity === '3' => Severity::Error,
            str_contains($severity, 'warning') || $severity === '2' => Severity::Warning,
            default => Severity::Info,
        };
    }

    private function daysLeft(Trap $trap): ?int
    {
        $value = $this->value($trap, 'certAutoPilotDaysLeft');
        if (preg_match('/^\s*(-?\d+)/', $value, $matches)) {
            return (int) $matches[1];
        }

        return null;
    }

    private function notificationName(Trap $trap): string
    {
        $oid = $trap->getTrapOid();
        $pos = strrpos($oid, ':');

        return $pos === false ? $oid : substr($oid, $pos + 1);
    }

    private function value(Trap $trap, string $object): string
    {
        $oid = $trap->findOid('CERTAUTOPILOT-MIB::' . $object);

        return $oid === '' ? '' : trim($trap->getOidData($oid), "\" \t\n\r\0\x0B");
    }
}
