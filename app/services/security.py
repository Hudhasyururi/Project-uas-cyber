from datetime import datetime, timezone, timedelta
import ipaddress
from ..database import get_db
from .telegram import send_telegram_message

def now(): return datetime.now(timezone.utc).isoformat(timespec="seconds")
def validate_ip(ip):
    try: return str(ipaddress.ip_address(ip))
    except ValueError: raise ValueError("Alamat IP tidak valid")
def record_event(path, kind, ip, username, message):
    db=get_db(path); cur=db.execute("INSERT INTO events(timestamp,event_type,source_ip,username,message) VALUES(?,?,?,?,?)",(now(),kind,ip,username,message)); db.commit(); eid=cur.lastrowid; db.close(); return eid
def create_alert(path, ip, kind, severity, message, action=""):
    db=get_db(path); db.execute("INSERT INTO alerts(created_at,source_ip,type,severity,message,action) VALUES(?,?,?,?,?,?)",(now(),ip,kind,severity,message,action)); db.commit(); db.close()
def _auto_release(path, ip):
    """Lift a temporary block whose time has run out; keep an audit trail."""
    stamp=now(); reason="Blokir sementara berakhir otomatis"
    db=get_db(path)
    db.execute("UPDATE blocked_ips SET active=0 WHERE ip=?",(ip,))
    db.execute("INSERT INTO block_history(ip,action,reason,source,timestamp) VALUES(?,?,?,?,?)",(ip,"AUTO_UNBLOCK",reason,"automatic",stamp))
    db.commit(); db.close()
    record_event(path,"ip_unblocked",ip,None,reason)
    create_alert(path,ip,"unblock","low",f"{reason}: IP {ip} dibuka kembali","AUTO-UNBLOCKED")

def get_active_block(path, ip):
    """Return the active block for ip, or None. Expired temporary blocks are released first."""
    db=get_db(path); row=db.execute("SELECT ip,blocked_until,reason FROM blocked_ips WHERE ip=? AND active=1",(ip,)).fetchone(); db.close()
    if not row: return None
    until=row["blocked_until"]
    if until and datetime.fromisoformat(until) <= datetime.now(timezone.utc):
        _auto_release(path, ip); return None
    return {"ip": row["ip"], "blocked_until": until, "reason": row["reason"]}

def is_blocked(path, ip):
    return get_active_block(path, ip) is not None

def expire_temporary_blocks(path):
    """Release every temporary block whose blocked_until has passed."""
    db=get_db(path); rows=db.execute("SELECT ip,blocked_until FROM blocked_ips WHERE active=1 AND blocked_until IS NOT NULL").fetchall(); db.close()
    now_dt=datetime.now(timezone.utc)
    for r in rows:
        if datetime.fromisoformat(r["blocked_until"]) <= now_dt:
            _auto_release(path, r["ip"])
def block_ip(path, ip, reason, source, config, attempts=0, detection_type="manual", blocked_until=None):
    try: ip=validate_ip(ip)
    except ValueError as e: return {"ok":False,"error":str(e)}
    stamp=now(); db=get_db(path)
    db.execute("INSERT INTO blocked_ips(ip,detection_type,failed_attempts,reason,blocked_at,source,active,blocked_until) VALUES(?,?,?,?,?,?,1,?) ON CONFLICT(ip) DO UPDATE SET detection_type=excluded.detection_type,failed_attempts=excluded.failed_attempts,reason=excluded.reason,blocked_at=excluded.blocked_at,source=excluded.source,active=1,blocked_until=excluded.blocked_until",(ip,detection_type,attempts,reason,stamp,source,blocked_until))
    db.execute("INSERT INTO block_history(ip,action,reason,source,timestamp) VALUES(?,?,?,?,?)",(ip,"BLOCK",reason,source,stamp)); db.commit(); db.close()
    record_event(path,"ip_blocked",ip,None,reason); create_alert(path,ip,"auto_block" if source=="automatic" else "manual_block","critical",reason,"BLOCKED")
    # Telegram notification is sent after the block is committed. A notification
    # failure must never undo or interrupt the security action.
    if source == "automatic":
        message = (
            "🚨 MINI-SOC SECURITY ALERT\n\n"
            "Attack: Brute-force detected\n"
            f"Source IP: {ip}\n"
            f"Failed attempts: {attempts}\n"
            f"Threshold: {config.get('FAILED_THRESHOLD', 5)}\n"
            f"Time window: {config.get('WINDOW_SECONDS', 60)} seconds\n\n"
            "Action: IP automatically blocked\n"
            "Status: BLOCKED"
        )
        telegram_result = send_telegram_message(
            config.get("TELEGRAM_BOT_TOKEN", ""),
            config.get("TELEGRAM_CHAT_ID", ""),
            message,
        )
        if telegram_result.get("ok"):
            record_event(path,"telegram_notification_sent",ip,None,"Telegram alert sent successfully")
        else:
            record_event(path,"telegram_notification_failed",ip,None,telegram_result.get("error", "Telegram notification failed"))
    return {"ok":True,"ip":ip,"status":"BLOCKED","timestamp":stamp}
def unblock_ip(path, ip, source, config):
    try: ip=validate_ip(ip)
    except ValueError as e: return {"ok":False,"error":str(e)}
    stamp=now(); db=get_db(path); row=db.execute("SELECT active FROM blocked_ips WHERE ip=?",(ip,)).fetchone()
    if not row or not row[0]: db.close(); return {"ok":False,"error":"IP tidak sedang diblokir"}
    db.execute("UPDATE blocked_ips SET active=0 WHERE ip=?",(ip,)); db.execute("INSERT INTO block_history(ip,action,reason,source,timestamp) VALUES(?,?,?,?,?)",(ip,"UNBLOCK","Manual unblock",source,stamp)); db.commit(); db.close()
    record_event(path,"ip_unblocked",ip,None,"IP dibuka kembali"); create_alert(path,ip,"unblock","medium","IP dibuka kembali","UNBLOCKED")
    return {"ok":True,"ip":ip,"status":"UNBLOCKED","timestamp":stamp}
def process_failed_login(path, ip, username, config, event_type="failed_login", event_message="Failed authentication"):

    try: ip=validate_ip(ip)
    except ValueError: return
    stamp=now(); eid=record_event(path,event_type,ip,username,event_message)
    db=get_db(path); db.execute("INSERT INTO attack_attempts(timestamp,source_ip,username,outcome,event_id) VALUES(?,?,?,?,?)",(stamp,ip,username,"failed",eid))
    cutoff=(datetime.now(timezone.utc)-timedelta(seconds=config["WINDOW_SECONDS"])).isoformat(timespec="seconds")
    count=db.execute("SELECT COUNT(*) FROM attack_attempts WHERE source_ip=? AND timestamp>=?",(ip,cutoff)).fetchone()[0]; db.commit(); db.close()
    create_alert(path,ip,"failed_login","low",f"Failed login terdeteksi untuk akun {username or 'unknown'}", "LOGGED")
    if count>=config["FAILED_THRESHOLD"] and not is_blocked(path,ip):
        create_alert(path,ip,"brute_force","critical",f"Brute-force: {count} kegagalan dalam {config['WINDOW_SECONDS']} detik","AUTO-BLOCK")
        block_ip(path,ip,f"Brute-force terdeteksi: {count} gagal login dalam {config['WINDOW_SECONDS']} detik","automatic",config,count,"brute_force")
