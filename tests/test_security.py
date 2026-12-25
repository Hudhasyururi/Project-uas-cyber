from app.services.security import process_failed_login,is_blocked,block_ip,unblock_ip

def test_threshold_autoblock(app):
    p=app.config["DATABASE_PATH"]
    for i in range(5): process_failed_login(p,"192.0.2.44","student",app.config)
    assert is_blocked(p,"192.0.2.44")

def test_manual_block_unblock(client,app):
    r=client.post('/api/block',json={"ip":"198.51.100.9","reason":"test"}); assert r.status_code==200
    assert client.get('/protected?test_ip=198.51.100.9').status_code==403
    r=client.post('/api/unblock',json={"ip":"198.51.100.9"}); assert r.status_code==200
    assert client.get('/protected?test_ip=198.51.100.9').status_code==200

def test_invalid_ip(client): assert client.post('/api/block',json={"ip":"not-an-ip"}).status_code==400
