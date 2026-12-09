PYTHON ?= python3

.PHONY: check test smoke
check: test smoke

test:
	$(PYTHON) -m unittest discover -s tests -v

smoke:
	@set -eu; tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT; \
	$(PYTHON) -m profiler simulate --output "$tmp/trace.json" --trials 100 --seed 42; \
	$(PYTHON) -m profiler validate "$tmp/trace.json"; \
	$(PYTHON) -m profiler summarize "$tmp/trace.json"
