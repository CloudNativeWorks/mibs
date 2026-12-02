# Versioning

The repository is released as a whole, with
[Semantic Versioning 2.0.0](https://semver.org/). Release tags have the
form `vMAJOR.MINOR.PATCH`.

## What each part means

| Change | Version part | Examples |
|---|---|---|
| Documentation, tooling fixes, DESCRIPTION clarifications that keep the meaning | **PATCH** | Typo in a DESCRIPTION, a new test, a CI fix |
| New allocations: objects, notifications, groups, identities, branches, modules; deprecation or obsoletion of definitions | **MINOR** | First Elchi objects, a new compliance statement |
| Breaking changes to the repository or its tooling | **MAJOR** | Renamed files or directories, a new registry schema version, a different archive layout |

A MAJOR release never permits the reuse or renumbering of published OIDs.
OID compatibility rules apply across all versions (see
[oid-allocation.md](oid-allocation.md)). Changes that SMIv2 forbids, such
as altering a published OID, are not made in any version.

While the version is `0.y.z`, the same rules apply: the `0` major version
signals that the repository tooling and layout may still change, not that
OIDs may.

## MIB revisions and repository releases

Each MIB module carries its own history in `MODULE-IDENTITY`:

- `LAST-UPDATED` and the newest `REVISION` are set to the UTC time of the
  change to that module (`YYYYMMDDHHMMZ`).
- A module gets a new `REVISION` only when the module itself changes. A
  release that does not touch a module leaves its revisions unchanged.
- A release can contain several modules with different revision dates.

The link between the two is recorded in two places:

- Each registry entry's `introduced_version` names the release that first
  published it.
- `CHANGELOG.md` lists, for each release, the modules changed and the
  allocations added or retired, by descriptor and OID.

To find which release shipped a module revision, look up its revision
date in `CHANGELOG.md` or in the release's archive.

## Release process

Only maintainers create releases.

1. Rename `## [Unreleased]` in `CHANGELOG.md` to `## [X.Y.Z] - YYYY-MM-DD`
   and start a new empty `[Unreleased]` section.
2. Confirm that every new registry entry has `introduced_version: "X.Y.Z"`.
3. Run `make validate`, `make test` and `make package VERSION=X.Y.Z`.
4. Merge to `main`, then tag the merge commit: `git tag -s vX.Y.Z` and push
   the tag.
5. The `release` workflow validates again, checks that the tag is on
   `main`, builds and verifies the artifacts, and creates a **draft**
   GitHub release with notes from `CHANGELOG.md`.
6. A maintainer reviews the draft and publishes it.

Once a tag is published, the compatibility check compares every later
change against it. Never delete or move a published tag.
