# SPDX-License-Identifier: Apache-2.0
"""Registry loading, schema and allocation rules (no external tools needed)."""

import unittest

from tests.helpers import ROOT, entry, new_entry, registry, schema

import cnw_registry


def problems(doc, pen=cnw_registry.EXPECTED_PEN):
    return cnw_registry.validate(doc, schema(), pen)


class RealRegistry(unittest.TestCase):
    def test_real_registry_is_valid(self):
        self.assertEqual(problems(registry()), [])

    def test_company_level_allocations(self):
        doc = registry()
        top = {e["oid"]: e["name"] for e in doc["allocations"] if e["parent"] == ROOT}
        self.assertEqual(
            top,
            {
                f"{ROOT}.1": "elchi",
                f"{ROOT}.2": "certAutoPilot",
                f"{ROOT}.3": "clusterEye",
                f"{ROOT}.4": "mergePilot",
                f"{ROOT}.100": "cnwCommon",
                f"{ROOT}.200": "cnwExperimental",
            },
        )


class Loading(unittest.TestCase):
    def test_duplicate_yaml_key_rejected(self):
        with self.assertRaisesRegex(cnw_registry.RegistryError, "duplicate key 'name'"):
            cnw_registry.load_text("allocations:\n  - name: a\n    name: b\n")

    def test_invalid_yaml_rejected(self):
        with self.assertRaisesRegex(cnw_registry.RegistryError, "invalid YAML"):
            cnw_registry.load_text("allocations: [unclosed\n")

    def test_top_level_must_be_mapping(self):
        with self.assertRaisesRegex(cnw_registry.RegistryError, "mapping"):
            cnw_registry.load_text("- a\n- b\n")

    def test_unquoted_dates_stay_strings(self):
        doc = cnw_registry.load_text("d: 2026-12-02\n")
        self.assertEqual(doc["d"], "2026-12-02")

    def test_python_tags_are_not_constructed(self):
        with self.assertRaises(cnw_registry.RegistryError):
            cnw_registry.load_text("x: !!python/object/apply:os.system ['true']\n")


class Schema(unittest.TestCase):
    def assertSchemaError(self, doc, fragment):
        found = problems(doc)
        self.assertTrue(
            any(p.startswith("schema:") and fragment in p for p in found),
            f"expected a schema error containing {fragment!r}, got {found}",
        )

    def test_unknown_status(self):
        doc = registry()
        entry(doc, "elchi")["status"] = "retired"
        self.assertSchemaError(doc, "'retired' is not one of")

    def test_missing_required_field(self):
        doc = registry()
        del entry(doc, "elchi")["allocation_date"]
        self.assertSchemaError(doc, "'allocation_date' is a required property")

    def test_unknown_field(self):
        doc = registry()
        entry(doc, "elchi")["owner"] = "someone"
        self.assertSchemaError(doc, "Additional properties are not allowed")

    def test_unquoted_short_oid_is_a_number(self):
        doc = registry()
        entry(doc, "elchi")["parent"] = 1.3
        self.assertSchemaError(doc, "is not of type 'string'")

    def test_invalid_oid_syntax(self):
        for bad in ("1.3.6.1.4.1.67885.", ".1.3.6", "1.3.6.01", "1..3", "elchi"):
            doc = registry()
            entry(doc, "elchi")["oid"] = bad
            self.assertSchemaError(doc, "does not match")

    def test_invalid_descriptor(self):
        for bad in ("Elchi", "elchi-mib", "elchi_mib", "9elchi"):
            doc = registry()
            entry(doc, "elchi")["name"] = bad
            self.assertSchemaError(doc, "does not match")

    def test_deprecated_requires_date(self):
        doc = registry()
        entry(doc, "elchiIdentities")["status"] = "deprecated"
        self.assertSchemaError(doc, "'deprecation_date' is a required property")

    def test_active_must_not_have_deprecation_data(self):
        doc = registry()
        entry(doc, "elchi")["deprecation_date"] = "2026-12-03"
        self.assertSchemaError(doc, "should not be valid")

    def test_module_required_unless_reserved(self):
        doc = registry()
        entry(doc, "elchiIdentities")["module"] = None
        self.assertSchemaError(doc, "is not of type 'string'")

    def test_reserved_may_omit_module(self):
        doc = registry()
        doc["allocations"].append(
            new_entry(f"{ROOT}.1.1.1", "elchiReservedThing", status="reserved", module=None)
        )
        self.assertEqual(problems(doc), [])

    def test_bad_version(self):
        doc = registry()
        entry(doc, "elchi")["introduced_version"] = "v0.1.0"
        self.assertSchemaError(doc, "does not match")


