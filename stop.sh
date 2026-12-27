#!/usr/bin/env bash
cd "$(dirname "$0")"
if [[ -f .pid ]] && kill "$(cat .pid)" 2>/dev/null; then
  echo "Mini-SOC dihentikan."
else
  echo "Mini-SOC tidak sedang berjalan."
fi
rm -f .pid
