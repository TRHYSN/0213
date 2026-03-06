#!/usr/bin/env bash
set -euo pipefail

echo "[longrun:init] start environment bootstrap"
echo "[longrun:init] current path: $(pwd)"

if [[ -f "./requirements.txt" ]]; then
  echo "[longrun:init] requirements.txt detected"
else
  echo "[longrun:init] requirements.txt not found, skip dependency check"
fi

echo "[longrun:init] done"

