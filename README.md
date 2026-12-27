# Mini-SOC Dashboard

Dashboard SOC sederhana berbasis Flask untuk memantau log SSH, Apache, dan Suricata, mendeteksi serangan brute-force, serta memblokir IP berbahaya.

## Fitur Utama

- **Pemantauan Log Real-time:** Membaca log SSH (`auth.log`), Apache (`access.log`, `error.log`), dan Suricata (`eve.json`) secara berkala.
- **Deteksi Ancaman:** Mendeteksi percobaan brute-force SSH serta `<tambahkan jenis alert/anomali dari Apache & Suricata yang didukung>`.
- **Pemblokiran IP:** `<jelaskan singkat apakah otomatis atau manual, serta berbasis firewall atau simulasi DB>`.
- **Notifikasi Telegram (Opsional):** Mengirim peringatan ke Telegram saat serangan terdeteksi.
- **Portal Multi-Peran:**
  - **Dashboard Admin:** `<ringkas fitur admin, mis. monitoring, manajemen blokir IP, pengaturan>`.
  - **Portal Client (Lab):** `<ringkas fitur client, mis. simulasi/pengujian lab, lihat status tertentu>`.

## Pratinjau

<!-- Opsional: tambahkan screenshot tampilan dashboard di sini -->
![Dashboard Preview](docs/screenshot.png)

## Prasyarat

- Linux (Debian/Ubuntu) atau WSL
- Python 3.10 atau lebih baru
- Layanan sumber log (sesuaikan dengan yang dipantau):
  - `openssh-server` (untuk `/var/log/auth.log`)
  - `apache2` (untuk `/var/log/apache2/access.log` dan `error.log`)
  - `suricata` (untuk `/var/log/suricata/eve.json`)
- Utilitas firewall untuk fitur blokir IP: `<mis. iptables / ufw / nftables>`

> **Catatan:** Tandai layanan mana saja yang sudah diinstal otomatis oleh `setup_debian.sh` dan mana yang harus dipasang manual.
>
> **Catatan khusus WSL:** Layanan seperti `rsyslog`, SSH, Apache, dan Suricata biasanya tidak aktif secara default di WSL sehingga file `/var/log/auth.log` bisa jadi belum tersedia. Pastikan layanan sudah dijalankan atau arahkan path log di `.env` ke file log lab/dummy yang digunakan.

## Hak Akses

- Membaca `/var/log/auth.log` dan `/var/log/suricata/eve.json` umumnya memerlukan hak akses `root`/`sudo` atau keanggotaan grup `adm` (`sudo usermod -aG adm $USER`).
- Menjalankan perintah pemblokiran IP di level firewall juga memerlukan hak akses `sudo`/`root`. `<Jelaskan apakah ./start.sh perlu dijalankan dengan sudo atau user biasa.>`.

## Struktur Proyek

```text
mini-soc-dashboard/
├── setup_debian.sh   # Instalasi dependensi & persiapan awal/database
├── start.sh          # Menjalankan aplikasi
├── stop.sh           # Menghentikan aplikasi
├── .env              # Konfigurasi environment (jangan di-commit ke Git)
└── <folder/file lain> # Modul pemantau log, Flask app, template, database
```

## Cara Menjalankan

1. **Clone repositori dan masuk ke folder proyek:**

   ```bash
   git clone <url-repositori-kamu>
   cd mini-soc-dashboard
   ```

2. **Buat file `.env` di root proyek:**

   Jika tersedia template `.env.example`, salin dengan `cp .env.example .env`. Jika belum ada, buat file `.env` baru dengan isi berikut (pastikan tidak ada spasi di awal baris dan komentar diletakkan pada baris terpisah):

   ```env
   SECRET_KEY=<isi-dengan-string-acak-panjang>
   DATABASE_URL=<contoh: sqlite:///mini_soc.db>
   HOST=127.0.0.1
   PORT=5000
   DEBUG=false
   FAILED_THRESHOLD=5
   WINDOW_SECONDS=60
   MONITOR_INTERVAL=2
   SSH_AUTH_LOG=/var/log/auth.log
   APACHE_ACCESS_LOG=/var/log/apache2/access.log
   APACHE_ERROR_LOG=/var/log/apache2/error.log
   SURICATA_EVE_LOG=/var/log/suricata/eve.json
   TELEGRAM_BOT_TOKEN=
   TELEGRAM_CHAT_ID=
   # Ganti password di bawah sebelum dijalankan
   ADMIN_PASSWORD=ganti_dengan_password_kuat
   ```

   Untuk membuat `SECRET_KEY` yang aman, kamu bisa menjalankan:

   ```bash
   python3 -c "import secrets; print(secrets.token_hex(32))"
   ```

3. **Install dependensi dan siapkan database:**

   ```bash
   chmod +x setup_debian.sh start.sh stop.sh
   ./setup_debian.sh
   ```

4. **Jalankan aplikasi:**

   ```bash
   ./start.sh
   ```

   *(Tambahkan `sudo` jika aplikasi membutuhkan akses langsung ke log sistem dan firewall.)*

5. **Akses melalui browser:**

   Buka `http://127.0.0.1:5000`.

   - **Login Admin:** `http://127.0.0.1:5000/admin/login`
     - Username: `<isi-username-admin>`
     - Password: nilai `ADMIN_PASSWORD` pada file `.env`
   - **Login Client (Portal Lab):** `http://127.0.0.1:5000/client/login`
     - `<Jelaskan akun default client atau cara mendaftar/membuat akun client>`

6. **Cek status & menghentikan aplikasi:**

   - Untuk menghentikan aplikasi:

     ```bash
     ./stop.sh
     ```

   - Untuk mengecek apakah aplikasi sedang berjalan:

     ```bash
     ps aux | grep -E "python|flask|gunicorn" | grep -v grep
     ```

