include tools.mk

.PHONY: examples
examples: tools
	@set -eu; \
	$(cesr_library_setup) \
	if ! command -v cddl >/dev/null 2>&1; then \
		echo "Error: make examples requires the cddl executable on PATH." >&2; \
		exit 1; \
	fi; \
	if ! command -v diag2cbor.rb >/dev/null 2>&1; then \
		echo "Error: make examples requires the diag2cbor.rb executable on PATH." >&2; \
		exit 1; \
	fi; \
	for name in simple nested said-and-urn; do \
		echo "=== $$name: conversion and inspection ==="; \
		encoded="$$( "$(CESR_VENV)/bin/json2cesr" --no-validate "examples/cesr/$$name.json" )"; \
		printf '%s' "$$encoded" | cmp - "examples/cesr/$$name.cesr"; \
		pretty="$$(printf '%s' "$$encoded" | "$(CESR_VENV)/bin/cesr2pretty")"; \
		printf '%s\n' "$$pretty" | cmp - "examples/cesr/$$name.pretty"; \
		printf '%s\n' "$$pretty"; \
	done; \
	schema="$$(mktemp "$${TMPDIR:-/tmp}/schema-tools-said.XXXXXXXX")"; \
	trap 'rm -f "$$schema"' EXIT; \
	input="$$(mktemp "$${TMPDIR:-/tmp}/schema-tools-input.XXXXXXXX")"; \
	trap 'rm -f "$$schema" "$$input"' EXIT; \
	echo "=== Diagnostic notation to CBOR: CDDL validation ==="; \
	"$(CESR_VENV)/bin/diag2cbor" examples/cbor/sensor.diag --schema examples/cbor/sensor.cddl -o "$$input"; \
	if [ "$$(od -An -tx1 "$$input" | tr -d ' \n')" != a16673656e736f7215 ]; then \
		echo "Error: CBOR example does not match expected bytes." >&2; \
		exit 1; \
	fi; \
	echo "=== SAID JSON to CESR: CDDL validation ==="; \
	curl -fsSL "https://raw.githubusercontent.com/WebOfTrust/ietf-said/2d707658a0c7da78417eb1e5b1c80bc20c8142d3/exports/said.cddl" -o "$$schema"; \
	"$(CESR_VENV)/bin/python" -c 'import hashlib, pathlib, sys; actual = hashlib.sha256(pathlib.Path(sys.argv[1]).read_bytes()).hexdigest(); expected = "9d997934e1e2014fc814b9ee6528b6b658a3bfe3d4e3cfb84beb05f74e98debf"; sys.exit("Error: unexpected SAID schema checksum" if actual != expected else 0)' "$$schema"; \
	for name in said-sha-256 said-blake2b-512; do \
		said="$$( "$(CESR_VENV)/bin/json2cesr" "examples/cesr/$$name.json" --said-json --schema "$$schema" --rule said-cesr )"; \
		expected="$$(cat "examples/cesr/$$name.cesr")"; \
		if [ "$$said" != "$$expected" ]; then \
			echo "Error: $$name CESR does not match the example." >&2; \
			exit 1; \
		fi; \
		printf '%s: %s\n' "$$name" "$$said"; \
	done; \
	printf '"hello"\n' > "$$input"; \
	if error="$$( "$(CESR_VENV)/bin/json2cesr" "$$input" --schema "$$schema" --rule said-cesr 2>&1 )"; then \
		echo "Error: the SAID schema accepted a non-SAID primitive." >&2; \
		exit 1; \
	fi; \
	case "$$error" in \
		*"CDDL validation failed"*) echo "The SAID schema rejected a non-SAID primitive, as expected." ;; \
		*) printf '%s\n' "$$error" >&2; exit 1 ;; \
	esac; \
	echo "All examples passed."
