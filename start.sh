#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"
[[ -d .venv ]] || { echo "Jalankan ./setup_debian.sh dahulu"; exit 1; }
source .venv/bin/activate
echo $$ > .pid
exec python run.py
