# SPDX-License-Identifier: Apache-2.0
"""Promises CERTAUTOPILOT-MIB makes to receivers and to the product.

The module DESCRIPTION says every notification carries the same event
objects in the same order, and that the event objects can only be sent in
notifications (none can be read with GET). CertAutoPilot builds its
notifications from that order, so a change here must be deliberate.
"""

import re
import unittest

from tests.helpers import MIB_DIR

MODULE = MIB_DIR / "CERTAUTOPILOT-MIB.mib"

COMMON_OBJECTS = [
    "certAutoPilotEventType",
    "certAutoPilotSeverity",
    "certAutoPilotEventId",
    "certAutoPilotEventTime",
    "certAutoPilotProjectName",
    "certAutoPilotResourceType",
    "certAutoPilotResourceId",
    "certAutoPilotResourceName",
    "certAutoPilotSummary",
    "certAutoPilotDetailUrl",
    "certAutoPilotNodeName",
]


def strip_comments(text):
    return re.sub(r"--[^\n]*", "", text)


def notifications(text):
    """name -> list of OBJECTS for every NOTIFICATION-TYPE."""
    out = {}
    for m in re.finditer(r"(\w+)\s+NOTIFICATION-TYPE\s+OBJECTS\s*\{([^}]*)\}", text):
        out[m.group(1)] = [o.strip() for o in m.group(2).split(",") if o.strip()]
    return out


def group_members(text, name, clause):
    m = re.search(name + r"\s+(?:OBJECT|NOTIFICATION)-GROUP\s+" + clause + r"\s*\{([^}]*)\}", text)
    if not m:
        return None
    return [o.strip() for o in m.group(1).split(",") if o.strip()]


def object_access(text):
    """name -> (parent, MAX-ACCESS) for every OBJECT-TYPE."""
    out = {}
    for m in re.finditer(
        r"(\w+)\s+OBJECT-TYPE\s.*?MAX-ACCESS\s+([\w-]+).*?::=\s*\{\s*(\w+)\s+\d+\s*\}", text, re.S
    ):
        out[m.group(1)] = (m.group(3), m.group(2))
    return out


class CertAutoPilotModule(unittest.TestCase):
    def setUp(self):
        self.text = strip_comments(MODULE.read_text(encoding="ascii"))

    def test_every_notification_carries_the_common_objects_in_order(self):
        notifs = notifications(self.text)
        self.assertGreater(len(notifs), 0)
        for name, objects in notifs.items():
            with self.subTest(notification=name):
                self.assertEqual(objects, COMMON_OBJECTS)

    def test_every_notification_is_in_a_notification_group(self):
        # A published group never changes; later notifications get their
        # own group (certAutoPilotPinNotificationsGroup, 0.2.0).
        members = []
        for group in ("certAutoPilotNotificationsGroup", "certAutoPilotPinNotificationsGroup",
                      "certAutoPilotOrderNotificationsGroup", "certAutoPilotDomainCheckGroup",
                      "certAutoPilotAcmeServerGroup"):
            m = group_members(self.text, group, "NOTIFICATIONS")
            self.assertIsNotNone(m, group)
            members += m
        self.assertEqual(sorted(members), sorted(notifications(self.text)))

    def test_event_objects_are_only_sent_in_notifications(self):
        objects = object_access(self.text)
        self.assertGreater(len(objects), 0)
        group = group_members(self.text, "certAutoPilotEventObjectsGroup", "OBJECTS")
        self.assertEqual(sorted(group), sorted(objects))
        for name, (parent, access) in objects.items():
            with self.subTest(object=name):
                self.assertEqual(parent, "certAutoPilotEventObjects")
                self.assertEqual(access, "accessible-for-notify")

    def test_parsers_see_a_broken_copy(self):
        # The checks above must not pass on a module that breaks the promises.
        swapped = self.text.replace(
            "certAutoPilotEventType,\n                  certAutoPilotSeverity,",
            "certAutoPilotSeverity,\n                  certAutoPilotEventType,",
            1,
        )
        self.assertNotEqual(swapped, self.text)
        self.assertTrue(any(o != COMMON_OBJECTS for o in notifications(swapped).values()))
        readable = self.text.replace("accessible-for-notify", "read-only", 1)
        self.assertTrue(any(a == "read-only" for _, a in object_access(readable).values()))


if __name__ == "__main__":
    unittest.main()
