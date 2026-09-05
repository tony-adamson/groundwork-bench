#!/bin/bash
# omp (oh-my-pi) wrapper for groundwork-bench custom agent backend.
# Receives the prompt on stdin, runs `omp -p --mode json` in the workspace
# (cwd). The JSON event stream is teed to stdout (so the runner's error-tail
# logging still sees agent output) and to a temp file, which is then handed
# to scripts/omp_usage.py to extract omp's own exact cost/token usage and
# write it to $BENCH_USAGE_FILE for the runner to pick up (see omp_usage.py
# for the dedup rule this relies on).
#
# Model id form for OpenRouter (CONFIRMED via `strings` on the installed omp
# binary, which embeds catalog ids like "openrouter/google/gemini-x" and
# "openrouter/openai/gpt-5.4"): prefix the vendor/model path with
# "openrouter/", e.g. --model openrouter/z-ai/glm-5.3
# A bare "vendor/model" id (e.g. z-ai/glm-5.3, as used elsewhere in omp's own
# catalog for models with several backing providers) may also resolve through
# OpenRouter via omp's fuzzy provider matching when OPENROUTER_API_KEY is the
# only relevant credential set, but that fallback path is UNKNOWN/untested
# here (no real call was made). Prefer the "openrouter/<vendor>/<model>" form;
# if omp reports "model not found", try the bare form as a fallback.
#
# Provider pinning inside OpenRouter (which specific upstream host serves the
# request, e.g. Together vs Novita): omp exposes only OpenRouter's own
# routing-variant suffixes (:nitro fastest, :floor cheapest, :online,
# :exacto) via `omp config set providers.openrouterVariant <name>` or by
# appending the suffix directly to the model id (e.g. z-ai/glm-4.6:exacto).
# It does NOT expose a way to pin a specific named upstream provider from the
# CLI or an env var (no OMP_PROVIDER_ORDER or similar exists). Pin a specific
# provider in your OpenRouter account settings (Settings > Provider
# Preferences > allowed providers) instead.
set -euo pipefail

if [ -f "$(dirname "$0")/../.env" ]; then
  set -a
  # shellcheck disable=SC1090
  source <(grep -E '^[A-Za-z_][A-Za-z0-9_]*=' "$(dirname "$0")/../.env")
  set +a
fi

model="${BENCH_MODEL:-${OMP_MODEL:-}}"
if [ -z "$model" ]; then
  echo "omp-runner: BENCH_MODEL (or OMP_MODEL) is required" >&2
  exit 2
fi
if [ -z "${OPENROUTER_API_KEY:-}" ]; then
  echo "omp-runner: OPENROUTER_API_KEY is required" >&2
  exit 2
fi

prompt=$(cat)

stream_file=$(mktemp)
trap 'rm -f "$stream_file"' EXIT

status=0
omp -p --mode json --no-session --model "$model" "$prompt" | tee "$stream_file" || status=$?

if [ -n "${BENCH_USAGE_FILE:-}" ]; then
  # Best-effort: write the sidecar even if omp exited non-zero above.
  python3 "$(dirname "$0")/omp_usage.py" "$stream_file" "$BENCH_USAGE_FILE" || true
fi

exit "$status"
