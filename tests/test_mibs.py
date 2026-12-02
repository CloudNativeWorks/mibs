# SPDX-License-Identifier: Apache-2.0
"""MIB syntax, imports, registry consistency and Net-SNMP resolution.

These tests run the real tools (smilint, smidump, smidiff, snmptranslate).
They fail, rather than skip, when the tools are missing.
"""

import subprocess
import tempfile
import unittest
from pathlib import Path

from tests.helpers import (
    BASE_DIR,
    MIB_DIR,
    ROOT,
    TempMibDir,
    entry,
    module_text,
    registry,
    require_tools,
)

import cnw_mib

# Fixtures use 32473, the Private Enterprise Number reserved for
# documentation (RFC 5612), so they never resemble real allocations.
DOC_PEN = "1.3.6.1.4.1.32473"

SMI_IMPORTS = "    MODULE-IDENTITY, enterprises FROM SNMPv2-SMI"


def setUpModule():
    require_tools()


def real_modules():
    modules, problems = cnw_mib.discover(MIB_DIR)
    assert not problems, problems
    return modules


def real_definitions():
    defs = []
    for mod in real_modules().values():
        defs += cnw_mib.definitions(mod, [MIB_DIR, BASE_DIR])
    return defs


class Discovery(unittest.TestCase):
    def test_real_modules(self):
        self.assertEqual(
            sorted(real_modules()),
            [
                "CERTAUTOPILOT-MIB",
                "CLOUDNATIVEWORKS-MIB",
                "CLOUDNATIVEWORKS-TC-MIB",
                "CLUSTEREYE-MIB",
                "ELCHI-MIB",
                "MERGEPILOT-MIB",
            ],
        )

    def test_imports_parsed(self):
        mods = real_modules()
        self.assertEqual(mods["CLOUDNATIVEWORKS-MIB"].imports, ["SNMPv2-SMI"])
        self.assertEqual(mods["ELCHI-MIB"].imports, ["SNMPv2-SMI", "CLOUDNATIVEWORKS-MIB"])

    def test_comments_do_not_hide_or_invent_imports(self):
        text = (
            'X-MIB DEFINITIONS ::= BEGIN\n'
            'IMPORTS a FROM A-MIB -- b FROM COMMENTED-MIB\n'
            '  c FROM C-MIB -- inline -- d FROM D-MIB;\n'
            'x OBJECT IDENTIFIER ::= { a 1 } -- ";" FROM E-MIB\n'
            'END\n'
        )
        with TempMibDir() as d:
            path = d.path / "X-MIB.mib"
            path.write_text(text)
            mib, problems = cnw_mib.parse_mib_file(path)
        self.assertEqual(problems, [])
        self.assertEqual(mib.imports, ["A-MIB", "C-MIB", "D-MIB"])

    def test_dashes_inside_strings_are_not_comments(self):
        self.assertEqual(
            cnw_mib.strip_comments('DESCRIPTION "a -- b" -- gone'), 'DESCRIPTION "a -- b" '
        )

    def test_file_name_must_match_module(self):
        with TempMibDir() as d:
            path = d.path / "WRONG-NAME.mib"
            path.write_text(module_text("RIGHT-MIB", "rightMIB", f"{{ enterprises 32473 }}", SMI_IMPORTS))
            _, problems = cnw_mib.parse_mib_file(path)
        self.assertTrue(any("file name must be RIGHT-MIB.mib" in p for p in problems), problems)

    def test_non_ascii_rejected(self):
        with TempMibDir() as d:
            path = d.path / "X-MIB.mib"
            path.write_bytes("X-MIB DEFINITIONS ::= BEGIN -- ç \nEND\n".encode())
            mib, problems = cnw_mib.parse_mib_file(path)
        self.assertIsNone(mib)
        self.assertTrue(any("non-ASCII" in p for p in problems), problems)

    def test_unexpected_file_and_duplicate_module(self):
        with TempMibDir(copy_repo=True) as d:
            (d.path / "notes.txt").write_text("x")
            (d.path / "COPY.mib").write_text((MIB_DIR / "ELCHI-MIB.mib").read_text())
            _, problems = cnw_mib.discover(d.path)
        self.assertTrue(any("notes.txt: unexpected file" in p for p in problems), problems)
        self.assertTrue(any("module ELCHI-MIB defined in both" in p for p in problems), problems)


