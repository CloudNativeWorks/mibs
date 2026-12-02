# SPDX-License-Identifier: Apache-2.0
"""MIB module checks built on libsmi (smilint, smidump, smidiff) and Net-SNMP
(snmptranslate).

Third-party base modules (SNMPv2-SMI, SNMPv2-TC, SNMPv2-CONF, ...) are not
stored in this repository. `fetch_base_mibs` downloads the versions pinned in
scripts/base-mibs.txt, verifies their SHA-256 and caches them, so every
platform validates against the same files.
"""

from __future__ import annotations

import hashlib
import os
import re
import shutil
import subprocess
import tempfile
import urllib.request
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path

from cnw_registry import EXPERIMENTAL_ARC, is_below

MIB_SUFFIX = ".mib"

# Severity levels reported by libsmi tools: 0-3 are errors, 4-6 warnings.
SMILINT_LEVEL = 6
SMIDIFF_ERROR_LEVEL = 3

# Expected libsmi element kinds for each registry allocation type.
KINDS_FOR_TYPE = {
    "root": {"module-identity"},
    "product": {"node", "object-identity"},
    "branch": {"node", "object-identity"},
    "module-identity": {"module-identity"},
    "identity": {"object-identity"},
    "object": {"scalar", "table", "row", "column"},
    "notification": {"notification"},
    "group": {"group"},
    "compliance": {"compliance"},
    "capabilities": {"capabilities"},
}

STATUS_FOR_SMI = {
    "active": "current",
    "experimental": "current",
    "deprecated": "deprecated",
    "obsolete": "obsolete",
}


class ToolError(Exception):
    """A required external tool is missing or failed unexpectedly."""


# --------------------------------------------------------------------------
# Tools
# --------------------------------------------------------------------------

# Homebrew installs Net-SNMP keg-only; prefer it over the old macOS copy.
_EXTRA_BIN_DIRS = ("/opt/homebrew/opt/net-snmp/bin", "/usr/local/opt/net-snmp/bin")


def find_tool(name: str) -> str:
    override = os.environ.get(name.upper())
    if override:
        return override
    if name == "snmptranslate":
        for d in _EXTRA_BIN_DIRS:
            candidate = Path(d) / name
            if candidate.is_file():
                return str(candidate)
    path = shutil.which(name)
    if not path:
        raise ToolError(
            f"{name} not found. Install it first (see README: 'Requirements'), "
            f"or set {name.upper()} to its path."
        )
    return path


def tool_version(name: str) -> str:
    exe = find_tool(name)
    proc = subprocess.run([exe, "-V"], capture_output=True, text=True)
    out = (proc.stdout + proc.stderr).strip().splitlines()
    return out[0] if out else "unknown"


def _run(args, env=None, cwd=None) -> subprocess.CompletedProcess:
    return subprocess.run(args, capture_output=True, text=True, env=env, cwd=cwd)


# --------------------------------------------------------------------------
# Base modules
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class BaseMib:
    module: str
    url: str
    sha256: str


def read_base_manifest(path: Path) -> list[BaseMib]:
    entries = []
    for lineno, line in enumerate(path.read_text().splitlines(), 1):
        line = line.split("#", 1)[0].strip()
        if not line:
            continue
        parts = line.split()
        if len(parts) != 3:
            raise ToolError(f"{path}:{lineno}: expected '<module> <sha256> <url>'")
        module, digest, url = parts
        entries.append(BaseMib(module, url, digest.lower()))
    return entries


def fetch_base_mibs(manifest: Path, dest: Path) -> list[str]:
    """Download missing or modified base modules; return what was fetched."""
    dest.mkdir(parents=True, exist_ok=True)
    fetched = []
    for mib in read_base_manifest(manifest):
        target = dest / mib.module
        if target.is_file() and _sha256(target.read_bytes()) == mib.sha256:
            continue
        if not mib.url.startswith("https://"):
            raise ToolError(f"{mib.module}: refusing non-HTTPS URL {mib.url}")
        try:
            with urllib.request.urlopen(mib.url, timeout=60) as resp:
                data = resp.read()
        except OSError as exc:
            raise ToolError(f"{mib.module}: download failed: {exc}") from None
        digest = _sha256(data)
        if digest != mib.sha256:
            raise ToolError(
                f"{mib.module}: SHA-256 mismatch (expected {mib.sha256}, got {digest})"
            )
        tmp = target.with_suffix(".tmp")
        tmp.write_bytes(data)
        tmp.replace(target)
        fetched.append(mib.module)
    return fetched


