# SPDX-License-Identifier: Apache-2.0
#
# CloudNativeWorks SNMP MIB and OID registry.
# Run `make help` for the list of targets.

PYTHON   ?= python3
VENV     := .venv
PY       := $(VENV)/bin/python
MIBCTL   := $(PY) scripts/mibctl.py
# Release version for `make package`, without the leading "v".
VERSION  ?= 0.0.0-dev
# Extra git refs for the compatibility check, e.g. COMPAT_REFS=origin/main
COMPAT_REFS ?=

.DEFAULT_GOAL := help
.PHONY: help setup doctor validate lint test package verify-package clean distclean

help: ## Show this help
	@awk 'BEGIN {FS = ":.*## "} /^[a-z-]+:.*## / {printf "  %-16s %s\n", $$1, $$2}' $(MAKEFILE_LIST)

$(PY): requirements.txt
	$(PYTHON) -m venv $(VENV)
	$(PY) -m pip install --quiet --require-hashes -r requirements.txt
	@touch $(PY)

setup: $(PY) ## Create .venv, install pinned Python packages, fetch base MIBs, check tools
	$(MIBCTL) fetch-base-mibs
	$(MIBCTL) doctor

doctor: $(PY) ## Show tool versions and check base MIBs
	$(MIBCTL) doctor

validate: $(PY) ## Run every check: registry, lint, deps, consistency, resolution, compatibility
	$(MIBCTL) validate $(foreach r,$(COMPAT_REFS),--ref $(r))

lint: $(PY) ## Run smilint on every MIB module
	$(MIBCTL) lint

test: $(PY) ## Run the automated test suite
	$(PY) -m unittest discover -s tests -t . -v

package: $(PY) ## Build release artifacts in dist/ (VERSION=x.y.z)
	$(MIBCTL) package --version $(VERSION)
	$(MIBCTL) verify-package --version $(VERSION)

clean: ## Remove build output
	rm -rf dist
	find . -name __pycache__ -type d -prune -exec rm -rf {} +

distclean: clean ## Also remove .venv and downloaded base MIBs
	rm -rf $(VENV) .cache
