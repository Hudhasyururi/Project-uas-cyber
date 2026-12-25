from app.services.parser import parse_ssh,parse_apache,parse_suricata

def test_ssh_failed():
    x=parse_ssh("Dec 9 sshd[1]: Failed password for invalid user demo from 192.0.2.8 port 22 ssh2")
    assert x=={"type":"failed_login","ip":"192.0.2.8","username":"demo"}
def test_ssh_ignores_success(): assert parse_ssh("Accepted password for demo from 192.0.2.8") is None
def test_apache(): assert parse_apache('192.0.2.2 - - [date] "GET / HTTP/1.1" 404 12')["ip"]=="192.0.2.2"
def test_suricata(): assert parse_suricata('{"event_type":"alert","src_ip":"192.0.2.4","alert":{"signature":"test"}}')["ip"]=="192.0.2.4"
