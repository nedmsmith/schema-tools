UV ?= uv
CESR_VENV ?= .venv-cesr

define cesr_library_setup
libdir=""; \
if [ "$$(uname -s)" = Darwin ] && command -v brew >/dev/null 2>&1; then \
	prefix="$$(brew --prefix libsodium 2>/dev/null)" || prefix=""; \
	if [ -n "$$prefix" ] && [ -f "$$prefix/lib/libsodium.dylib" ]; then \
		libdir="$$prefix/lib"; \
		export DYLD_LIBRARY_PATH="$$libdir$${DYLD_LIBRARY_PATH:+:$$DYLD_LIBRARY_PATH}"; \
	fi; \
fi;
endef

.PHONY: tools
tools:
	@if [ -L "$(CESR_VENV)" ]; then \
		echo "Error: $(CESR_VENV) is a symlink; it was not modified." >&2; \
		exit 1; \
	fi
	@if [ -e "$(CESR_VENV)" ]; then \
		if [ ! -f "$(CESR_VENV)/pyvenv.cfg" ] || [ ! -x "$(CESR_VENV)/bin/python" ]; then \
			echo "Error: $(CESR_VENV) exists but is not a Python environment." >&2; \
			exit 1; \
		fi; \
		if ! "$(CESR_VENV)/bin/python" -c 'import sys; sys.exit(sys.version_info[:2] != (3, 14))'; then \
			echo "Error: $(CESR_VENV) must use Python 3.14; it was not modified." >&2; \
			exit 1; \
		fi; \
	fi
	@python=3.14; \
	if [ -e "$(CESR_VENV)" ]; then python="$(CESR_VENV)/bin/python"; fi; \
	UV_PROJECT_ENVIRONMENT="$(CESR_VENV)" $(UV) sync --locked --inexact --extra cesr --python "$$python"
	@$(cesr_library_setup) \
	if ! "$(CESR_VENV)/bin/python" -c 'from keri.core.mapping import Mapper' ; then \
		echo "Error: Unable to import keripy; check the error above and ensure libsodium is discoverable." >&2; \
		exit 1; \
	fi
	@if [ ! -x "$(CESR_VENV)/bin/diag2cbor" ] || [ ! -x "$(CESR_VENV)/bin/json2cesr" ] || [ ! -x "$(CESR_VENV)/bin/cesr2pretty" ]; then \
		echo "Error: Tool command entry points are missing from $(CESR_VENV)/bin." >&2; \
		exit 1; \
	fi
	@echo "Schema tools are installed in $(CESR_VENV)/bin."
