import threading, time
from pathlib import Path
from .parser import parse_ssh,parse_apache,parse_suricata
from .security import process_failed_login,record_event
class Monitor:
    def __init__(self,app): self.app=app; self.stop_event=threading.Event(); self.thread=None; self.offsets={}
    def start(self):
        if self.thread and self.thread.is_alive(): return
        self.thread=threading.Thread(target=self.run,daemon=True,name="minisoc-log-monitor"); self.thread.start()
    def stop(self): self.stop_event.set()
    def run(self):
        while not self.stop_event.is_set():
            for kind,path in self.app.config["LOG_PATHS"].items(): self.read_new(kind,path)
            self.stop_event.wait(self.app.config["MONITOR_INTERVAL"])
    def read_new(self,kind,path):
        try:
            p=Path(path)
            if not p.is_file(): return
            size=p.stat().st_size; offset=self.offsets.get(str(p),0)
            if size<offset: offset=0
            with p.open("r",errors="replace") as f:
                f.seek(offset)
                for line in f:
                    parsed=parse_ssh(line) if kind=="ssh" else parse_apache(line) if kind=="apache_access" else parse_suricata(line) if kind=="suricata" else None
                    if not parsed: continue
                    if parsed["type"]=="failed_login": process_failed_login(self.app.config["DATABASE_PATH"],parsed["ip"],parsed["username"],self.app.config)
                    else: record_event(self.app.config["DATABASE_PATH"],parsed["type"],parsed.get("ip"),None,parsed.get("message",line.strip()))
                self.offsets[str(p)]=f.tell()
        except (OSError,ValueError): pass
