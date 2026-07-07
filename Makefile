PYTHON ?= python3

.PHONY: eval eval-one test

# Full evaluation across all fixtures (uses the local `claude` subscription).
eval:
	$(PYTHON) bench/runner.py

# Single fixture, e.g. make eval-one FIXTURE=mini-api
eval-one:
	$(PYTHON) bench/runner.py --fixture $(FIXTURE)

# Deterministic scoring tests, no model calls.
test:
	$(PYTHON) -m pytest tests/ -q
