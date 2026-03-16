#!/usr/bin/env bash
set -euo pipefail
MODE="${1:-local}"
if [ "$MODE" = "local" ]; then
  cp public/config.local.json public/config.json
  echo "Switched frontend to LOCAL mode."
elif [ "$MODE" = "aws" ]; then
  if [ ! -f public/config.aws.json ]; then
    echo "Create public/config.aws.json from public/config.aws.example.json and set apiBase."
    exit 1
  fi
  cp public/config.aws.json public/config.json
  echo "Switched frontend to AWS mode."
else
  echo "Usage: ./set-mode.sh [local|aws]"
  exit 1
fi
