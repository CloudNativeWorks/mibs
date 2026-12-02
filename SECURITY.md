# Security policy

## Scope

This repository contains MIB modules, an OID registry, documentation and
validation tooling. Relevant security issues include, for example:

- secrets, credentials or internal infrastructure details committed by
  mistake;
- weaknesses in the validation or release tooling, or in the CI and
  release workflows (for example, ways to publish tampered artifacts);
- MIB definitions that would lead implementations to expose sensitive
  data.

Vulnerabilities in CloudNativeWorks products themselves are out of scope
here; report them through the product's own support channel listed on
<https://cloudnativeworks.com>.

## Reporting a vulnerability

Do not open a public issue. Report privately through GitHub:
**Security** tab of <https://github.com/CloudNativeWorks/mibs> →
**Report a vulnerability**.

Please include the affected files or workflow, how to reproduce the
issue, and its impact. We aim to acknowledge reports within five working
days and will keep you informed until the issue is resolved.

## Supported versions

Only the latest release and the `main` branch receive fixes.

## Verifying releases

Every release includes `SHA256SUMS`. Verify downloaded files with
`sha256sum -c SHA256SUMS` (Linux) or `shasum -a 256 -c SHA256SUMS` (macOS).