class Dependencies(unittest.TestCase):
    def test_real_dependencies(self):
        self.assertEqual(cnw_mib.dependency_problems(real_modules(), [BASE_DIR]), [])

    def test_missing_dependency(self):
        with TempMibDir(copy_repo=True) as d:
            d.write(
                "X-MIB",
                module_text(
                    "X-MIB", "xMIB", "{ enterprises 32473 }",
                    SMI_IMPORTS + "\n    Foo FROM NO-SUCH-MIB",
                ),
            )
            modules, _ = cnw_mib.discover(d.path)
            problems = cnw_mib.dependency_problems(modules, [BASE_DIR])
            lint = cnw_mib.lint(modules["X-MIB"], d.search_dirs)
        self.assertTrue(any("imports NO-SUCH-MIB" in p for p in problems), problems)
        self.assertTrue(any("NO-SUCH-MIB" in p for p in lint), lint)

    def test_cycle_detected(self):
        a = module_text(
            "CYCLE-A-MIB", "cycleAMIB", "{ enterprises 32473 }",
            SMI_IMPORTS + "\n    cycleB FROM CYCLE-B-MIB",
            "cycleA OBJECT IDENTIFIER ::= { cycleAMIB 1 }\n",
        )
        b = module_text(
            "CYCLE-B-MIB", "cycleBMIB", "{ cycleA 1 }",
            "    MODULE-IDENTITY FROM SNMPv2-SMI\n    cycleA FROM CYCLE-A-MIB",
            "cycleB OBJECT IDENTIFIER ::= { cycleBMIB 1 }\n",
        )
        with TempMibDir({"CYCLE-A-MIB": a, "CYCLE-B-MIB": b}) as d:
            modules, _ = cnw_mib.discover(d.path)
            problems = cnw_mib.dependency_problems(modules, [BASE_DIR])
        self.assertIn("import cycle: CYCLE-A-MIB -> CYCLE-B-MIB -> CYCLE-A-MIB", problems)

    def test_self_import(self):
        text = module_text("SELF-MIB", "selfMIB", "{ enterprises 32473 }",
                           SMI_IMPORTS + "\n    selfMIB FROM SELF-MIB")
        with TempMibDir({"SELF-MIB": text}) as d:
            modules, _ = cnw_mib.discover(d.path)
            problems = cnw_mib.dependency_problems(modules, [BASE_DIR])
        self.assertTrue(any("imports itself" in p for p in problems), problems)


class Lint(unittest.TestCase):
    def test_real_modules_are_clean(self):
        for mod in real_modules().values():
            with self.subTest(module=mod.module):
                self.assertEqual(cnw_mib.lint(mod, [MIB_DIR, BASE_DIR]), [])
                self.assertEqual(cnw_mib.policy_problems(mod, [MIB_DIR, BASE_DIR]), [])

    def lint_text(self, module, text):
        """smilint findings plus repository policy findings."""
        with TempMibDir({module: text}) as d:
            modules, _ = cnw_mib.discover(d.path)
            mod = modules[module]
            return cnw_mib.lint(mod, d.search_dirs) + cnw_mib.policy_problems(mod, d.search_dirs)

    def assertLint(self, problems, fragment):
        self.assertTrue(any(fragment in p for p in problems), f"{fragment!r} not in {problems}")

    def test_syntax_error_reported(self):
        text = module_text("BROKEN-MIB", "brokenMIB", "{ enterprises 32473 }", SMI_IMPORTS,
                           "brokenNode OBJECT IDENTIFIER { brokenMIB 1 }\n")
        self.assertLint(self.lint_text("BROKEN-MIB", text), "syntax error")

    def test_oid_registered_twice_reported(self):
        text = module_text("TWICE-MIB", "twiceMIB", "{ enterprises 32473 }", SMI_IMPORTS,
                           "twiceNode OBJECT IDENTIFIER ::= { twiceMIB }\n")
        self.assertLint(self.lint_text("TWICE-MIB", text), "{oid-registered}")

    def test_undefined_identifier_reported(self):
        text = module_text("UNDEF-MIB", "undefMIB", "{ enterprises 32473 }", SMI_IMPORTS,
                           "undefNode OBJECT IDENTIFIER ::= { notImported 1 }\n")
        self.assertLint(self.lint_text("UNDEF-MIB", text), "notImported")

    def test_smiv1_clauses_in_smiv2_module_reported(self):
        text = module_text(
            "V1STYLE-MIB", "v1StyleMIB", "{ enterprises 32473 }",
            "    MODULE-IDENTITY, OBJECT-TYPE, Integer32, enterprises FROM SNMPv2-SMI",
            """
            v1StyleValue OBJECT-TYPE
                SYNTAX      Integer32
                ACCESS      read-only
                STATUS      mandatory
                DESCRIPTION "SMIv1 clauses."
                ::= { v1StyleMIB 1 }
            """,
        )
        problems = self.lint_text("V1STYLE-MIB", text)
        self.assertLint(problems, "mandatory")

    def test_missing_module_identity_reported(self):
        text = """
            NOID-MIB DEFINITIONS ::= BEGIN
            IMPORTS enterprises FROM SNMPv2-SMI;
            noIdRoot OBJECT IDENTIFIER ::= { enterprises 32473 }
            END
        """
        problems = self.lint_text("NOID-MIB", text)
        self.assertLint(problems, "NOID-MIB: must be an SMIv2 module (found SMIv1)")
        self.assertLint(problems, "NOID-MIB: has no MODULE-IDENTITY")


