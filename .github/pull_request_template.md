## Summary

<!-- What does this change and why? -->

## Type of change

- [ ] Documentation or tooling only (no OID change)
- [ ] New allocation(s) in an existing branch
- [ ] Deprecation or obsoletion of existing allocation(s)
- [ ] New product-level allocation or policy change (needs maintainer approval)

## OID checklist

- [ ] No published OID, descriptor, parent, module or type was changed or removed
- [ ] No deprecated, obsolete or experimental OID was reused
- [ ] `registry/oid-registry.yaml` and `mibs/` are updated together
- [ ] Every modified module has a new `REVISION` clause and updated `LAST-UPDATED`
- [ ] Every new object or notification is backed by a real product implementation or an approved specification
- [ ] Production modules do not use anything below `cnwExperimental`
- [ ] `CHANGELOG.md` lists new and retired allocations by name and OID

## Verification

- [ ] `make validate` passes
- [ ] `make test` passes

## Security

- [ ] No secrets, credentials, internal endpoints, customer data or private IP details
