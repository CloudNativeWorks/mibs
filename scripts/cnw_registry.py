# SPDX-License-Identifier: Apache-2.0
"""Loading, validation and compatibility checks for registry/oid-registry.yaml.

Every check returns a list of human-readable problems; an empty list means
the check passed. Nothing here talks to external tools, so it is easy to
test with in-memory documents.
"""

from __future__ import annotations

import datetime
import json
import re
from pathlib import Path

import jsonschema
import yaml

ENTERPRISES = "1.3.6.1.4.1"
EXPECTED_PEN = 67885

# Fixed company-level branches (relative to the enterprise root).
COMMON_ARC = 100
MODULE_IDS_ARCS = (100, 1)
EXPERIMENTAL_ARC = 200

MAX_SUBID = 2**32 - 1  # RFC 2578 section 3.5
MAX_SUBIDS = 128  # RFC 2578 section 3.5

RETIRED = {"deprecated", "obsolete"}
LIVE = {"active", "reserved", "experimental"}

# Allowed status changes between a released registry and the current one.
TRANSITIONS = {
    "active": {"active", "deprecated", "obsolete"},
    "reserved": {"reserved", "active", "obsolete"},
    "experimental": {"experimental", "deprecated", "obsolete"},
    "deprecated": {"deprecated", "obsolete"},
    "obsolete": {"obsolete"},
}

# Fields that may never change once an allocation has been released.
IMMUTABLE = (
    "name",
    "parent",
    "product",
    "module",
    "type",
    "allocation_date",
    "introduced_version",
)

_OID_RE = re.compile(r"^(0|[1-9][0-9]*)(\.(0|[1-9][0-9]*))+$")


class RegistryError(Exception):
    """The registry file cannot be read at all."""


class _StrictLoader(yaml.SafeLoader):
    """Safe YAML loader that rejects duplicate keys and keeps dates as text.

    It derives from yaml.SafeLoader, so it never constructs Python objects
    from tags such as !!python/object.
    """


def _construct_mapping(loader, node, deep=False):
    seen = set()
    for key_node, _ in node.value:
        key = loader.construct_object(key_node, deep=deep)
        if key in seen:
            raise yaml.constructor.ConstructorError(
                None, None, f"duplicate key {key!r}", key_node.start_mark
            )
        seen.add(key)
    return loader.construct_mapping(node, deep=deep)


_StrictLoader.add_constructor(
    yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, _construct_mapping
)
# Keep unquoted dates as strings so the schema sees exactly what was written.
_StrictLoader.yaml_implicit_resolvers = {
    ch: [(tag, rx) for tag, rx in resolvers if tag != "tag:yaml.org,2002:timestamp"]
    for ch, resolvers in yaml.SafeLoader.yaml_implicit_resolvers.items()
}


def load_text(text: str, source: str = "<registry>") -> dict:
    try:
        doc = yaml.load(text, Loader=_StrictLoader)
    except yaml.YAMLError as exc:
        raise RegistryError(f"{source}: invalid YAML: {exc}") from None
    if not isinstance(doc, dict):
        raise RegistryError(f"{source}: top level must be a mapping")
    return doc


def load_file(path: Path) -> dict:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise RegistryError(f"{path}: {exc.strerror}") from None
    return load_text(text, str(path))