KINDS_MIB = module_text(
    "KINDS-MIB",
    "kindsMIB",
    "{ enterprises 32473 }",
    "    MODULE-IDENTITY, OBJECT-TYPE, NOTIFICATION-TYPE, OBJECT-IDENTITY,\n"
    "    Integer32, enterprises FROM SNMPv2-SMI\n"
    "    MODULE-COMPLIANCE, OBJECT-GROUP, NOTIFICATION-GROUP FROM SNMPv2-CONF",
    """
    kindsNotifications OBJECT IDENTIFIER ::= { kindsMIB 0 }
    kindsObjects OBJECT IDENTIFIER ::= { kindsMIB 1 }
    kindsConformance OBJECT IDENTIFIER ::= { kindsMIB 2 }
    kindsIdentity OBJECT-IDENTITY
        STATUS deprecated
        DESCRIPTION "Test identity."
        ::= { kindsMIB 3 }
    kindsScalar OBJECT-TYPE
        SYNTAX Integer32 MAX-ACCESS read-only STATUS current
        DESCRIPTION "Test scalar." ::= { kindsObjects 1 }
    kindsTable OBJECT-TYPE
        SYNTAX SEQUENCE OF KindsEntry MAX-ACCESS not-accessible STATUS current
        DESCRIPTION "Test table." ::= { kindsObjects 2 }
    kindsEntry OBJECT-TYPE
        SYNTAX KindsEntry MAX-ACCESS not-accessible STATUS current
        DESCRIPTION "Test row." INDEX { kindsIndex } ::= { kindsTable 1 }
    KindsEntry ::= SEQUENCE { kindsIndex Integer32, kindsValue Integer32 }
    kindsIndex OBJECT-TYPE
        SYNTAX Integer32 (1..10) MAX-ACCESS not-accessible STATUS current
        DESCRIPTION "Test index." ::= { kindsEntry 1 }
    kindsValue OBJECT-TYPE
        SYNTAX Integer32 MAX-ACCESS read-only STATUS current
        DESCRIPTION "Test column." ::= { kindsEntry 2 }
    kindsEvent NOTIFICATION-TYPE
        OBJECTS { kindsValue } STATUS current
        DESCRIPTION "Test notification." ::= { kindsNotifications 1 }
    kindsCompliance MODULE-COMPLIANCE
        STATUS current DESCRIPTION "Test compliance."
        MODULE MANDATORY-GROUPS { kindsGroup, kindsEventGroup }
        ::= { kindsConformance 1 }
    kindsGroup OBJECT-GROUP
        OBJECTS { kindsScalar, kindsValue } STATUS current
        DESCRIPTION "Test group." ::= { kindsConformance 2 }
    kindsEventGroup NOTIFICATION-GROUP
        NOTIFICATIONS { kindsEvent } STATUS current
        DESCRIPTION "Test notification group." ::= { kindsConformance 3 }
    """,
)


