# SPDX-License-Identifier: Apache-2.0
"""Reproducible release artifacts and their verification."""

from __future__ import annotations

import gzip
import hashlib
import io
import os
import re
import shutil
import subprocess
import tarfile
import time
import zipfile
from pathlib import Path

SEMVER_RE = re.compile(
    r"^(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)"
    r"(-[0-9A-Za-z-]+(\.[0-9A-Za-z-]+)*)?$"
)
DIST_NAME = "cloudnativeworks-mibs"
CHECKSUMS = "SHA256SUMS"
# Repository files shipped in the archives, besides mibs/*.mib.
EXTRA_FILES = (
    "registry/oid-registry.yaml",
    "registry/schema.json",
    "LICENSE",
    "NOTICE",
    "README.md",
    "CHANGELOG.md",
)
ZIP_MIN_EPOCH = 315532800  # 1980-01-01, the earliest time a ZIP entry can hold


class PackageError(Exception):
    pass


def check_version(version: str) -> None:
    if not SEMVER_RE.match(version):
        raise PackageError(f"version {version!r} is not a SemVer version such as 0.1.0")


def source_date_epoch(repo: Path) -> int:
    """SOURCE_DATE_EPOCH, else the last commit time, else a fixed time."""
    env = os.environ.get("SOURCE_DATE_EPOCH")
    if env:
        return max(int(env), ZIP_MIN_EPOCH)
    try:
        out = subprocess.run(
            ["git", "-C", str(repo), "log", "-1", "--format=%ct"],
            capture_output=True, text=True, check=True,
        ).stdout.strip()
        return max(int(out), ZIP_MIN_EPOCH)
    except (OSError, subprocess.CalledProcessError, ValueError):
        return ZIP_MIN_EPOCH


def package_files(repo: Path) -> list[str]:
    mibs = sorted(p.relative_to(repo).as_posix() for p in (repo / "mibs").glob("*.mib"))
    if not mibs:
        raise PackageError("no MIB files found in mibs/")
    missing = [f for f in EXTRA_FILES if not (repo / f).is_file()]
    if missing:
        raise PackageError(f"missing files: {', '.join(missing)}")
    return mibs + list(EXTRA_FILES)


def build(repo: Path, version: str, out: Path) -> list[Path]:
    check_version(version)
    files = package_files(repo)
    epoch = source_date_epoch(repo)
    prefix = f"{DIST_NAME}-{version}"

    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)

    contents = {f: (repo / f).read_bytes() for f in files}
    written = [
        _write_zip(out / f"{prefix}.zip", prefix, contents, epoch),
        _write_tar_gz(out / f"{prefix}.tar.gz", prefix, contents, epoch),
    ]
    for f in files:
        if f.startswith("mibs/") or f == "registry/oid-registry.yaml":
            target = out / Path(f).name
            target.write_bytes(contents[f])
            written.append(target)
    written.append(write_checksums(out))
    return written


def _write_zip(path: Path, prefix: str, contents: dict, epoch: int) -> Path:
    stamp = time.gmtime(epoch)[:6]
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for name in sorted(contents):
            info = zipfile.ZipInfo(f"{prefix}/{name}", date_time=stamp)
            info.external_attr = 0o100644 << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            zf.writestr(info, contents[name])
    return path


def _write_tar_gz(path: Path, prefix: str, contents: dict, epoch: int) -> Path:
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w", format=tarfile.PAX_FORMAT) as tf:
        for name in sorted(contents):
            data = contents[name]
            info = tarfile.TarInfo(f"{prefix}/{name}")
            info.size = len(data)
            info.mtime = epoch
            info.mode = 0o644
            info.uid = info.gid = 0
            info.uname = info.gname = ""
            tf.addfile(info, io.BytesIO(data))
    with open(path, "wb") as raw:
        with gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0) as gz:
            gz.write(buf.getvalue())
    return path


def write_checksums(out: Path) -> Path:
    lines = []
    for p in sorted(out.iterdir()):
        if p.is_file() and p.name != CHECKSUMS:
            lines.append(f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.name}\n")
    target = out / CHECKSUMS
    target.write_text("".join(lines))
    return target


def verify(repo: Path, version: str, dist: Path, extract_to: Path) -> list[str]:
    """Check checksums and archive contents; extract the ZIP to `extract_to`."""
    check_version(version)
    problems = []
    prefix = f"{DIST_NAME}-{version}"
    expected = {f: (repo / f).read_bytes() for f in package_files(repo)}

    sums_path = dist / CHECKSUMS
    if not sums_path.is_file():
        return [f"{CHECKSUMS} is missing"]
    listed = {}
    for line in sums_path.read_text().splitlines():
        digest, _, name = line.partition("  ")
        listed[name] = digest
    present = {p.name for p in dist.iterdir() if p.is_file() and p.name != CHECKSUMS}
    for name in sorted(present - listed.keys()):
        problems.append(f"{name}: not listed in {CHECKSUMS}")
    for name in sorted(listed.keys() - present):
        problems.append(f"{name}: listed in {CHECKSUMS} but missing")
    for name in sorted(present & listed.keys()):
        if hashlib.sha256((dist / name).read_bytes()).hexdigest() != listed[name]:
            problems.append(f"{name}: SHA-256 does not match {CHECKSUMS}")

    archives = {
        "zip": _read_zip(dist / f"{prefix}.zip"),
        "tar.gz": _read_tar(dist / f"{prefix}.tar.gz"),
    }
    for kind, members in archives.items():
        if members is None:
            problems.append(f"{prefix}.{kind}: missing or unreadable")
            continue
        names = set(members)
        want = {f"{prefix}/{f}" for f in expected}
        for n in sorted(names - want):
            problems.append(f"{prefix}.{kind}: unexpected member {n}")
        for n in sorted(want - names):
            problems.append(f"{prefix}.{kind}: missing member {n}")
        for f, data in expected.items():
            if members.get(f"{prefix}/{f}", data) != data:
                problems.append(f"{prefix}.{kind}: {f} differs from the repository")

    for f, data in expected.items():
        if f.startswith("mibs/") or f == "registry/oid-registry.yaml":
            single = dist / Path(f).name
            if not single.is_file():
                problems.append(f"{single.name}: individual file missing")
            elif single.read_bytes() != data:
                problems.append(f"{single.name}: differs from the repository")

    if archives["zip"] is not None:
        for name, data in archives["zip"].items():
            if not _safe_member(name):
                problems.append(f"{prefix}.zip: unsafe member path {name}")
                continue
            target = extract_to / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
    return problems


def _safe_member(name: str) -> bool:
    return not (name.startswith("/") or ".." in Path(name).parts)


def _read_zip(path: Path):
    if not path.is_file():
        return None
    try:
        with zipfile.ZipFile(path) as zf:
            return {
                i.filename: zf.read(i)
                for i in zf.infolist()
                if not i.is_dir()
            }
    except zipfile.BadZipFile:
        return None


def _read_tar(path: Path):
    if not path.is_file():
        return None
    try:
        with tarfile.open(path, "r:gz") as tf:
            out = {}
            for m in tf.getmembers():
                if m.isfile():
                    out[m.name] = tf.extractfile(m).read()
            return out
    except (tarfile.TarError, OSError):
        return None
