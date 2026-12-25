# Mini-SOC Dashboard

Dashboard SOC sederhana berbasis Flask untuk memantau log SSH, Apache, dan Suricata, mendeteksi brute-force, dan memblokir IP.

## Prasyarat

- Linux (Debian/Ubuntu) atau WSL
- Python 3.10 atau lebih baru

## Cara Menjalankan

1. Masuk ke folder proyek:

   ```bash
   cd mini-soc-dashboard
   ```

2. Install dependensi dan siapkan database:

   ```bash
   chmod +x setup_debian.sh start.sh stop.sh
   ./setup_debian.sh
   ```

3. Buat file `.env` di root proyek dan isi minimal:

   ```env
      SECRET_KEY=
      DATABASE_URL= 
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
      ADMIN_PASSWORD=12345678 (bisa di ganti)
   ```

4. Jalankan aplikasi:

   ```bash
   ./start.sh
   ```

5. Buka browser di `http://127.0.0.1:5000`.

   - Login admin: `http://127.0.0.1:5000/admin/login`
   - Login client (portal lab): `http://127.0.0.1:5000/client/login`

6. Untuk menghentikan aplikasi:

   ```bash
   ./stop.sh
   ```

## Catatan

- Ganti password default sebelum dijalankan. Jika `ADMIN_PASSWORD` tidak diisi, aplikasi memakai password bawaan dari kode.
- Setelah mengubah `.env`, restart aplikasi dengan `./stop.sh` lalu `./start.sh`.

