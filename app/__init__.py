import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from flask import Flask, jsonify, request, render_template, abort, redirect, url_for, session
from dotenv import load_dotenv
from .database import init_db, get_db
from .services.security import block_ip, unblock_ip, is_blocked, get_active_block, expire_temporary_blocks, record_event, create_alert, process_failed_login
from .services.telegram import send_telegram_message
from .services.monitor import Monitor
from .simulator import SimulationManager

BASE = Path(__file__).resolve().parent.parent

def create_app(test_config=None):
    load_dotenv(BASE / ".env")
    app = Flask(__name__)
    app.config.update(
        SECRET_KEY=os.getenv("SECRET_KEY", "change-this-secret-before-deployment"),
        SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=os.getenv("SESSION_COOKIE_SECURE", "false").lower() == "true",
        PERMANENT_SESSION_LIFETIME=timedelta(hours=8),
        ADMIN_USERNAME=os.getenv("ADMIN_USERNAME", "admin"),
        ADMIN_PASSWORD=os.getenv("ADMIN_PASSWORD", "MiniSOC@2026"),
        CLIENT_USERNAME=os.getenv("CLIENT_USERNAME", "client"),
        CLIENT_PASSWORD=os.getenv("CLIENT_PASSWORD", "ClientDemo@2026"),
        DATABASE_URL=os.getenv("DATABASE_URL", "").strip(),
        DATABASE_PATH=os.getenv("DATABASE_PATH", str(BASE / "data/minisoc.db")),
        HOST=os.getenv("HOST", "0.0.0.0"), PORT=int(os.getenv("PORT", "5000")),
        DEBUG=os.getenv("DEBUG", "false").lower() == "true",
        FAILED_THRESHOLD=int(os.getenv("FAILED_THRESHOLD", "5")),
        BLOCK_SECONDS=int(os.getenv("LOCKOUT_SECONDS", "60")),
        WINDOW_SECONDS=int(os.getenv("WINDOW_SECONDS", "60")),
        MONITOR_INTERVAL=float(os.getenv("MONITOR_INTERVAL", "2")),
        TELEGRAM_BOT_TOKEN=os.getenv("TELEGRAM_BOT_TOKEN", "").strip(),
        TELEGRAM_CHAT_ID=os.getenv("TELEGRAM_CHAT_ID", "").strip(),
        LOG_PATHS={"ssh":os.getenv("SSH_AUTH_LOG", "/var/log/auth.log"),
                   "apache_access":os.getenv("APACHE_ACCESS_LOG", "/var/log/apache2/access.log"),
                   "apache_error":os.getenv("APACHE_ERROR_LOG", "/var/log/apache2/error.log"),
                   "suricata":os.getenv("SURICATA_EVE_LOG", "/var/log/suricata/eve.json")})
    if test_config: app.config.update(test_config)
    if not app.config.get("DATABASE_URL") or app.config.get("TESTING"):
        Path(app.config["DATABASE_PATH"]).parent.mkdir(parents=True, exist_ok=True)
    # Tests may explicitly select SQLite; normal runs use Supabase when DATABASE_URL is set.
    if app.config.get("DATABASE_URL") and not app.config.get("TESTING"):
        os.environ["DATABASE_URL"] = app.config["DATABASE_URL"]
        init_db()
        app.config["DATABASE_PATH"] = None  # service layer resolves DATABASE_URL
    else:
        init_db(app.config["DATABASE_PATH"])
    # Restore admin-saved detection settings so they survive restarts.
    try:
        _db = get_db(None if app.config.get("DATABASE_URL") and not app.config.get("TESTING") else app.config["DATABASE_PATH"])
        _saved = {r["key"]: r["value"] for r in _db.execute("SELECT key,value FROM system_settings").fetchall()}
        _db.close()
        if "threshold" in _saved: app.config["FAILED_THRESHOLD"] = int(_saved["threshold"])
        if "window_seconds" in _saved: app.config["WINDOW_SECONDS"] = int(_saved["window_seconds"])
        if "block_seconds" in _saved: app.config["BLOCK_SECONDS"] = int(_saved["block_seconds"])
    except Exception:
        pass
    app.extensions["simulator"] = SimulationManager(app)
    app.extensions["monitor"] = Monitor(app)
    if not app.config.get("TESTING"):
        app.extensions["monitor"].start()

    def get_source_ip():
        # Use the TCP peer address. Do not trust X-Forwarded-For from arbitrary clients.
        return request.remote_addr or "127.0.0.1"

    def database_path():
        return None if app.config.get("DATABASE_URL") and not app.config.get("TESTING") else app.config["DATABASE_PATH"]

    # Admin-only protection for dashboard and SOC APIs. Client login remains public.
    @app.before_request
    def require_admin_session():
        path = request.path
        public_paths = {"/", "/admin/login", "/client/login", "/api/admin-login", "/api/lab-login", "/api/lab-interaction"}
        if path.startswith("/static/") or path in public_paths:
            return None
        if path.startswith("/api/client/") or path in {"/client/dashboard", "/client/logout"}:
            if session.get("role") != "client":
                if path.startswith("/api/"):
                    return jsonify(ok=False, error="Sesi client diperlukan."), 401
                return redirect(url_for("client_login"))
            return None
        if path == "/admin/dashboard" or path.startswith("/api/") or path == "/protected":
            if session.get("role") != "admin":
                if path.startswith("/api/"):
                    return jsonify(ok=False, error="Sesi admin diperlukan. Silakan login sebagai admin."), 401
                return redirect(url_for("admin_login"))
        return None

    @app.get("/")
    def index():
        return render_template("portal.html")

    @app.get("/admin/dashboard")
    def admin_dashboard():
        return render_template("index.html")

    @app.get("/admin/login")
    def admin_login():
        if session.get("role") == "admin":
            return redirect(url_for("admin_dashboard"))
        return render_template("admin_login.html")

    @app.post("/api/admin-login")
    def admin_login_attempt():
        data = request.get_json(silent=True) or request.form
        username = str(data.get("username", "")).strip()
        password = str(data.get("password", ""))
        source_ip = get_source_ip()
        if username == app.config["ADMIN_USERNAME"] and password == app.config["ADMIN_PASSWORD"]:
            session.clear()
            session["role"] = "admin"
            session["username"] = username
            session.permanent = True
            record_event(database_path(), "admin_login_success", source_ip, username, "Administrator berhasil login")
            return jsonify(ok=True, redirect="/admin/dashboard")
        record_event(database_path(), "admin_login_failed", source_ip, username or None, "Percobaan login admin gagal")
        return jsonify(ok=False, error="Username atau password admin salah."), 401

    @app.get("/admin/logout")
    def admin_logout():
        session.clear()
        return redirect(url_for("admin_login"))

    @app.get("/client/login")
    def client_login():
        if session.get("role") == "client":
            return redirect(url_for("client_dashboard"))
        return render_template("lab_login.html")

    @app.get("/client/dashboard")
    def client_dashboard():
        return render_template("client_dashboard.html", username=session.get("username", "client"))

    @app.get("/client/logout")
    def client_logout():
        session.clear()
        return redirect(url_for("client_login"))

    @app.get("/api/client/me")
    def client_me():
        return jsonify(ok=True, username=session.get("username"), role="client")

    @app.get("/lab-login")
    def lab_login_legacy():
        return redirect(url_for("client_login"))

    @app.post("/api/lab-interaction")
    def lab_interaction():
        """Record a training interaction without collecting or processing passwords."""
        data = request.get_json(silent=True) or {}
        username = str(data.get("username", "")).strip()[:80] or None
        source_ip = get_source_ip()
        user_agent = request.headers.get("User-Agent", "unknown")[:240]
        record_event(
            database_path(), "training_login_interaction", source_ip, username,
            f"Simulasi aktivitas login; password tidak dikumpulkan. User-Agent: {user_agent}"
        )
        return jsonify(
            ok=True,
            message="Event simulasi berhasil dicatat di Mini-SOC. Tidak ada password yang dikirim atau disimpan."
        ), 200

    @app.post("/api/lab-login")
    def lab_login_attempt():
        data = request.get_json(silent=True) or request.form
        username = str(data.get("username", "")).strip()[:80]
        password = str(data.get("password", ""))
        if not username or not password or len(password) > 256:
            return jsonify(ok=False, error="Masukkan username dan password."), 400

        source_ip = get_source_ip()
        db_path = database_path()
        now_dt = datetime.now(timezone.utc)
        now_text = now_dt.isoformat(timespec="seconds")

        # Active block: a temporary auto-block (expires on its own) or a manual/permanent block.
        blk = get_active_block(db_path, source_ip)
        if blk and blk.get("blocked_until"):
            until = datetime.fromisoformat(blk["blocked_until"])
            remaining = max(1, int((until - now_dt).total_seconds() + 0.999))
            record_event(db_path, "client_login_rate_limited", source_ip, username,
                         f"Percobaan login saat IP terkunci; sisa {remaining} detik")
            return jsonify(ok=False, result="TEMP_BLOCKED", retry_after=remaining,
                           error=f"Terlalu banyak percobaan. Coba lagi dalam {remaining} detik."), 429
        if blk:
            record_event(db_path, "access_denied", source_ip, username,
                         "Login client ditolak: IP diblokir oleh administrator/Mini-SOC")
            return jsonify(ok=False, result="BLOCKED", error="Akses dari IP ini diblokir. Hubungi administrator."), 403

        if username == app.config["CLIENT_USERNAME"] and password == app.config["CLIENT_PASSWORD"]:
            session.clear()
            session["role"] = "client"
            session["username"] = username
            session.permanent = True
            record_event(db_path, "client_login_success", source_ip, username, "Client berhasil login")
            return jsonify(ok=True, result="AUTHENTICATED", source_ip=source_ip,
                           redirect="/client/dashboard", message="Login berhasil.")

        # Record every failed attempt without ever recording the password.
        eid = record_event(db_path, "client_login_failed", source_ip, username,
                           "Autentikasi client gagal; password tidak dicatat")
        db = get_db(db_path)
        db.execute("INSERT INTO attack_attempts(timestamp,source_ip,username,outcome,event_id) VALUES(?,?,?,?,?)",
                   (now_text, source_ip, username, "failed", eid))
        cutoff = (now_dt - timedelta(seconds=app.config["WINDOW_SECONDS"])).isoformat(timespec="seconds")
        failures = db.execute("SELECT COUNT(*) FROM attack_attempts WHERE source_ip=? AND timestamp>=? AND outcome='failed'",
                              (source_ip, cutoff)).fetchone()[0]
        lock = db.execute("SELECT strike_count FROM client_ip_lockouts WHERE ip=?", (source_ip,)).fetchone()
        strike = int(lock["strike_count"]) if lock else 0
        db.commit()
        db.close()
        create_alert(db_path, source_ip, "failed_login", "low",
                     f"Login client gagal untuk akun {username}", "LOGGED")

        if failures >= app.config["FAILED_THRESHOLD"]:
            duration = app.config["BLOCK_SECONDS"]  # fixed duration set by admin in Detection settings
            blocked_until = (now_dt + timedelta(seconds=duration)).isoformat(timespec="seconds")
            db = get_db(db_path)
            db.execute("""INSERT INTO client_ip_lockouts(ip,strike_count,blocked_until,updated_at)
                          VALUES(?,?,?,?)
                          ON CONFLICT(ip) DO UPDATE SET strike_count=excluded.strike_count,
                          blocked_until=excluded.blocked_until,updated_at=excluded.updated_at""",
                       (source_ip, strike + 1, blocked_until, now_text))
            db.commit()
            db.close()
            record_event(db_path, "client_ip_temporary_blocked", source_ip, username,
                         f"IP dikunci sementara selama {duration} detik setelah {failures} kegagalan")
            create_alert(db_path, source_ip, "brute_force", "critical",
                         f"Brute-force client: IP dikunci selama {duration} detik", "TEMPORARY-BLOCK")
            # Register the IP in blocked_ips (shown on the dashboard) until blocked_until, then auto-unblock.
            block_ip(db_path, source_ip,
                     f"Brute-force client: {failures} gagal login dalam {app.config['WINDOW_SECONDS']} detik; dibuka otomatis setelah {duration} detik",
                     "automatic", app.config, failures, "brute_force", blocked_until=blocked_until)
            return jsonify(ok=False, result="TEMP_BLOCKED", retry_after=duration,
                           error=f"Terlalu banyak percobaan. IP dikunci selama {duration} detik."), 429

        left = max(0, app.config["FAILED_THRESHOLD"] - failures)
        return jsonify(ok=False, result="DENIED",
                       error=f"Username atau password salah. Sisa {left} percobaan."), 401

    @app.get("/protected")
    def protected():
        # Demo identity override is accepted only from loopback; real deployments use REMOTE_ADDR.
        ip = get_source_ip()
        if ip in ("127.0.0.1", "::1") and request.args.get("test_ip"):
            ip = request.args["test_ip"]
        if is_blocked((None if app.config.get("DATABASE_URL") and not app.config.get("TESTING") else app.config["DATABASE_PATH"]), ip):
            record_event((None if app.config.get("DATABASE_URL") and not app.config.get("TESTING") else app.config["DATABASE_PATH"]), "access_denied", ip, "protected_service", "Access denied by application blocklist")
            return jsonify(status="DENIED", source_ip=ip, reason="IP is present in application blocklist"), 403
        record_event((None if app.config.get("DATABASE_URL") and not app.config.get("TESTING") else app.config["DATABASE_PATH"]), "access_allowed", ip, "protected_service", "Protected resource access allowed")
        return jsonify(status="ALLOWED", source_ip=ip, message="Protected local service is reachable")

    @app.get("/api/overview")
    def overview():
        expire_temporary_blocks(database_path())
        db=get_db(None if app.config.get("DATABASE_URL") and not app.config.get("TESTING") else (None if app.config.get("DATABASE_URL") and not app.config.get("TESTING") else app.config["DATABASE_PATH"]))
        stats={"failed_logins":db.execute("SELECT COUNT(*) FROM attack_attempts").fetchone()[0],
               "detected_attacks":db.execute("SELECT COUNT(*) FROM alerts WHERE type IN ('brute_force','suspicious_ip','scan')").fetchone()[0],
               "suspicious_ips":db.execute("SELECT COUNT(DISTINCT source_ip) FROM alerts WHERE severity IN ('high','critical')").fetchone()[0],
               "blocked_ips":db.execute("SELECT COUNT(*) FROM blocked_ips WHERE active=1").fetchone()[0],
               "active_alerts":db.execute("SELECT COUNT(*) FROM alerts WHERE acknowledged=0").fetchone()[0]}
        db.close(); stats.update(monitoring="RUNNING", defense="ACTIVE"); return jsonify(stats)

    @app.get("/api/alerts")
    def alerts():
        db=get_db(None if app.config.get("DATABASE_URL") and not app.config.get("TESTING") else (None if app.config.get("DATABASE_URL") and not app.config.get("TESTING") else app.config["DATABASE_PATH"])); rows=db.execute("SELECT * FROM alerts ORDER BY id DESC LIMIT 100").fetchall(); db.close()
        return jsonify([dict(r) for r in rows])

    @app.delete("/api/alerts/<int:alert_id>")
    def delete_alert(alert_id):
        """Delete one alert from the Live Alert Feed (does not erase audit events)."""
        db = get_db(None if app.config.get("DATABASE_URL") and not app.config.get("TESTING") else (None if app.config.get("DATABASE_URL") and not app.config.get("TESTING") else app.config["DATABASE_PATH"]))
        cursor = db.execute("DELETE FROM alerts WHERE id=?", (alert_id,))
        db.commit()
        deleted = cursor.rowcount
        db.close()
        if not deleted:
            return jsonify(ok=False, error="Alert tidak ditemukan."), 404
        return jsonify(ok=True, deleted=1)

    @app.delete("/api/alerts")
    def clear_alerts():
        """Clear all alert rows while preserving events, attack attempts and block history."""
        db = get_db(None if app.config.get("DATABASE_URL") and not app.config.get("TESTING") else (None if app.config.get("DATABASE_URL") and not app.config.get("TESTING") else app.config["DATABASE_PATH"]))
        cursor = db.execute("DELETE FROM alerts")
        db.commit()
        deleted = cursor.rowcount
        db.close()
        return jsonify(ok=True, deleted=deleted)

    @app.get("/api/blocked")
    def blocked():
        expire_temporary_blocks(database_path())
        db=get_db(None if app.config.get("DATABASE_URL") and not app.config.get("TESTING") else (None if app.config.get("DATABASE_URL") and not app.config.get("TESTING") else app.config["DATABASE_PATH"])); rows=db.execute("SELECT * FROM blocked_ips WHERE active=1 ORDER BY blocked_at DESC").fetchall(); db.close()
        return jsonify([dict(r) for r in rows])

    @app.get("/api/events")
    def events():
        db=get_db(None if app.config.get("DATABASE_URL") and not app.config.get("TESTING") else (None if app.config.get("DATABASE_URL") and not app.config.get("TESTING") else app.config["DATABASE_PATH"])); rows=db.execute("SELECT * FROM events ORDER BY id DESC LIMIT 200").fetchall(); db.close()
        return jsonify([dict(r) for r in rows])

    @app.post("/api/block")
    def manual_block():
        data=request.get_json(silent=True) or {}; result=block_ip((None if app.config.get("DATABASE_URL") and not app.config.get("TESTING") else app.config["DATABASE_PATH"]), data.get("ip",""), data.get("reason","Manual block"), "manual", app.config)
        return jsonify(result), (200 if result.get("ok") else 400)

    @app.post("/api/unblock")
    def manual_unblock():
        data=request.get_json(silent=True) or {}; result=unblock_ip((None if app.config.get("DATABASE_URL") and not app.config.get("TESTING") else app.config["DATABASE_PATH"]), data.get("ip",""), "manual", app.config)
        return jsonify(result), (200 if result.get("ok") else 400)

    @app.post("/api/simulate/start")
    def simulate_start():
        data=request.get_json(silent=True) or {}
        result=app.extensions["simulator"].start(data)
        return jsonify(result), (200 if result.get("ok") else 400)

    @app.post("/api/simulate/stop")
    def simulate_stop(): return jsonify(app.extensions["simulator"].stop())

    @app.get("/api/simulate/status")
    def simulate_status(): return jsonify(app.extensions["simulator"].status())

    @app.get("/api/analytics")
    def analytics():
        db=get_db(None if app.config.get("DATABASE_URL") and not app.config.get("TESTING") else (None if app.config.get("DATABASE_URL") and not app.config.get("TESTING") else app.config["DATABASE_PATH"]))
        hourly=db.execute('SELECT substr(timestamp,1,13) AS "hour",COUNT(*) AS "count" FROM attack_attempts GROUP BY 1 ORDER BY "hour" DESC LIMIT 24').fetchall()
        top=db.execute('SELECT source_ip AS "ip",COUNT(*) AS "count" FROM attack_attempts GROUP BY source_ip ORDER BY "count" DESC LIMIT 8').fetchall()
        users=db.execute('SELECT username,COUNT(*) AS "count" FROM attack_attempts WHERE username IS NOT NULL GROUP BY username ORDER BY "count" DESC LIMIT 8').fetchall()
        detected=db.execute('SELECT substr(created_at,1,13) AS "hour",COUNT(*) AS "count" FROM alerts GROUP BY 1 ORDER BY "hour" DESC LIMIT 24').fetchall(); db.close()
        return jsonify(failed_by_hour=[dict(x) for x in reversed(hourly)], top_ips=[dict(x) for x in top], top_users=[dict(x) for x in users], detected_by_hour=[dict(x) for x in reversed(detected)])

    @app.get("/api/logs")
    def logs():
        ip=request.args.get("ip",""); kind=request.args.get("type",""); q=request.args.get("q","")
        sql="SELECT * FROM events WHERE 1=1"; args=[]
        if ip: sql+=" AND source_ip=?"; args.append(ip)
        if kind: sql+=" AND event_type=?"; args.append(kind)
        if q: sql+=" AND (message LIKE ? OR username LIKE ?)"; args.extend([f"%{q}%",f"%{q}%"])
        sql+=" ORDER BY id DESC LIMIT 300"
        db=get_db(None if app.config.get("DATABASE_URL") and not app.config.get("TESTING") else (None if app.config.get("DATABASE_URL") and not app.config.get("TESTING") else app.config["DATABASE_PATH"])); rows=db.execute(sql,args).fetchall(); db.close(); return jsonify([dict(r) for r in rows])

    @app.post("/api/telegram/test")
    def telegram_test():
        result = send_telegram_message(
            app.config.get("TELEGRAM_BOT_TOKEN", ""),
            app.config.get("TELEGRAM_CHAT_ID", ""),
            "✅ MINI-SOC\n\nTelegram notification test berhasil. Bot sudah terhubung dengan dashboard.",
        )
        if result.get("ok"):
            record_event((None if app.config.get("DATABASE_URL") and not app.config.get("TESTING") else app.config["DATABASE_PATH"]), "telegram_test_sent", None, None, "Telegram test notification sent")
            return jsonify(ok=True, message="Pesan tes berhasil dikirim ke Telegram.")
        return jsonify(ok=False, error=result.get("error", "Gagal mengirim pesan Telegram.")), 400

    @app.get("/api/settings")
    def settings(): return jsonify(threshold=app.config["FAILED_THRESHOLD"], window_seconds=app.config["WINDOW_SECONDS"], block_seconds=app.config["BLOCK_SECONDS"], log_paths=app.config["LOG_PATHS"])

    @app.post("/api/settings")
    def update_settings():
        data=request.get_json(silent=True) or {}
        try:
            threshold=int(data.get("threshold",app.config["FAILED_THRESHOLD"])); window=int(data.get("window_seconds",app.config["WINDOW_SECONDS"]))
            block=int(data.get("block_seconds",app.config["BLOCK_SECONDS"]))
            if not 1<=threshold<=100 or not 10<=window<=3600 or not 10<=block<=86400: raise ValueError()
        except (ValueError,TypeError): return jsonify(error="Threshold 1-100, window 10-3600 detik, durasi blokir 10-86400 detik."),400
        app.config["FAILED_THRESHOLD"]=threshold; app.config["WINDOW_SECONDS"]=window; app.config["BLOCK_SECONDS"]=block
        db=get_db(None if app.config.get("DATABASE_URL") and not app.config.get("TESTING") else (None if app.config.get("DATABASE_URL") and not app.config.get("TESTING") else app.config["DATABASE_PATH"])); db.executemany("INSERT INTO system_settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",[("threshold",str(threshold)),("window_seconds",str(window)),("block_seconds",str(block))]); db.commit(); db.close()
        return jsonify(ok=True,threshold=threshold,window_seconds=window)

    return app