class Definitions(unittest.TestCase):
    def test_every_smi_kind(self):
        with TempMibDir({"KINDS-MIB": KINDS_MIB}) as d:
            modules, _ = cnw_mib.discover(d.path)
            self.assertEqual(cnw_mib.lint(modules["KINDS-MIB"], d.search_dirs), [])
            defs = cnw_mib.definitions(modules["KINDS-MIB"], d.search_dirs)
        got = {x.name: (x.kind, x.oid[len(DOC_PEN):], x.status) for x in defs}
        self.assertEqual(
            got,
            {
                "kindsMIB": ("module-identity", "", "current"),
                "kindsNotifications": ("node", ".0", "current"),
                "kindsObjects": ("node", ".1", "current"),
                "kindsConformance": ("node", ".2", "current"),
                "kindsIdentity": ("object-identity", ".3", "deprecated"),
                "kindsScalar": ("scalar", ".1.1", "current"),
                "kindsTable": ("table", ".1.2", "current"),
                "kindsEntry": ("row", ".1.2.1", "current"),
                "kindsIndex": ("column", ".1.2.1.1", "current"),
                "kindsValue": ("column", ".1.2.1.2", "current"),
                "kindsEvent": ("notification", ".0.1", "current"),
                "kindsCompliance": ("compliance", ".2.1", "current"),
                "kindsGroup": ("group", ".2.2", "current"),
                "kindsEventGroup": ("group", ".2.3", "current"),
            },
        )


