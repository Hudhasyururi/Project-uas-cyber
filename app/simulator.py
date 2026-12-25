import threading,time,ipaddress
from .services.security import process_failed_login,record_event
class SimulationManager:
    def __init__(self,app): self.app=app; self.thread=None; self.stop_event=threading.Event(); self.state={"running":False,"generated":0,"message":"Idle"}
    def start(self,data):
        if self.state["running"]: return {"ok":False,"error":"Simulasi sedang berjalan"}
        ip=data.get("ip","127.0.0.1"); mode=data.get("mode","brute_force")
        try: ip=str(ipaddress.ip_address(ip))
        except ValueError: return {"ok":False,"error":"IP tidak valid"}
        try: count=max(1,min(500,int(data.get("attempts",8)))); interval=max(.05,min(2,float(data.get("interval",.15))) )
        except (ValueError,TypeError): return {"ok":False,"error":"Jumlah atau interval tidak valid"}
        if mode not in ("failed_login","brute_force","scan"): return {"ok":False,"error":"Mode tidak dikenal"}
        self.stop_event.clear(); self.state={"running":True,"generated":0,"message":"Simulation running","ip":ip,"mode":mode}
        self.thread=threading.Thread(target=self._run,args=(ip,mode,count,interval),daemon=True); self.thread.start()
        return {"ok":True,"status":"RUNNING","ip":ip,"mode":mode,"attempts":count}
    def _run(self,ip,mode,count,interval):
        try:
            for i in range(count):
                if self.stop_event.is_set(): break
                if mode in ("failed_login","brute_force"):
                    process_failed_login(self.app.config["DATABASE_PATH"],ip,f"lab-user-{i%3+1}",self.app.config)
                else: record_event(self.app.config["DATABASE_PATH"],"directory_scan",ip,None,f"Synthetic local scan probe {i+1}")
                self.state["generated"]+=1; time.sleep(interval)
        finally: self.state["running"]=False; self.state["message"]="Stopped" if self.stop_event.is_set() else "Completed"
    def stop(self): self.stop_event.set(); return {"ok":True,"status":"STOPPING"}
    def status(self): return dict(self.state)