def load_schema(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


# --------------------------------------------------------------------------
# OID helpers
# --------------------------------------------------------------------------


def oid_syntax_error(oid) -> str | None:
    """Return why `oid` is not a valid dotted-decimal OID, or None."""
    if not isinstance(oid, str) or not _OID_RE.match(oid):
        return "not a dotted-decimal OID"
    arcs = oid.split(".")
    if len(arcs) > MAX_SUBIDS:
        return f"more than {MAX_SUBIDS} sub-identifiers"
    if any(int(a) > MAX_SUBID for a in arcs):
        return f"sub-identifier larger than {MAX_SUBID}"
    if int(arcs[0]) > 2 or (int(arcs[0]) < 2 and int(arcs[1]) > 39):
        return "invalid first sub-identifiers"
    return None


def oid_key(oid: str) -> tuple[int, ...]:
    return tuple(int(a) for a in oid.split("."))


def is_within(oid: str, base: str) -> bool:
    """True if `oid` equals `base` or lies below it."""
    return oid == base or oid.startswith(base + ".")


def is_below(oid: str, base: str) -> bool:
    """True if `oid` lies strictly below `base`."""
    return oid.startswith(base + ".")


def parent_of(oid: str) -> str:
    return oid.rsplit(".", 1)[0]


# --------------------------------------------------------------------------
# Validation of a single registry document
# --------------------------------------------------------------------------


def schema_problems(doc: dict, schema: dict) -> list[str]:
    validator = jsonschema.Draft202012Validator(schema)
    problems = []
    for err in sorted(validator.iter_errors(doc), key=lambda e: list(e.absolute_path)):
        where = _json_path(err.absolute_path)
        problems.append(f"schema: {where}: {err.message}")
    return problems


def _json_path(parts) -> str:
    out = "$"
    for p in parts:
        out += f"[{p}]" if isinstance(p, int) else f".{p}"
    return out


def _label(entry: dict) -> str:
    return f"{entry.get('name', '?')} ({entry.get('oid', '?')})"


def rule_problems(doc: dict, expected_pen: int = EXPECTED_PEN) -> list[str]:
    """Cross-entry rules. Assumes the document already passed the schema."""
    problems: list[str] = []
    ent = doc["enterprise"]
    root = f"{ENTERPRISES}.{expected_pen}"

    if ent["pen"] != expected_pen:
        problems.append(f"enterprise.pen is {ent['pen']}, expected {expected_pen}")
    if ent["root_oid"] != root:
        problems.append(f"enterprise.root_oid is {ent['root_oid']}, expected {root}")

    entries = doc["allocations"]
    by_oid: dict[str, dict] = {}
    by_name: dict[str, dict] = {}

    for e in entries:
        err = oid_syntax_error(e["oid"])
        if err:
            problems.append(f"{_label(e)}: invalid OID: {err}")
            continue
        if not is_within(e["oid"], root):
            problems.append(f"{_label(e)}: outside the enterprise root {root}")
            continue
        if e["oid"] in by_oid:
            problems.append(
                f"duplicate OID {e['oid']}: {by_oid[e['oid']]['name']} and {e['name']}"
            )
        else:
            by_oid[e["oid"]] = e
        if e["name"] in by_name:
            problems.append(
                f"duplicate name {e['name']}: {by_name[e['name']]['oid']} and {e['oid']}"
            )
        else:
            by_name[e["name"]] = e

    roots = [e for e in by_oid.values() if e["type"] == "root"]
    if [e["oid"] for e in roots] != [root]:
        problems.append(f"exactly one entry of type 'root' with OID {root} is required")

    products = {e["name"]: e for e in by_oid.values() if e["type"] == "product"}
    modules_ids = f"{root}.{'.'.join(map(str, MODULE_IDS_ARCS))}"
    experimental = f"{root}.{EXPERIMENTAL_ARC}"

    for e in by_oid.values():
        oid, label = e["oid"], _label(e)

        # Parent links.
        expected_parent = ENTERPRISES if oid == root else parent_of(oid)
        if e["parent"] != expected_parent:
            problems.append(f"{label}: parent is {e['parent']}, expected {expected_parent}")
        elif oid != root and expected_parent not in by_oid:
            problems.append(f"{label}: parent {expected_parent} is not registered")

        # Placement of special types.
        if e["type"] == "root" and oid != root:
            problems.append(f"{label}: type 'root' is only valid for {root}")
        if e["type"] == "product" and parent_of(oid) != root:
            problems.append(f"{label}: a product branch must sit directly below {root}")
        if e["type"] == "module-identity" and not (
            is_below(oid, modules_ids) or is_below(oid, experimental)
        ):
            problems.append(
                f"{label}: a MODULE-IDENTITY must be registered below {modules_ids} "
                f"(production) or {experimental} (experimental)"
            )
        if e["type"] == "notification" and not parent_of(oid).endswith(".0"):
            problems.append(
                f"{label}: a notification's parent must end in sub-identifier 0 "
                "(RFC 2578 section 8.5, RFC 3584 section 2.1.2)"
            )

        # Product ownership.
        if e["product"] != "shared" and e["product"] not in products:
            problems.append(f"{label}: unknown product {e['product']!r}")
        for pname, pentry in products.items():
            if is_within(oid, pentry["oid"]) and e["product"] != pname:
                problems.append(
                    f"{label}: lies in the {pname} branch but product is {e['product']!r}"
                )

        # Production vs experimental.
        if is_below(oid, experimental):
            if e["status"] not in {"experimental", "deprecated", "obsolete"}:
                problems.append(
                    f"{label}: allocations below cnwExperimental must have status "
                    f"experimental, deprecated or obsolete (found {e['status']})"
                )
        elif e["status"] == "experimental":
            problems.append(
                f"{label}: status 'experimental' is only allowed below {experimental}"
            )

        # Lifecycle.
        parent = by_oid.get(e["parent"])
        if parent and parent["status"] in RETIRED and e["status"] in LIVE:
            problems.append(
                f"{label}: cannot be {e['status']} below a {parent['status']} parent "
                f"{_label(parent)}"
            )
        if e["status"] == "obsolete" and any(
            c["status"] != "obsolete" for c in by_oid.values() if c["parent"] == oid
        ):
            problems.append(f"{label}: is obsolete but has children that are not")
        problems += _date_problems(e)
        if "replacement_oid" in e:
            repl = by_oid.get(e["replacement_oid"])
            if repl is None:
                problems.append(
                    f"{label}: replacement_oid {e['replacement_oid']} is not registered"
                )
            elif repl is e:
                problems.append(f"{label}: replacement_oid points to itself")
            elif repl["status"] in RETIRED:
                problems.append(
                    f"{label}: replacement {_label(repl)} is itself {repl['status']}"
                )

    # A module is either entirely experimental or entirely production.
    root_module = next((e["module"] for e in roots), None)
    module_sides: dict[str, set[bool]] = {}
    for e in by_oid.values():
        if e["module"] and e["module"] != root_module:
            module_sides.setdefault(e["module"], set()).add(is_below(e["oid"], experimental))
    for module, sides in sorted(module_sides.items()):
        if len(sides) > 1:
            problems.append(
                f"module {module} mixes production and experimental allocations"
            )

    return problems


def _date_problems(e: dict) -> list[str]:
    problems = []
    dates = {}
    for field in ("allocation_date", "deprecation_date"):
        if field in e:
            try:
                dates[field] = datetime.date.fromisoformat(e[field])
            except ValueError:
                problems.append(f"{_label(e)}: {field} {e[field]!r} is not a valid date")
    if (
        "allocation_date" in dates
        and "deprecation_date" in dates
        and dates["deprecation_date"] < dates["allocation_date"]
    ):
        problems.append(f"{_label(e)}: deprecation_date is before allocation_date")
    return problems


def validate(doc: dict, schema: dict, expected_pen: int = EXPECTED_PEN) -> list[str]:
    problems = schema_problems(doc, schema)
    if problems:
        return problems
    return rule_problems(doc, expected_pen)


# --------------------------------------------------------------------------
# Compatibility with released registries
# --------------------------------------------------------------------------


def compat_problems(baseline: dict, current: dict, baseline_label: str):
    """Compare `current` with a released `baseline`.

    Returns (errors, warnings). Errors are changes that break published
    allocations; warnings need a reviewer's attention.
    """
    errors: list[str] = []
    warnings: list[str] = []
    cur_by_oid = {e["oid"]: e for e in current.get("allocations", [])}
    cur_by_name = {e["name"]: e for e in current.get("allocations", [])}

    for old in baseline.get("allocations", []):
        label = f"{_label(old)} [released in {baseline_label}]"
        new = cur_by_oid.get(old["oid"])
        if new is None:
            moved = cur_by_name.get(old["name"])
            hint = f"; its name now points to {moved['oid']}" if moved else ""
            errors.append(f"{label}: released allocation was removed{hint}")
            continue
        for field in IMMUTABLE:
            if old.get(field) != new.get(field):
                errors.append(
                    f"{label}: {field} changed from {old.get(field)!r} to {new.get(field)!r}"
                )
        if new["status"] not in TRANSITIONS.get(old["status"], set()):
            errors.append(
                f"{label}: status change {old['status']} -> {new['status']} is not allowed"
            )
        if "deprecation_date" in old and old["deprecation_date"] != new.get("deprecation_date"):
            errors.append(f"{label}: deprecation_date changed")
        if old.get("description") != new.get("description"):
            warnings.append(
                f"{label}: description changed; confirm that the meaning is unchanged"
            )
    return errors, warnings