## Penjelasan Variabel `.env`

| Variabel | Wajib | Keterangan & Contoh |
|---|---|---|
| `SECRET_KEY` | Ya | Kunci rahasia Flask untuk sesi dan keamanan. Gunakan string acak panjang. |
| `DATABASE_URL` | `<Ya/Opsional>` | URL koneksi database. Jenis yang didukung: `<mis. SQLite/PostgreSQL>`. Contoh: `sqlite:///mini_soc.db`. Default jika kosong: `<isi default atau hapus jika wajib>`. |
| `HOST` | Ya | Alamat IP bind server (`127.0.0.1` hanya lokal; `0.0.0.0` membuka akses dari jaringan lain—gunakan firewall dan HTTPS jika diekspos). |
| `PORT` | Ya | Port aplikasi (default `5000`). |
| `DEBUG` | Ya | Mode debug Flask (`true`/`false`). **Jangan** set ke `true` di server produksi. |
| `FAILED_THRESHOLD` | Ya | Jumlah percobaan login gagal dalam rentang waktu tertentu sebelum memicu alert/blokir (default `5`). |
| `WINDOW_SECONDS` | Ya | Rentang waktu perhitungan (dalam detik) untuk `FAILED_THRESHOLD` (default `60`). |
| `MONITOR_INTERVAL` | Ya | Interval pembacaan log dalam detik (default `2`). |
| `SSH_AUTH_LOG` | `<Ya/Opsional>` | Path log autentikasi SSH (`/var/log/auth.log`). |
| `APACHE_ACCESS_LOG` | `<Ya/Opsional>` | Path log akses Apache (`/var/log/apache2/access.log`). |
| `APACHE_ERROR_LOG` | `<Ya/Opsional>` | Path log error Apache (`/var/log/apache2/error.log`). |
| `SURICATA_EVE_LOG` | `<Ya/Opsional>` | Path log JSON Suricata (`/var/log/suricata/eve.json`). |
| `TELEGRAM_BOT_TOKEN` | Tidak | Token bot Telegram dari `@BotFather`. Biarkan kosong jika notifikasi tidak dipakai. |
| `TELEGRAM_CHAT_ID` | Tidak | ID chat/grup tujuan notifikasi Telegram. Biarkan kosong jika notifikasi tidak dipakai. |
| `ADMIN_PASSWORD` | Ya (sangat disarankan) | Password akun admin. Jika dikosongkan, aplikasi memakai password bawaan kode (`<sebutkan atau sarankan selalu diisi>`). |

> `<Jelaskan apakah aplikasi tetap berjalan normal jika salah satu file log (mis. Suricata atau Apache) belum ada/belum terpasang.>`

## Pemblokiran IP (Blocking & Unblocking)

- **Mekanisme:** `<Jelaskan apakah blokir menggunakan iptables/ufw/nftables atau pencatatan di database saja.>`
- **Durasi blokir:** `<mis. permanen sampai dibuka manual / X menit>`.
- **Whitelist:** Pastikan IP localhost (`127.0.0.1`) dan IP SSH/admin kamu masuk daftar aman (*whitelist*) agar tidak terkunci dari server sendiri. `<Jelaskan apakah whitelist otomatis ada di kode atau cara mengaturnya.>`
- **Membuka blokir (Unblock IP):** `<Sebutkan cara unblock dari dashboard atau perintah terminal, mis. sudo ufw delete deny from <IP> atau iptables.>`.

## Cara Menguji Sistem (Lingkungan Lab)

Lakukan pengujian hanya pada server/VM lab milik sendiri yang terisolasi:

1. **Uji deteksi brute-force SSH:** Lakukan beberapa kali percobaan login SSH gagal (melebihi `FAILED_THRESHOLD` dalam `WINDOW_SECONDS`) dari VM/container lab terpisah, lalu cek apakah alert dan blokir muncul di dashboard serta Telegram (jika aktif).
2. **Uji log manual (opsional):** Tambahkan baris log simulasi ke file log uji (jangan mengubah log produksi), lalu pastikan dashboard memperbarui data sesuai `MONITOR_INTERVAL`.

## Troubleshooting

- **`Permission denied` saat membaca log atau memblokir IP:** Pastikan user masuk grup `adm` atau jalankan `./start.sh` sesuai hak akses yang dibutuhkan (`sudo` bila perlu).
- **File log tidak ditemukan:** Pastikan layanan SSH/Apache/Suricata aktif dan path pada `.env` sudah benar.
- **Port `5000` sudah digunakan:** Ubah nilai `PORT` di `.env` atau cek proses yang memakai port tersebut dengan `ss -tulpn | grep 5000`.
- **Aplikasi tidak bisa diakses / error saat startup:** Periksa log error aplikasi di `<isi lokasi file log aplikasi, mis. logs/app.log>`.
- **Reset database:** `<Jelaskan langkah aman mereset DB, mis. hentikan aplikasi, hapus file .db atau jalankan skrip migrasi ulang.>`.

## Catatan Keamanan

- **Jangan commit file `.env` ke repositori Git.** Pastikan `.env` sudah terdaftar di dalam `.gitignore`.
- **Ganti password default sebelum dijalankan** dengan password yang kuat dan unik. Jika `ADMIN_PASSWORD` tidak diisi, aplikasi akan memakai password bawaan dari kode.
- Setelah mengubah `.env`, restart aplikasi dengan `./stop.sh` lalu `./start.sh`.
- Gunakan fitur pengujian dan portal lab hanya pada sistem atau jaringan yang kamu miliki atau memiliki izin resmi untuk diuji.

## Lisensi

Proyek ini menggunakan lisensi `<mis. MIT / GPL-3.0 / belum ditentukan>`.
