#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Validation, packaging and release checks for the CloudNativeWorks MIBs.

Run `python3 scripts/mibctl.py --help`, or use the Makefile targets.
Exit status: 0 = all checks passed, 1 = a check failed, 2 = setup problem.
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import cnw_mib  # noqa: E402
import cnw_package  # noqa: E402
import cnw_registry  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
MIB_DIR = REPO / "mibs"
REGISTRY = REPO / "registry" / "oid-registry.yaml"
SCHEMA = REPO / "registry" / "schema.json"
BASE_MANIFEST = REPO / "scripts" / "base-mibs.txt"
BASE_DIR = REPO / ".cache" / "base-mibs"
RELEASE_TAG_RE = re.compile(r"^v(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$")


class Failed(Exception):
    pass


def report(check: str, problems: list[str], ok_detail: str = "") -> bool:
    if problems:
        print(f"[FAIL] {check}")
        for p in problems:
            print(f"       - {p}")
        return False
    print(f"[ ok ] {check}" + (f": {ok_detail}" if ok_detail else ""))
    return True


def search_dirs(mib_dir: Path = MIB_DIR) -> list[Path]:
    return [mib_dir, BASE_DIR]


def require_base_mibs() -> None:
    problems = cnw_mib.check_base_mibs(BASE_MANIFEST, BASE_DIR)
    if problems:
        raise cnw_mib.ToolError("; ".join(problems))


# --------------------------------------------------------------------------
# Individual checks. Each returns True on success.
# --------------------------------------------------------------------------


def check_registry(path: Path = REGISTRY) -> bool:
    doc, problems = load_valid_registry(path)
    detail = f"{len(doc['allocations'])} allocations" if doc else ""
    return report("registry", problems, detail)


def check_lint(mib_dir: Path = MIB_DIR) -> bool:
    require_base_mibs()
    modules, problems = cnw_mib.discover(mib_dir)
    for mod in modules.values():
        problems += cnw_mib.lint(mod, search_dirs(mib_dir))
        problems += cnw_mib.policy_problems(mod, search_dirs(mib_dir))
    return report("mib lint (smilint)", problems, f"{len(modules)} modules")


def check_deps(mib_dir: Path = MIB_DIR) -> bool:
    modules, problems = cnw_mib.discover(mib_dir)
    problems += cnw_mib.dependency_problems(modules, [BASE_DIR])
    return report("mib dependencies", problems, "imports resolve, no cycles")


def load_valid_registry(path: Path):
    """Load the registry; return (doc, problems). doc is None if unusable."""
    try:
        doc = cnw_registry.load_file(path)
    except cnw_registry.RegistryError as exc:
        return None, [str(exc)]
    problems = cnw_registry.validate(doc, cnw_registry.load_schema(SCHEMA))
    return (None if problems else doc), problems


def check_consistency(mib_dir: Path = MIB_DIR, registry_path: Path = REGISTRY) -> bool:
    require_base_mibs()
    registry, problems = load_valid_registry(registry_path)
    if registry is None:
        return report("registry/MIB consistency", ["registry is invalid; see the registry check"])
    modules, problems = cnw_mib.discover(mib_dir)
    defs = []
    for mod in modules.values():
        defs += cnw_mib.definitions(mod, search_dirs(mib_dir))
    problems += cnw_mib.consistency_problems(registry, modules, defs)
    return report("registry/MIB consistency", problems, f"{len(defs)} MIB definitions")


def check_resolve(mib_dir: Path = MIB_DIR, registry_path: Path = REGISTRY) -> bool:
    require_base_mibs()
    registry, problems = load_valid_registry(registry_path)
    if registry is None:
        return report("net-snmp resolution", ["registry is invalid; see the registry check"])
    problems = cnw_mib.resolve_problems(registry, search_dirs(mib_dir))
    count = sum(1 for e in registry["allocations"] if e["status"] != "reserved")
    return report("net-snmp resolution", problems, f"{count} OIDs, both directions")


def _git(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(REPO), *args], capture_output=True, text=True)


def release_tags() -> list[str]:
    proc = _git("tag", "--list", "v*")
    return sorted(t for t in proc.stdout.split() if RELEASE_TAG_RE.match(t))


def check_compat(refs: list[str], all_tags: bool) -> bool:
    if _git("rev-parse", "--git-dir").returncode != 0:
        print("[skip] compatibility: not a git repository")
        return True
    refs = list(dict.fromkeys((release_tags() if all_tags else []) + refs))
    if not refs:
        print("[ ok ] compatibility: no released baseline yet (no v* tags)")
        return True

    current = cnw_registry.load_file(REGISTRY)
    errors, warnings, compared = [], [], []
    for ref in refs:
        if _git("rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}").returncode != 0:
            errors.append(f"{ref}: not a commit in this repository")
            continue
        shown = _git("show", f"{ref}:registry/oid-registry.yaml")
        if shown.returncode != 0:
            print(f"[skip] compatibility: {ref} has no registry")
            continue
        try:
            baseline = cnw_registry.load_text(shown.stdout, f"{ref}:registry/oid-registry.yaml")
        except cnw_registry.RegistryError as exc:
            errors.append(str(exc))
            continue
        e, w = cnw_registry.compat_problems(baseline, current, ref)
        errors += e
        warnings += w
        errors += mib_diff_problems(ref)
        compared.append(ref)

    for w in dict.fromkeys(warnings):
        print(f"[warn] {w}")
    return report(
        "compatibility", list(dict.fromkeys(errors)), "against " + ", ".join(compared)
    )


