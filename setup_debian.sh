#!/usr/bin/env bash
set -euo pipefail
if ! grep -qi microsoft /proc/version 2>/dev/null; then echo "Peringatan: lingkungan tidak terdeteksi sebagai WSL; setup tetap dilanjutkan."; fi
sudo apt-get update
sudo apt-get install -y python3 python3-venv python3-pip
python3 -m venv .venv
. .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
mkdir -p data logs
[[ -f .env ]] || cp .env.example .env
python -c 'from app.database import init_db; import os; init_db(os.getenv("DATABASE_PATH","data/minisoc.db"))'
echo "Setup selesai. Jalankan ./start.sh lalu buka http://127.0.0.1:5000"
echo "Log sistem opsional; sesuaikan path/permission pada .env."
