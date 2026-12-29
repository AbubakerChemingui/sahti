#!/usr/bin/env bash
# One-time project setup. Run this once after cloning:  ./scripts/setup.sh
# Safe to run again — it just re-applies settings.
set -euo pipefail

cd "$(dirname "$0")/.."   # repo root

echo "==> Setting up this project..."

# 1. Point git at our shared hooks folder (so the docs reminder works for everyone).
if [ -d .git ]; then
  git config core.hooksPath .githooks
  chmod +x .githooks/* 2>/dev/null || true
  echo "    git hooks enabled (.githooks)"
else
  echo "    (!) Not a git repo yet. Run 'git init' first, then re-run this script."
fi

# 2. Make scripts executable.
chmod +x scripts/*.sh 2>/dev/null || true

# 3. Remind about environment file.
if [ ! -f .env ] && [ -f .env.example ]; then
  echo "    No .env: the default settings are used, and the app makes its own secret keys. To change one: cp .env.example .env"
fi

echo "==> Done."
echo
echo "Next steps:"
echo "  1. install the dependencies and start the app   (README.md; details in docs/setup.md)"
echo "  2. read AI_CONTEXT.md before changing anything   (the rules, for people and for AI tools)"
