#!/usr/bin/env bash
# One-time setup on macOS or Linux: virtual environment, packages, tests,
# then the pre-flight check. Run from anywhere:  bash scripts/setup.sh
set -euo pipefail
cd "$(dirname "$0")/.."

NEW_ENOUGH='import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)'

# Find a Python that is 3.10 or newer. macOS ships 3.9, which is too old.
find_python() {
  for cand in "${PYTHON:-}" python3.14 python3.13 python3.12 python3.11 python3.10 python3; do
    [ -z "$cand" ] && continue
    if command -v "$cand" >/dev/null 2>&1 && "$cand" -c "$NEW_ENOUGH" 2>/dev/null; then
      echo "$cand"
      return 0
    fi
  done
  return 1
}

if [ -d .venv ]; then
  if ! .venv/bin/python -c "$NEW_ENOUGH" 2>/dev/null; then
    echo "The existing .venv was built with Python older than 3.10 (or is broken)."
    echo "Delete it and run this script again:"
    echo "  rm -rf .venv"
    echo "  bash scripts/setup.sh"
    exit 1
  fi
else
  if ! PY="$(find_python)"; then
    echo "No Python 3.10 or newer found (macOS's built-in python3 is 3.9)."
    echo "Install one, then run this script again. Either:"
    echo "  brew install python@3.14                              (if you have Homebrew)"
    echo "  curl -LsSf https://astral.sh/uv/install.sh | sh      (no Homebrew; then reopen"
    echo "  uv venv --seed --python 3.14 .venv                    Terminal and run these two)"
    exit 1
  fi
  echo "Creating virtual environment in .venv with $PY ($("$PY" --version 2>&1)) ..."
  "$PY" -m venv .venv
fi

echo "Installing packages (a minute or two the first time) ..."
.venv/bin/python -m pip install --quiet --upgrade pip
.venv/bin/python -m pip install --quiet --upgrade -r requirements.txt

if [ ! -f .env ]; then
  cp .env.example .env
  echo
  echo "Created .env. Open it, paste your two API keys, save, and run this script again."
  exit 0
fi

echo "Running offline tests ..."
.venv/bin/python -m pytest -q
echo
echo "Running pre-flight checks ..."
.venv/bin/python src/00_check_setup.py "$@"