def check_base_mibs(manifest: Path, dest: Path) -> list[str]:
    problems = []
    for mib in read_base_manifest(manifest):
        target = dest / mib.module
        if not target.is_file():
            problems.append(f"base module {mib.module} missing; run 'make setup'")
        elif _sha256(target.read_bytes()) != mib.sha256:
            problems.append(f"base module {mib.module} does not match its pinned SHA-256")
    return problems


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


# --------------------------------------------------------------------------
# Module discovery and imports
# --------------------------------------------------------------------------

_DEFINITIONS_RE = re.compile(r"^\s*([A-Z][A-Za-z0-9-]*)\s+DEFINITIONS\s*::=\s*BEGIN", re.M)
_IMPORTS_RE = re.compile(r"\bIMPORTS\b(.*?);", re.S)
_FROM_RE = re.compile(r"\bFROM\s+([A-Z][A-Za-z0-9-]*)")


@dataclass
class MibFile:
    path: Path
    module: str
    imports: list[str]


def strip_comments(text: str) -> str:
    """Remove ASN.1 comments ('--' to the next '--' or end of line).

    Quoted strings are kept intact, so '--' inside a DESCRIPTION is not
    treated as a comment.
    """
    out = []
    for line in text.splitlines():
        result, i, in_string, in_comment = [], 0, False, False
        while i < len(line):
            if in_comment:
                if line.startswith("--", i):
                    in_comment = False
                    i += 2
                    continue
                i += 1
                continue
            ch = line[i]
            if ch == '"':
                in_string = not in_string
            elif not in_string and line.startswith("--", i):
                in_comment = True
                i += 2
                continue
            result.append(ch)
            i += 1
        out.append("".join(result))
    return "\n".join(out)


def parse_mib_file(path: Path) -> tuple[MibFile | None, list[str]]:
    problems = []
    raw = path.read_bytes()
    try:
        text = raw.decode("ascii")
    except UnicodeDecodeError as exc:
        return None, [f"{path.name}: contains non-ASCII bytes (offset {exc.start})"]
    if "\t" in text:
        problems.append(f"{path.name}: contains tab characters; use spaces")
    code = strip_comments(text)
    names = _DEFINITIONS_RE.findall(code)
    if len(names) != 1:
        return None, problems + [f"{path.name}: expected exactly one module definition"]
    module = names[0]
    if path.stem != module:
        problems.append(f"{path.name}: file name must be {module}{MIB_SUFFIX}")
    imports = []
    m = _IMPORTS_RE.search(code)
    if m:
        imports = list(dict.fromkeys(_FROM_RE.findall(m.group(1))))
    return MibFile(path, module, imports), problems


def discover(mib_dir: Path) -> tuple[dict[str, MibFile], list[str]]:
    modules: dict[str, MibFile] = {}
    problems = []
    for path in sorted(mib_dir.iterdir()):
        if path.name.startswith(".") or not path.is_file():
            continue
        if path.suffix != MIB_SUFFIX:
            problems.append(f"{path.name}: unexpected file in {mib_dir.name}/")
            continue
        mib, errs = parse_mib_file(path)
        problems += errs
        if mib is None:
            continue
        if mib.module in modules:
            problems.append(
                f"module {mib.module} defined in both {modules[mib.module].path.name} "
                f"and {path.name}"
            )
            continue
        modules[mib.module] = mib
    if not modules:
        problems.append(f"no {MIB_SUFFIX} files found in {mib_dir}")
    return modules, problems


def dependency_problems(modules: dict[str, MibFile], base_dirs: list[Path]) -> list[str]:
    """Missing imports and import cycles among the repository's modules."""
    available_base = set()
    for d in base_dirs:
        if d.is_dir():
            available_base |= {p.name.split(".")[0] for p in d.iterdir() if p.is_file()}
    problems = []
    for mod in modules.values():
        for dep in mod.imports:
            if dep == mod.module:
                problems.append(f"{mod.module}: imports itself")
            elif dep not in modules and dep not in available_base:
                problems.append(
                    f"{mod.module}: imports {dep}, which is neither in this repository "
                    "nor a pinned base module (scripts/base-mibs.txt)"
                )
    problems += [f"import cycle: {' -> '.join(c)}" for c in find_cycles(modules)]
    return problems


def find_cycles(modules: dict[str, MibFile]) -> list[list[str]]:
    graph = {m: [d for d in f.imports if d in modules] for m, f in modules.items()}
    state: dict[str, int] = {}  # 1 = on stack, 2 = done
    stack: list[str] = []
    cycles: list[list[str]] = []

    def visit(node: str) -> None:
        state[node] = 1
        stack.append(node)
        for dep in graph[node]:
            if state.get(dep) == 1:
                cycles.append(stack[stack.index(dep):] + [dep])
            elif dep not in state:
                visit(dep)
        stack.pop()
        state[node] = 2

    for node in sorted(graph):
        if node not in state:
            visit(node)
    return cycles