def mib_diff_problems(ref: str) -> list[str]:
    """Released modules must still exist, and smidiff must find no errors."""
    listed = _git("ls-tree", "--name-only", f"{ref}:mibs")
    if listed.returncode != 0:
        return []
    problems = []
    require_base_mibs()
    with tempfile.TemporaryDirectory() as tmp:
        old_dir = Path(tmp)
        for name in listed.stdout.split():
            if not name.endswith(cnw_mib.MIB_SUFFIX):
                continue
            new_path = MIB_DIR / name
            if not new_path.is_file():
                problems.append(f"{name}: module released in {ref} was removed")
                continue
            data = _git("show", f"{ref}:mibs/{name}").stdout
            old_path = old_dir / name
            old_path.write_text(data)
            for line in cnw_mib.diff(old_path, new_path, search_dirs()):
                problems.append(f"{name} vs {ref}: {line.replace(str(old_dir) + '/', '')}")
    return problems


def check_tools() -> bool:
    problems = []
    for tool in ("smilint", "smidump", "smidiff", "snmptranslate"):
        try:
            print(f"       {tool}: {cnw_mib.tool_version(tool)} ({cnw_mib.find_tool(tool)})")
        except cnw_mib.ToolError as exc:
            problems.append(str(exc))
    problems += cnw_mib.check_base_mibs(BASE_MANIFEST, BASE_DIR)
    return report("tools", problems, "all present")


# --------------------------------------------------------------------------
# Commands
# --------------------------------------------------------------------------


def cmd_validate(args) -> bool:
    results = [
        check_registry(),
        check_lint(),
        check_deps(),
        check_consistency(),
        check_resolve(),
        check_compat(args.ref, all_tags=True),
    ]
    return all(results)


def cmd_package(args) -> bool:
    written = cnw_package.build(REPO, args.version, Path(args.out))
    for p in written:
        print(f"       {p.relative_to(REPO) if p.is_relative_to(REPO) else p}")
    return report("package", [], f"{len(written)} files in {args.out}")


def cmd_verify_package(args) -> bool:
    with tempfile.TemporaryDirectory() as tmp:
        problems = cnw_package.verify(REPO, args.version, Path(args.dist), Path(tmp))
        ok = report("package contents and checksums", problems)
        root = Path(tmp) / f"{cnw_package.DIST_NAME}-{args.version}"
        if not ok or not root.is_dir():
            return False
        # Validate the archived copies, not the working tree.
        ok &= check_registry(root / "registry" / "oid-registry.yaml")
        ok &= check_lint(root / "mibs")
        ok &= check_consistency(root / "mibs", root / "registry" / "oid-registry.yaml")
        ok &= check_resolve(root / "mibs", root / "registry" / "oid-registry.yaml")
        return ok


def cmd_release_notes(args) -> bool:
    """Print the CHANGELOG section of a version; fail if it is missing."""
    text = (REPO / "CHANGELOG.md").read_text()
    m = re.search(
        rf"^## \[{re.escape(args.version)}\][^\n]*\n(.*?)(?=^## \[|\Z)", text, re.M | re.S
    )
    if not m or not m.group(1).strip():
        print(f"CHANGELOG.md has no section for {args.version}", file=sys.stderr)
        return False
    print(m.group(1).strip())
    return True


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="mibctl", description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("doctor", help="show tool versions and check base modules")
    sub.add_parser("fetch-base-mibs", help="download and verify pinned base modules")
    sub.add_parser("registry", help="validate the registry (schema and rules)")
    sub.add_parser("lint", help="run smilint on every module")
    sub.add_parser("deps", help="check imports for missing modules and cycles")
    sub.add_parser("consistency", help="compare the registry with the MIB definitions")
    sub.add_parser("resolve", help="check numeric/symbolic resolution with Net-SNMP")
    p = sub.add_parser("compat", help="check compatibility with released versions")
    p.add_argument("--ref", action="append", default=[], help="extra git ref to compare against")
    p.add_argument("--no-tags", action="store_true", help="do not compare against v* tags")
    p = sub.add_parser("validate", help="run every check")
    p.add_argument("--ref", action="append", default=[], help="extra git ref for the compatibility check")
    p = sub.add_parser("package", help="build release artifacts")
    p.add_argument("--version", required=True)
    p.add_argument("--out", default=str(REPO / "dist"))
    p = sub.add_parser("verify-package", help="verify release artifacts")
    p.add_argument("--version", required=True)
    p.add_argument("--dist", default=str(REPO / "dist"))
    p = sub.add_parser("release-notes", help="print a version's CHANGELOG section")
    p.add_argument("--version", required=True)

    args = parser.parse_args(argv)
    commands = {
        "doctor": lambda a: check_tools(),
        "fetch-base-mibs": lambda a: report(
            "base modules",
            [],
            ", ".join(cnw_mib.fetch_base_mibs(BASE_MANIFEST, BASE_DIR)) or "already present",
        ),
        "registry": lambda a: check_registry(),
        "lint": lambda a: check_lint(),
        "deps": lambda a: check_deps(),
        "consistency": lambda a: check_consistency(),
        "resolve": lambda a: check_resolve(),
        "compat": lambda a: check_compat(a.ref, all_tags=not a.no_tags),
        "validate": cmd_validate,
        "package": cmd_package,
        "verify-package": cmd_verify_package,
        "release-notes": cmd_release_notes,
    }
    try:
        return 0 if commands[args.command](args) else 1
    except (cnw_mib.ToolError, cnw_package.PackageError, cnw_registry.RegistryError) as exc:
        print(f"[FAIL] {args.command}: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
