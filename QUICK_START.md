# Quick Start Guide - Mini-SOC Dashboard

## Prasyarat
Debian/Ubuntu atau WSL, Python 3.10+, koneksi internet untuk instalasi.

## Instalasi
```bash
git clone https://github.com/Hudhasyururi/Project-uas-cyber.git mini-soc-dashboard
cd mini-soc-dashboard
cp .env.example .env
chmod +x setup_debian.sh start.sh stop.sh
./setup_debian.sh
```

## Menjalankan
```bash
./start.sh
```
| Halaman | Alamat | Akun demo |
|---|---|---|
| Admin SOC | http://127.0.0.1:5000/admin/login | admin / MiniSOC@2026 |
| Portal client | http://127.0.0.1:5000/client/login | client / ClientDemo@2026 |

## Simulasi brute-force
1. Buka portal client, masukkan password salah 5 kali dalam 60 detik.
2. Percobaan ke-5 mengunci IP selama 60 detik.
3. Login sebagai admin, lalu periksa alert dan daftar IP terblokir di dashboard.

Gunakan jendela privat/browser berbeda untuk client agar sesi admin tidak tertimpa.

## Menghentikan
Tekan Ctrl+C, atau dari terminal lain jalankan `./stop.sh`.

## Pengujian otomatis
```bash
.venv/bin/python -m pytest -q
```

## Kendala umum
- Port 5000 terpakai: ubah `PORT` di `.env`.
- Error `bad interpreter` / `\r`: jalankan `sed -i 's/\r$//' *.sh`.
- Log sistem tidak terbaca: tidak masalah, simulasi di atas tetap berjalan.