# --------------------------------------------------------------------------
# libsmi: lint, definitions, diff
# --------------------------------------------------------------------------


def _smi_env(search_dirs: list[Path]) -> dict:
    env = dict(os.environ)
    env["SMIPATH"] = os.pathsep.join(str(d) for d in search_dirs)
    return env


def lint(mod: MibFile, search_dirs: list[Path], level: int = SMILINT_LEVEL) -> list[str]:
    """Run smilint on one module; every reported message is a problem."""
    exe = find_tool("smilint")
    proc = _run(
        [exe, "-s", "-m", "-l", str(level), str(mod.path)], env=_smi_env(search_dirs)
    )
    output = (proc.stdout + proc.stderr).strip()
    problems = [line for line in output.splitlines() if line.strip()]
    if proc.returncode not in (0, 1) and not problems:
        problems.append(f"{mod.module}: smilint exited with status {proc.returncode}")
    return problems


@dataclass(frozen=True)
class Definition:
    module: str
    name: str
    oid: str
    kind: str
    status: str


def _smidump_xml(mod: MibFile, search_dirs: list[Path]) -> ET.Element:
    # The XML is produced locally by smidump from repository files; the
    # stdlib parser does not resolve external entities.
    exe = find_tool("smidump")
    proc = _run(
        [exe, "-k", "-q", "-f", "xml", str(mod.path)], env=_smi_env(search_dirs)
    )
    if not proc.stdout.strip():
        raise ToolError(f"{mod.module}: smidump produced no output: {proc.stderr.strip()}")
    try:
        return ET.fromstring(proc.stdout)
    except ET.ParseError as exc:
        raise ToolError(f"{mod.module}: cannot parse smidump output: {exc}") from None


def policy_problems(mod: MibFile, search_dirs: list[Path]) -> list[str]:
    """Repository policy beyond smilint: SMIv2 only, with a MODULE-IDENTITY."""
    root = _smidump_xml(mod, search_dirs)
    module = root.find("./module")
    problems = []
    language = module.get("language") if module is not None else None
    if language != "SMIv2":
        problems.append(f"{mod.module}: must be an SMIv2 module (found {language or 'unknown'})")
    if root.find("./module/identity") is None:
        problems.append(f"{mod.module}: has no MODULE-IDENTITY")
    return problems


def definitions(mod: MibFile, search_dirs: list[Path]) -> list[Definition]:
    """Every OID-carrying definition of a module, as resolved by libsmi."""
    root = _smidump_xml(mod, search_dirs)
    identity = root.find("./module/identity")
    identity_node = identity.get("node") if identity is not None else None
    defs = []
    for el in root.iter():
        name, oid = el.get("name"), el.get("oid")
        if not name or not oid:
            continue
        if el.tag == "node":
            if name == identity_node:
                kind = "module-identity"
            elif el.get("status") is not None:
                kind = "object-identity"
            else:
                kind = "node"
        else:
            kind = el.tag  # scalar, table, row, column, notification, group, ...
        defs.append(Definition(mod.module, name, oid, kind, el.get("status", "current")))
    return defs


def diff(old_path: Path, new_path: Path, search_dirs: list[Path]) -> list[str]:
    """smidiff messages at error level between two revisions of a module."""
    exe = find_tool("smidiff")
    proc = _run(
        [exe, "-s", "-m", "-l", str(SMIDIFF_ERROR_LEVEL), str(old_path), str(new_path)],
        env=_smi_env(search_dirs),
    )
    output = (proc.stdout + proc.stderr).strip()
    return [line for line in output.splitlines() if line.strip()]


# --------------------------------------------------------------------------
# Registry <-> MIB consistency
# --------------------------------------------------------------------------


