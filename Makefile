PYTHON ?= python3
AGENT ?= codex
TASK ?= current-state
AGENT_BIN ?=
# Must be an absolute path: the runner launches this command with cwd set to
# a temporary per-fixture workspace, so a relative path (e.g.
# ./scripts/omp-runner.sh) fails with "custom agent command not found".
# Build one from this Makefile's directory, e.g.:
#   make eval AGENT=custom AGENT_CMD=$(CURDIR)/scripts/omp-runner.sh
AGENT_CMD ?=
MODEL ?=

RUNNER_ARGS := --task $(TASK) --agent $(AGENT)
ifneq ($(strip $(AGENT_BIN)),)
RUNNER_ARGS += --agent-bin $(AGENT_BIN)
endif
ifneq ($(strip $(AGENT_CMD)),)
RUNNER_ARGS += --agent-cmd $(AGENT_CMD)
endif
ifneq ($(strip $(MODEL)),)
RUNNER_ARGS += --model $(MODEL)
endif

.PHONY: eval eval-one test

# Full evaluation across all fixtures (defaults to the local `codex` CLI).
eval:
	$(PYTHON) bench/runner.py $(RUNNER_ARGS)

# Single fixture, e.g. make eval-one FIXTURE=mini-api
eval-one:
	$(PYTHON) bench/runner.py $(RUNNER_ARGS) --fixture $(FIXTURE)

# Deterministic scoring tests, no model calls.
test:
	$(PYTHON) -m pytest tests/ -q
