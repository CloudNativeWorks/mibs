# SPDX-License-Identifier: Apache-2.0
"""Shared helpers for the test suite."""

from __future__ import annotations

import copy
import sys
import tempfile
import textwrap
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "scripts"))

import cnw_mib  # noqa: E402
import cnw_registry  # noqa: E402

MIB_DIR = REPO / "mibs"
REGISTRY = REPO / "registry" / "oid-registry.yaml"
SCHEMA = REPO / "registry" / "schema.json"
BASE_DIR = REPO / ".cache" / "base-mibs"
ROOT = "1.3.6.1.4.1.67885"

_registry_cache = None
_schema_cache = None


def registry() -> dict:
    """A fresh deep copy of the real registry."""
    global _registry_cache
    if _registry_cache is None:
        _registry_cache = cnw_registry.load_file(REGISTRY)
    return copy.deepcopy(_registry_cache)


def schema() -> dict:
    global _schema_cache
    if _schema_cache is None:
        _schema_cache = cnw_registry.load_schema(SCHEMA)
    return _schema_cache


def entry(doc: dict, name: str) -> dict:
    return next(e for e in doc["allocations"] if e["name"] == name)


def new_entry(oid: str, name: str, **overrides) -> dict:
    """A valid allocation in the Elchi branch unless overridden."""
    e = {
        "oid": oid,
        "name": name,
        "parent": oid.rsplit(".", 1)[0],
        "product": "elchi",
        "module": "ELCHI-MIB",
        "type": "object",
        "status": "active",
        "allocation_date": "2026-12-02",
        "introduced_version": "0.2.0",
        "description": "Test allocation.",
    }
    e.update(overrides)
    return e


def require_tools() -> None:
    """Fail (not skip) when the external tools or base modules are missing."""
    missing = []
    for tool in ("smilint", "smidump", "smidiff", "snmptranslate"):
        try:
            cnw_mib.find_tool(tool)
        except cnw_mib.ToolError as exc:
            missing.append(str(exc))
    if not (BASE_DIR / "SNMPv2-SMI").is_file():
        missing.append("base modules missing; run 'make setup'")
    if missing:
        raise RuntimeError("test prerequisites missing: " + "; ".join(missing))


class TempMibDir:
    """A temporary directory holding MIB modules written from strings."""

    def __init__(self, modules: dict[str, str] | None = None, copy_repo: bool = False):
        self._tmp = tempfile.TemporaryDirectory()
        self.path = Path(self._tmp.name)
        if copy_repo:
            for p in MIB_DIR.glob("*.mib"):
                (self.path / p.name).write_bytes(p.read_bytes())
        for name, text in (modules or {}).items():
            self.write(name, text)

    def write(self, module: str, text: str) -> Path:
        path = self.path / f"{module}.mib"
        path.write_text(textwrap.dedent(text).lstrip())
        return path

    @property
    def search_dirs(self) -> list[Path]:
        return [self.path, BASE_DIR]

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self._tmp.cleanup()


MINIMAL_IDENTITY = """
    MODULE-IDENTITY
        LAST-UPDATED "202612020000Z"
        ORGANIZATION "Test"
        CONTACT-INFO "Test"
        DESCRIPTION  "Test module."
        REVISION     "202612020000Z"
        DESCRIPTION  "Initial version."
"""


def module_text(module: str, identity: str, oid_value: str, imports: str, body: str = "") -> str:
    """Build a small SMIv2 module. `oid_value` is the MODULE-IDENTITY value."""
    return (
        f"{module} DEFINITIONS ::= BEGIN\n"
        f"IMPORTS\n{imports};\n\n"
        f"{identity}{textwrap.dedent(MINIMAL_IDENTITY)}    ::= {oid_value}\n\n"
        f"{textwrap.dedent(body)}\nEND\n"
    )