class Rules(unittest.TestCase):
    def assertProblem(self, doc, fragment, pen=cnw_registry.EXPECTED_PEN):
        found = problems(doc, pen)
        self.assertTrue(
            any(fragment in p for p in found),
            f"expected a problem containing {fragment!r}, got {found}",
        )

    def test_duplicate_oid(self):
        doc = registry()
        doc["allocations"].append(new_entry(f"{ROOT}.1.1", "elchiObjectsAgain", type="branch"))
        self.assertProblem(doc, f"duplicate OID {ROOT}.1.1")

    def test_duplicate_name(self):
        doc = registry()
        doc["allocations"].append(new_entry(f"{ROOT}.1.1.1", "elchiObjects"))
        self.assertProblem(doc, "duplicate name elchiObjects")

    def test_allocation_outside_pen(self):
        doc = registry()
        doc["allocations"].append(new_entry("1.3.6.1.4.1.9.1", "foreignThing"))
        self.assertProblem(doc, "outside the enterprise root")

    def test_wrong_enterprise_pen(self):
        doc = registry()
        doc["enterprise"]["pen"] = 9
        self.assertProblem(doc, "enterprise.pen is 9, expected 67885")

    def test_wrong_root_oid(self):
        doc = registry()
        doc["enterprise"]["root_oid"] = "1.3.6.1.4.1.9"
        self.assertProblem(doc, "enterprise.root_oid")

    def test_subidentifier_too_large(self):
        doc = registry()
        doc["allocations"].append(new_entry(f"{ROOT}.1.1.4294967296", "elchiHuge"))
        self.assertProblem(doc, "sub-identifier larger than")

    def test_parent_field_must_match_oid(self):
        doc = registry()
        entry(doc, "elchiObjects")["parent"] = f"{ROOT}.2"
        self.assertProblem(doc, f"parent is {ROOT}.2, expected {ROOT}.1")

    def test_parent_must_be_registered(self):
        doc = registry()
        doc["allocations"].append(new_entry(f"{ROOT}.1.1.7.1", "elchiOrphan"))
        self.assertProblem(doc, f"parent {ROOT}.1.1.7 is not registered")

    def test_single_root(self):
        doc = registry()
        entry(doc, "elchi")["type"] = "root"
        self.assertProblem(doc, "type 'root' is only valid")

    def test_product_must_be_top_level(self):
        doc = registry()
        entry(doc, "elchiObjects")["type"] = "product"
        self.assertProblem(doc, "must sit directly below")

    def test_product_ownership(self):
        doc = registry()
        entry(doc, "elchiObjects")["product"] = "clusterEye"
        self.assertProblem(doc, "lies in the elchi branch but product is 'clusterEye'")

    def test_unknown_product(self):
        doc = registry()
        entry(doc, "cnwTcMIB")["product"] = "unknownProduct"
        self.assertProblem(doc, "unknown product 'unknownProduct'")

    def test_module_identity_placement(self):
        doc = registry()
        doc["allocations"].append(
            new_entry(f"{ROOT}.1.1.1", "elchiExtraMIB", type="module-identity")
        )
        self.assertProblem(doc, "MODULE-IDENTITY must be registered below")

    def test_notification_parent_must_end_in_zero(self):
        doc = registry()
        doc["allocations"].append(new_entry(f"{ROOT}.1.1.1", "elchiSomething", type="notification"))
        self.assertProblem(doc, "notification's parent must end in sub-identifier 0")

    def test_experimental_status_outside_experimental_branch(self):
        doc = registry()
        doc["allocations"].append(new_entry(f"{ROOT}.1.1.1", "elchiTrial", status="experimental"))
        self.assertProblem(doc, "status 'experimental' is only allowed below")

    def test_production_status_inside_experimental_branch(self):
        doc = registry()
        doc["allocations"].append(
            new_entry(f"{ROOT}.200.1", "cnwExpThing", product="shared", module="CNW-EXP-MIB", type="branch")
        )
        self.assertProblem(doc, "below cnwExperimental must have status")

    def test_module_mixing_production_and_experimental(self):
        doc = registry()
        doc["allocations"].append(
            new_entry(f"{ROOT}.200.1", "cnwExpThing", product="shared", type="branch",
                      status="experimental")
        )
        self.assertProblem(doc, "module ELCHI-MIB mixes production and experimental")

    def test_experimental_module_is_valid(self):
        doc = registry()
        doc["allocations"] += [
            new_entry(f"{ROOT}.200.1", "cnwExpTrialMIB", product="shared", module="CNW-TRIAL-MIB",
                      type="module-identity", status="experimental"),
            new_entry(f"{ROOT}.200.1.1", "cnwExpTrialValue", product="shared",
                      module="CNW-TRIAL-MIB", status="experimental"),
        ]
        self.assertEqual(problems(doc), [])

    def test_live_child_under_retired_parent(self):
        doc = registry()
        e = entry(doc, "elchiIdentities")
        e.update(status="deprecated", deprecation_date="2026-12-03")
        doc["allocations"].append(new_entry(f"{ROOT}.1.3.1", "elchiNewIdentity", type="identity"))
        self.assertProblem(doc, "cannot be active below a deprecated parent")

    def test_obsolete_parent_with_live_children(self):
        doc = registry()
        entry(doc, "elchiConformance").update(status="obsolete", deprecation_date="2026-12-03")
        self.assertProblem(doc, "is obsolete but has children that are not")

    def test_replacement_must_exist(self):
        doc = registry()
        entry(doc, "elchiIdentities").update(
            status="deprecated", deprecation_date="2026-12-03", replacement_oid=f"{ROOT}.1.9"
        )
        self.assertProblem(doc, f"replacement_oid {ROOT}.1.9 is not registered")

    def test_replacement_must_not_be_retired(self):
        doc = registry()
        entry(doc, "elchiGroups").update(status="obsolete", deprecation_date="2026-12-03")
        entry(doc, "elchiIdentities").update(
            status="deprecated", deprecation_date="2026-12-03", replacement_oid=f"{ROOT}.1.2.2"
        )
        self.assertProblem(doc, "is itself obsolete")

    def test_deprecation_before_allocation(self):
        doc = registry()
        entry(doc, "elchiIdentities").update(status="deprecated", deprecation_date="2026-01-01")
        self.assertProblem(doc, "deprecation_date is before allocation_date")

    def test_impossible_date(self):
        doc = registry()
        entry(doc, "elchi")["allocation_date"] = "2026-02-30"
        self.assertProblem(doc, "is not a valid date")


class OidHelpers(unittest.TestCase):
    def test_syntax(self):
        self.assertIsNone(cnw_registry.oid_syntax_error(ROOT))
        self.assertIsNotNone(cnw_registry.oid_syntax_error("1.40"))
        self.assertIsNotNone(cnw_registry.oid_syntax_error("3.1"))
        self.assertIsNotNone(cnw_registry.oid_syntax_error(".".join(["1"] * 129)))

    def test_within(self):
        self.assertTrue(cnw_registry.is_within(f"{ROOT}.1", ROOT))
        self.assertFalse(cnw_registry.is_within("1.3.6.1.4.1.678851", ROOT))
        self.assertFalse(cnw_registry.is_below(ROOT, ROOT))


if __name__ == "__main__":
    unittest.main()
