# Mini-SOC Dashboard

Dashboard SOC (Security Operations Center) sederhana berbasis Flask untuk memantau log SSH, Apache, dan Suricata, mendeteksi serangan brute-force, serta memblokir IP yang mencurigakan di tingkat aplikasi.

## Fitur Utama

- **Pemantauan log berkala:** membaca `auth.log` (SSH), `access.log` (Apache), dan `eve.json` (Suricata).
- **Deteksi brute-force:** dari log SSH dan halaman login client. Log Apache dan Suricata hanya dicatat sebagai event.
- **Pemblokiran IP otomatis:** setelah jumlah login gagal mencapai ambang batas.
- **Notifikasi Telegram (opsional):** dikirim saat terjadi pemblokiran otomatis.
- **Portal multi-peran:**
  - **Dashboard Admin:** monitoring, blokir/buka blokir IP, dan pengaturan.
  - **Portal Client (Lab):** halaman login untuk simulasi pengujian.

## Prasyarat

- Linux (Debian/Ubuntu) atau WSL
- Python 3.10 atau lebih baru
- Opsional, jika ingin memantau log sistem:
  - `openssh-server` untuk `/var/log/auth.log`
  - `apache2` untuk `/var/log/apache2/access.log`
  - `suricata` untuk `/var/log/suricata/eve.json`

Untuk membaca log sistem, user mungkin perlu dimasukkan ke grup `adm`, lalu login ulang:

```bash
sudo usermod -aG adm $USER
```

## Struktur Proyek

```text
Project-uas-cyber/
├── app/              # Aplikasi Flask (deteksi, blokir, halaman web)
├── tests/            # Pengujian otomatis
├── scripts/          # Skrip pengecekan lingkungan
├── run.py            # Titik masuk aplikasi
├── requirements.txt  # Daftar pustaka Python
├── setup_debian.sh   # Instalasi dependensi
├── start.sh          # Menjalankan aplikasi
└── stop.sh           # Menghentikan aplikasi
```

## Cara Menjalankan

1. **Clone repositori dan masuk ke folder proyek:**

   ```bash
   git clone https://github.com/Hudhasyururi/Project-uas-cyber.git
   cd Project-uas-cyber
   ```

2. **Buat file `.env` di folder proyek:**

   ```env
   SECRET_KEY=ganti_dengan_string_acak_panjang
   # Kosongkan untuk memakai SQLite lokal
   DATABASE_URL=
   HOST=127.0.0.1
   PORT=5000
   DEBUG=false
   FAILED_THRESHOLD=5
   WINDOW_SECONDS=60
   LOCKOUT_SECONDS=60
   MONITOR_INTERVAL=2
   SSH_AUTH_LOG=/var/log/auth.log
   APACHE_ACCESS_LOG=/var/log/apache2/access.log
   SURICATA_EVE_LOG=/var/log/suricata/eve.json
   TELEGRAM_BOT_TOKEN=
   TELEGRAM_CHAT_ID=
   ADMIN_USERNAME=admin
   ADMIN_PASSWORD=ganti_dengan_password_kuat
   CLIENT_USERNAME=client
   CLIENT_PASSWORD=ganti_dengan_password_client
   ```

   Untuk membuat `SECRET_KEY`:

   ```bash
   python3 -c "import secrets; print(secrets.token_hex(32))"
   ```

3. **Install dependensi:**

   ```bash
   chmod +x setup_debian.sh start.sh stop.sh
   ./setup_debian.sh
   ```

4. **Jalankan aplikasi:**

   ```bash
   ./start.sh
   ```

5. **Buka di browser:**

   - Login Admin: `http://127.0.0.1:5000/admin/login`
   - Login Client: `http://127.0.0.1:5000/client/login`

   Gunakan username dan password sesuai file `.env`. Buka halaman client di jendela Incognito agar sesinya terpisah dari admin.

6. **Hentikan aplikasi** (dari terminal lain, atau tekan `Ctrl+C`):

   ```bash
   ./stop.sh
   ```

## Penjelasan Variabel `.env`

| Variabel | Keterangan |
|---|---|
| `SECRET_KEY` | Kunci rahasia untuk sesi login. Wajib diisi. |
| `DATABASE_URL` | Alamat PostgreSQL. Kosongkan untuk memakai SQLite (`data/minisoc.db`). |
| `HOST` | `127.0.0.1` hanya bisa diakses dari komputer sendiri. `0.0.0.0` membuka akses dari jaringan lain. |
| `PORT` | Port aplikasi. |
| `DEBUG` | Mode debug. Biarkan `false`. |
| `FAILED_THRESHOLD` | Jumlah login gagal sebelum IP diblokir. |
| `WINDOW_SECONDS` | Rentang waktu penghitungan login gagal (detik). |
| `LOCKOUT_SECONDS` | Lama blokir otomatis dari login web (detik). |
| `MONITOR_INTERVAL` | Jeda pembacaan log (detik). |
| `SSH_AUTH_LOG`, `APACHE_ACCESS_LOG`, `SURICATA_EVE_LOG` | Lokasi file log. |
| `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` | Opsional. Kosongkan jika tidak memakai Telegram. |
| `ADMIN_USERNAME`, `ADMIN_PASSWORD` | Akun admin. |
| `CLIENT_USERNAME`, `CLIENT_PASSWORD` | Akun client untuk pengujian. |

Ambang batas, rentang waktu, dan lama blokir yang disimpan lewat dashboard akan menggantikan nilai di `.env`.

## Pemblokiran IP

- Dilakukan di tingkat aplikasi (tabel `blocked_ips`), bukan dengan firewall seperti iptables atau UFW.
- Blokir dari login web bersifat sementara. Blokir dari log SSH dan blokir manual berlaku sampai dibuka administrator.
- IP yang diblokir ditolak saat login di portal client. Sesi yang sudah aktif dan layanan SSH tidak diputus.
- Buka blokir melalui dashboard admin.

## Cara Menguji (Lingkungan Lab)

Lakukan hanya pada perangkat sendiri yang terisolasi.

1. **Login web:** salah memasukkan password di portal client hingga mencapai ambang batas, lalu cek alert di dashboard.
2. **Log SSH:** lakukan login SSH gagal ke server lab, lalu cek alert dan daftar blokir.

Menjalankan pengujian otomatis:

```bash
source .venv/bin/activate
python -m pytest -q
```

## Troubleshooting

- **Log tidak terbaca:** pastikan file log ada dan user memiliki izin membaca.
- **Port 5000 sudah dipakai:** ubah `PORT` di `.env`.
- **Error saat startup:** baca pesan di terminal, dan pastikan `DATABASE_URL` kosong jika memakai SQLite.
- **Reset database SQLite:** hentikan aplikasi, lalu jalankan `rm data/minisoc.db`. Semua data akan terhapus, dan database baru dibuat saat aplikasi dijalankan lagi.
