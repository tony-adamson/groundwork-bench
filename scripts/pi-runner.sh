#!/bin/bash
# pi wrapper for groundwork-bench custom agent backend.
# Receives the prompt on stdin, runs pi -p in the workspace (cwd).
set -euo pipefail
prompt=$(cat)
exec pi -p "$prompt"
