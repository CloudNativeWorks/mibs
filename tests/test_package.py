# SPDX-License-Identifier: Apache-2.0
"""Release artifacts: contents, checksums and reproducibility."""

import os
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

from tests.helpers import REPO

import cnw_package

VERSION = "0.1.0"


class Package(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.dist = self.tmp / "dist"
        with mock.patch.dict(os.environ, {"SOURCE_DATE_EPOCH": "1764633600"}):
            self.written = cnw_package.build(REPO, VERSION, self.dist)

    def tearDown(self):
        self._tmp.cleanup()

    def verify(self):
        out = self.tmp / "extract"
        out.mkdir(exist_ok=True)
        return cnw_package.verify(REPO, VERSION, self.dist, out)

    def test_artifacts(self):
        names = sorted(p.name for p in self.dist.iterdir())
        mibs = sorted(p.name for p in (REPO / "mibs").glob("*.mib"))
        self.assertEqual(
            names,
            sorted(
                mibs
                + [
                    "SHA256SUMS",
                    f"cloudnativeworks-mibs-{VERSION}.tar.gz",
                    f"cloudnativeworks-mibs-{VERSION}.zip",
                    "oid-registry.yaml",
                ]
            ),
        )
        self.assertEqual(self.verify(), [])

    def test_archive_layout(self):
        with zipfile.ZipFile(self.dist / f"cloudnativeworks-mibs-{VERSION}.zip") as zf:
            names = zf.namelist()
        prefix = f"cloudnativeworks-mibs-{VERSION}/"
        self.assertTrue(all(n.startswith(prefix) for n in names))
        self.assertIn(prefix + "mibs/CLOUDNATIVEWORKS-MIB.mib", names)
        self.assertIn(prefix + "registry/oid-registry.yaml", names)
        self.assertIn(prefix + "LICENSE", names)
        self.assertIn(prefix + "NOTICE", names)

    def test_reproducible(self):
        first = {p.name: p.read_bytes() for p in self.dist.iterdir()}
        with mock.patch.dict(os.environ, {"SOURCE_DATE_EPOCH": "1764633600"}):
            cnw_package.build(REPO, VERSION, self.dist)
        second = {p.name: p.read_bytes() for p in self.dist.iterdir()}
        self.assertEqual(first, second)

    def test_tampered_file_detected(self):
        (self.dist / "ELCHI-MIB.mib").write_text("tampered")
        problems = self.verify()
        self.assertIn("ELCHI-MIB.mib: SHA-256 does not match SHA256SUMS", problems)
        self.assertIn("ELCHI-MIB.mib: differs from the repository", problems)

    def test_unlisted_and_missing_files_detected(self):
        (self.dist / "extra.txt").write_text("x")
        (self.dist / "oid-registry.yaml").unlink()
        problems = self.verify()
        self.assertIn("extra.txt: not listed in SHA256SUMS", problems)
        self.assertIn("oid-registry.yaml: listed in SHA256SUMS but missing", problems)

    def test_archive_with_unexpected_member_detected(self):
        path = self.dist / f"cloudnativeworks-mibs-{VERSION}.zip"
        with zipfile.ZipFile(path, "a") as zf:
            zf.writestr("../evil.txt", "x")
        cnw_package.write_checksums(self.dist)
        problems = self.verify()
        self.assertIn(f"cloudnativeworks-mibs-{VERSION}.zip: unexpected member ../evil.txt", problems)
        self.assertIn(f"cloudnativeworks-mibs-{VERSION}.zip: unsafe member path ../evil.txt", problems)

    def test_missing_checksums(self):
        (self.dist / "SHA256SUMS").unlink()
        self.assertEqual(self.verify(), ["SHA256SUMS is missing"])

    def test_invalid_version(self):
        for bad in ("v0.1.0", "0.1", "01.0.0", "latest"):
            with self.assertRaises(cnw_package.PackageError):
                cnw_package.build(REPO, bad, self.tmp / "bad")


class ReleaseNotes(unittest.TestCase):
    def run_notes(self, version):
        return subprocess.run(
            [sys.executable, str(REPO / "scripts" / "mibctl.py"), "release-notes", "--version", version],
            capture_output=True, text=True,
        )

    def test_unreleased_version_has_no_notes(self):
        proc = self.run_notes("99.0.0")
        self.assertEqual(proc.returncode, 1)
        self.assertIn("no section for 99.0.0", proc.stderr)


if __name__ == "__main__":
    unittest.main()
