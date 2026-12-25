import re, json
SSH_FAIL=re.compile(r"Failed password for (?:invalid user )?(?P<user>\S+) from (?P<ip>[0-9a-fA-F:.]+)")
APACHE_IP=re.compile(r"^(?P<ip>[0-9a-fA-F:.]+) ")
def parse_ssh(line):
    m=SSH_FAIL.search(line)
    return {"type":"failed_login","ip":m.group("ip"),"username":m.group("user")} if m else None
def parse_apache(line):
    m=APACHE_IP.search(line)
    return {"type":"http_access","ip":m.group("ip"),"username":None,"message":line.strip()} if m else None
def parse_suricata(line):
    try: obj=json.loads(line)
    except json.JSONDecodeError: return None
    if obj.get("event_type") not in ("alert","http","flow"): return None
    alert=obj.get("alert",{}); return {"type":"suricata_"+obj.get("event_type","event"),"ip":obj.get("src_ip"),"username":None,"message":alert.get("signature",obj.get("event_type"))}
