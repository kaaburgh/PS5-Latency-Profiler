PYTHON ?= python3

.PHONY: check test smoke
check: test smoke

test:
	$(PYTHON) -m unittest discover -s tests -v

smoke:
	@set -eu; tmp=$$(mktemp -d "$${TMPDIR:-/tmp}/ps5-latency.XXXXXXXX"); \
	test -n "$$tmp" && test -d "$$tmp"; \
	trap 'rm -rf -- "$$tmp"' 0; \
	$(PYTHON) -m profiler simulate --output "$$tmp/trace.json" --trials 100 --seed 42; \
	$(PYTHON) -m profiler validate "$$tmp/trace.json"; \
	$(PYTHON) -m profiler summarize "$$tmp/trace.json"
