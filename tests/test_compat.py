# SPDX-License-Identifier: Apache-2.0
"""Backward compatibility against released registries and MIBs."""

import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tests.helpers import REPO, ROOT, entry, new_entry, registry, require_tools

import cnw_registry


def compat(old, new):
    return cnw_registry.compat_problems(old, new, "v0.1.0")


class RegistryCompat(unittest.TestCase):
    def assertError(self, old, new, fragment):
        errors, _ = compat(old, new)
        self.assertTrue(
            any(fragment in e for e in errors), f"expected {fragment!r} in {errors}"
        )

    def test_unchanged(self):
        self.assertEqual(compat(registry(), registry()), ([], []))

    def test_new_allocation_is_compatible(self):
        new = registry()
        new["allocations"].append(new_entry(f"{ROOT}.1.1.1", "elchiNewObject"))
        self.assertEqual(compat(registry(), new), ([], []))

    def test_removed_allocation(self):
        new = registry()
        new["allocations"].remove(entry(new, "elchiIdentities"))
        self.assertError(registry(), new, "released allocation was removed")

    def test_numeric_oid_changed(self):
        new = registry()
        e = entry(new, "elchiIdentities")
        e["oid"] = f"{ROOT}.1.4"
        self.assertError(registry(), new, "its name now points to")

    def test_renamed(self):
        new = registry()
        entry(new, "elchiIdentities")["name"] = "elchiIdents"
        self.assertError(registry(), new, "name changed from 'elchiIdentities'")

    def test_semantic_fields_immutable(self):
        for field, value in (
            ("type", "identity"),
            ("module", "CLUSTEREYE-MIB"),
            ("product", "clusterEye"),
            ("allocation_date", "2026-12-03"),
            ("introduced_version", "0.2.0"),
        ):
            new = registry()
            entry(new, "elchiIdentities")[field] = value
            self.assertError(registry(), new, f"{field} changed")

    def test_retired_oid_reused(self):
        old = registry()
        entry(old, "elchiIdentities").update(status="obsolete", deprecation_date="2026-12-03")
        new = registry()
        e = entry(new, "elchiIdentities")
        e.update(name="elchiReused", description="Something else.")
        errors, _ = compat(old, new)
        self.assertTrue(any("status change obsolete -> active" in x for x in errors), errors)
        self.assertTrue(any("name changed" in x for x in errors), errors)

    def test_allowed_status_transitions(self):
        for old_status, new_status in (
            ("active", "deprecated"),
            ("active", "obsolete"),
            ("deprecated", "obsolete"),
            ("reserved", "active"),
            ("experimental", "obsolete"),
        ):
            old, new = registry(), registry()
            entry(old, "elchiIdentities")["status"] = old_status
            entry(new, "elchiIdentities")["status"] = new_status
            errors, _ = compat(old, new)
            self.assertFalse(any("status change" in x for x in errors), (old_status, new_status))

    def test_forbidden_status_transitions(self):
        for old_status, new_status in (
            ("deprecated", "active"),
            ("obsolete", "deprecated"),
            ("experimental", "active"),
            ("active", "reserved"),
            ("active", "experimental"),
        ):
            old, new = registry(), registry()
            entry(old, "elchiIdentities")["status"] = old_status
            entry(new, "elchiIdentities")["status"] = new_status
            self.assertError(old, new, f"status change {old_status} -> {new_status}")

    def test_deprecation_date_immutable(self):
        old, new = registry(), registry()
        entry(old, "elchiIdentities").update(status="deprecated", deprecation_date="2026-12-03")
        entry(new, "elchiIdentities").update(status="deprecated", deprecation_date="2026-12-04")
        self.assertError(old, new, "deprecation_date changed")

    def test_description_change_is_a_warning(self):
        new = registry()
        entry(new, "elchiIdentities")["description"] = "Reworded."
        errors, warnings = compat(registry(), new)
        self.assertEqual(errors, [])
        self.assertTrue(any("description changed" in w for w in warnings))


class GitHistoryCompat(unittest.TestCase):
    """End to end: tag a release in a scratch repository, then break it."""

    @classmethod
    def setUpClass(cls):
        require_tools()
        if not shutil.which("git"):
            raise RuntimeError("git is required for this test")

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self._tmp.name) / "repo"
        shutil.copytree(
            REPO,
            self.repo,
            ignore=shutil.ignore_patterns(".git", ".venv", "dist", "__pycache__"),
        )
        env = dict(os.environ, GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_SYSTEM=os.devnull)
        self.env = env
        for args in (
            ["init", "-q", "-b", "main"],
            ["add", "-A"],
            ["-c", "user.name=Test", "-c", "user.email=test@example.invalid",
             "commit", "-q", "-m", "release"],
            ["tag", "v0.1.0"],
        ):
            subprocess.run(["git", *args], cwd=self.repo, check=True, env=env)

    def tearDown(self):
        self._tmp.cleanup()

    def mibctl(self, *args):
        return subprocess.run(
            [sys.executable, str(self.repo / "scripts" / "mibctl.py"), *args],
            capture_output=True, text=True, env=self.env,
        )

    def edit(self, rel, old, new):
        path = self.repo / rel
        text = path.read_text()
        self.assertIn(old, text)
        path.write_text(text.replace(old, new, 1))

    def test_clean_tree_is_compatible(self):
        proc = self.mibctl("compat")
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("against v0.1.0", proc.stdout)

    def test_deleting_released_allocation_fails(self):
        reg = self.repo / "registry" / "oid-registry.yaml"
        lines = reg.read_text().split("\n\n")
        kept = [b for b in lines if "name: elchiIdentities\n" not in b]
        self.assertEqual(len(kept), len(lines) - 1)
        reg.write_text("\n\n".join(kept))
        proc = self.mibctl("compat")
        self.assertEqual(proc.returncode, 1, proc.stdout)
        self.assertIn("released allocation was removed", proc.stdout)

    def test_renumbering_in_mib_fails_smidiff(self):
        self.edit("mibs/ELCHI-MIB.mib", "{ elchi 3 }", "{ elchi 4 }")
        proc = self.mibctl("compat")
        self.assertEqual(proc.returncode, 1, proc.stdout)
        self.assertIn("ELCHI-MIB.mib vs v0.1.0", proc.stdout)
        self.assertIn("elchiIdentities", proc.stdout)

    def test_removing_released_module_fails(self):
        (self.repo / "mibs" / "MERGEPILOT-MIB.mib").unlink()
        proc = self.mibctl("compat")
        self.assertEqual(proc.returncode, 1, proc.stdout)
        self.assertIn("MERGEPILOT-MIB.mib: module released in v0.1.0 was removed", proc.stdout)

    def test_unknown_ref_fails(self):
        proc = self.mibctl("compat", "--ref", "does-not-exist")
        self.assertEqual(proc.returncode, 1, proc.stdout)
        self.assertIn("not a commit", proc.stdout)


if __name__ == "__main__":
    unittest.main()