class Consistency(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.modules = real_modules()
        cls.defs = real_definitions()

    def check(self, doc, defs=None):
        return cnw_mib.consistency_problems(doc, self.modules, defs or self.defs)

    def assertProblem(self, problems, fragment):
        self.assertTrue(any(fragment in p for p in problems), f"{fragment!r} not in {problems}")

    def test_real_registry_matches_mibs(self):
        self.assertEqual(self.check(registry()), [])

    def test_mib_definition_missing_from_registry(self):
        doc = registry()
        doc["allocations"].remove(entry(doc, "elchiGroups"))
        self.assertProblem(self.check(doc), "ELCHI-MIB::elchiGroups (1.3.6.1.4.1.67885.1.2.2): defined in a MIB but not in the registry")

    def test_registry_entry_missing_from_mib(self):
        doc = registry()
        doc["allocations"].append({**entry(doc, "elchiGroups"), "oid": f"{ROOT}.1.2.9", "name": "elchiGhost"})
        self.assertProblem(self.check(doc), "elchiGhost (1.3.6.1.4.1.67885.1.2.9): not defined in ELCHI-MIB")

    def test_name_module_type_and_status_mismatch(self):
        doc = registry()
        entry(doc, "elchiGroups").update(name="elchiGroupz")
        entry(doc, "elchiObjects").update(module="CLUSTEREYE-MIB")
        entry(doc, "elchiIdentities").update(type="identity")
        entry(doc, "elchiCompliances").update(status="deprecated", deprecation_date="2026-12-03")
        problems = self.check(doc)
        self.assertProblem(problems, "registry name is elchiGroupz")
        self.assertProblem(problems, "registry module is CLUSTEREYE-MIB")
        self.assertProblem(problems, "registry type 'identity' does not match SMI kind 'node'")
        self.assertProblem(problems, "SMI STATUS is current, registry status deprecated")

    def test_reserved_entry_must_not_be_defined(self):
        doc = registry()
        entry(doc, "elchiIdentities")["status"] = "reserved"
        self.assertProblem(self.check(doc), "registry status is 'reserved' but the OID is defined")

    def test_unknown_module(self):
        doc = registry()
        doc["allocations"].append({**entry(doc, "elchiGroups"), "oid": f"{ROOT}.1.2.9",
                                   "name": "elchiElsewhere", "module": "ELCHI-EXTRA-MIB"})
        self.assertProblem(self.check(doc), "module ELCHI-EXTRA-MIB is not in mibs/")

    def test_same_oid_defined_by_two_modules(self):
        dup = cnw_mib.Definition("CLUSTEREYE-MIB", "clusterEyeAlias", f"{ROOT}.1.1", "node", "current")
        self.assertProblem(self.check(registry(), self.defs + [dup]), f"OID {ROOT}.1.1 is defined twice")

    def test_production_module_imports_experimental_module(self):
        doc = registry()
        doc["allocations"].append({
            "oid": f"{ROOT}.200.1", "name": "cnwExpTrialMIB", "parent": f"{ROOT}.200",
            "product": "shared", "module": "CNW-TRIAL-MIB", "type": "module-identity",
            "status": "experimental", "allocation_date": "2026-12-02",
            "introduced_version": "0.2.0", "description": "Test."})
        modules = dict(self.modules)
        elchi = modules["ELCHI-MIB"]
        modules["ELCHI-MIB"] = cnw_mib.MibFile(elchi.path, elchi.module, elchi.imports + ["CNW-TRIAL-MIB"])
        problems = cnw_mib.consistency_problems(doc, modules, self.defs)
        self.assertProblem(problems, "ELCHI-MIB: production module imports experimental module CNW-TRIAL-MIB")


class Resolution(unittest.TestCase):
    def test_numeric_and_symbolic_resolution(self):
        self.assertEqual(cnw_mib.resolve_problems(registry(), [MIB_DIR, BASE_DIR]), [])

    def test_wrong_numeric_oid_detected(self):
        doc = registry()
        entry(doc, "elchiIdentities")["oid"] = f"{ROOT}.1.4"
        problems = cnw_mib.resolve_problems(doc, [MIB_DIR, BASE_DIR])
        self.assertTrue(any("ELCHI-MIB::elchiIdentities: resolves to .1.3.6.1.4.1.67885.1.3" in p for p in problems), problems)
        self.assertTrue(any(f"{ROOT}.1.4: resolves to" in p for p in problems), problems)

    def test_unknown_symbol_detected(self):
        doc = registry()
        entry(doc, "elchiIdentities")["name"] = "elchiNoSuchName"
        problems = cnw_mib.resolve_problems(doc, [MIB_DIR, BASE_DIR])
        self.assertTrue(any("ELCHI-MIB::elchiNoSuchName: resolves to nothing" in p for p in problems), problems)

    def test_net_snmp_parse_warning_detected(self):
        with TempMibDir(copy_repo=True) as d:
            text = (MIB_DIR / "ELCHI-MIB.mib").read_text()
            d.write("ELCHI-MIB", text.replace("FROM CLOUDNATIVEWORKS-MIB", "FROM CLOUDNATIVEWORKS-MISSING-MIB"))
            problems = cnw_mib.resolve_problems(registry(), d.search_dirs)
        self.assertTrue(any("snmptranslate:" in p for p in problems), problems)

    def test_snmptranslate_tree(self):
        exe = cnw_mib.find_tool("snmptranslate")
        with tempfile.TemporaryDirectory() as tmp:
            out = subprocess.run(
                [exe, "-M", f"{MIB_DIR}:{BASE_DIR}", "-m", "ALL", "-Tp", ROOT],
                capture_output=True, text=True, env=cnw_mib._snmp_env(tmp),
            ).stdout
        for name in ("cloudNativeWorks(67885)", "elchi(1)", "certAutoPilot(2)", "clusterEye(3)",
                     "mergePilot(4)", "cnwCommon(100)", "cnwModuleIds(1)", "cnwExperimental(200)"):
            self.assertIn(name, out)


class Diff(unittest.TestCase):
    def test_identical_revision(self):
        mod = real_modules()["ELCHI-MIB"]
        self.assertEqual(cnw_mib.diff(mod.path, mod.path, [MIB_DIR, BASE_DIR]), [])

    def test_removed_node_detected(self):
        with TempMibDir() as d:
            new = d.path / "ELCHI-MIB.mib"
            text = (MIB_DIR / "ELCHI-MIB.mib").read_text()
            new.write_text(text.replace("{ elchiConformance 2 }", "{ elchiConformance 3 }"))
            problems = cnw_mib.diff(MIB_DIR / "ELCHI-MIB.mib", new, [MIB_DIR, BASE_DIR])
        self.assertTrue(any("elchiGroups" in p and "deleted" in p for p in problems), problems)


if __name__ == "__main__":
    unittest.main()