def consistency_problems(
    registry: dict, modules: dict[str, MibFile], defs: list[Definition]
) -> list[str]:
    root = registry["enterprise"]["root_oid"]
    experimental = f"{root}.{EXPERIMENTAL_ARC}"
    problems = []
    entries = registry["allocations"]
    reg_by_oid = {e["oid"]: e for e in entries}
    mib_defs = [d for d in defs if d.oid == root or is_below(d.oid, root)]
    mib_by_oid: dict[str, Definition] = {}
    for d in mib_defs:
        other = mib_by_oid.get(d.oid)
        if other and (other.module, other.name) != (d.module, d.name):
            problems.append(
                f"OID {d.oid} is defined twice: {other.module}::{other.name} and "
                f"{d.module}::{d.name}"
            )
        mib_by_oid.setdefault(d.oid, d)

    for d in mib_defs:
        e = reg_by_oid.get(d.oid)
        where = f"{d.module}::{d.name} ({d.oid})"
        if e is None:
            problems.append(f"{where}: defined in a MIB but not in the registry")
            continue
        if e["status"] == "reserved":
            problems.append(
                f"{where}: registry status is 'reserved' but the OID is defined; "
                "change it to 'active' or 'experimental'"
            )
            continue
        if e["name"] != d.name:
            problems.append(f"{where}: registry name is {e['name']}")
        if e["module"] != d.module:
            problems.append(f"{where}: registry module is {e['module']}")
        if d.kind not in KINDS_FOR_TYPE[e["type"]]:
            problems.append(f"{where}: registry type {e['type']!r} does not match SMI kind {d.kind!r}")
        expected_status = STATUS_FOR_SMI.get(e["status"])
        if expected_status and d.status != expected_status:
            problems.append(
                f"{where}: SMI STATUS is {d.status}, registry status {e['status']} "
                f"requires {expected_status}"
            )

    for e in entries:
        if e["status"] == "reserved":
            continue
        if e["module"] not in modules:
            problems.append(f"{e['name']} ({e['oid']}): module {e['module']} is not in mibs/")
        elif e["oid"] not in mib_by_oid:
            problems.append(f"{e['name']} ({e['oid']}): not defined in {e['module']}")

    # Production modules must not import experimental modules.
    experimental_modules = {
        e["module"] for e in entries if e["module"] and is_below(e["oid"], experimental)
    }
    for mod in modules.values():
        if mod.module in experimental_modules:
            continue
        for dep in mod.imports:
            if dep in experimental_modules:
                problems.append(
                    f"{mod.module}: production module imports experimental module {dep}"
                )
    return problems


# --------------------------------------------------------------------------
# Net-SNMP resolution
# --------------------------------------------------------------------------


def _snmp_env(tmp: str) -> dict:
    env = {k: v for k, v in os.environ.items() if k not in ("MIBS", "MIBDIRS", "MIBFILES")}
    # Ignore user and system snmp.conf files so results do not depend on them.
    env["SNMPCONFPATH"] = tmp
    env["SNMP_PERSISTENT_DIR"] = tmp
    return env


# Informational Net-SNMP output that is not a MIB problem: -Pw reports every
# macro definition it skips, and some builds announce the creation of their
# (temporary) persistent directory.
_BENIGN_NETSNMP = re.compile(
    r"^(?:[A-Z][A-Z0-9-]* MACRO \(lines \d+\.\.\d+ parsed and ignored\)\."
    r"|Created directory: .*)$"
)


def resolve_problems(registry: dict, search_dirs: list[Path]) -> list[str]:
    """Check numeric<->symbolic resolution of every defined OID with Net-SNMP."""
    exe = find_tool("snmptranslate")
    root = registry["enterprise"]["root_oid"]
    entries = [e for e in registry["allocations"] if e["status"] != "reserved"]
    mib_dirs = os.pathsep.join(str(d) for d in search_dirs)
    problems = []
    with tempfile.TemporaryDirectory() as tmp:
        env = _snmp_env(tmp)
        base = [exe, "-M", mib_dirs, "-m", "ALL"]
        # One pass with parser warnings enabled, to catch anything Net-SNMP
        # silently tolerates (unknown modules, unlinked OIDs, ...).
        parse = _run(base + ["-Pw", "-Tp", root], env=env)
        for line in parse.stderr.splitlines():
            if line.strip() and not _BENIGN_NETSNMP.match(line.strip()):
                problems.append(f"snmptranslate: {line.strip()}")
        for e in entries:
            symbolic = f"{e['module']}::{e['name']}"
            to_num = _run(base + ["-On", symbolic], env=env)
            got = to_num.stdout.strip()
            if got != "." + e["oid"]:
                err = to_num.stderr.strip()
                problems.append(
                    f"{symbolic}: resolves to {got or 'nothing'}, expected .{e['oid']}"
                    + (f" ({err})" if err else "")
                )
            to_sym = _run(base + ["-OS", e["oid"]], env=env)
            got = to_sym.stdout.strip()
            if got != symbolic:
                problems.append(f"{e['oid']}: resolves to {got or 'nothing'}, expected {symbolic}")
    return problems
