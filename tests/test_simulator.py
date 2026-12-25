import time

def test_simulator_generates_and_detects(client):
    r=client.post('/api/simulate/start',json={"ip":"192.0.2.77","mode":"brute_force","attempts":6,"interval":0.05}); assert r.status_code==200
    time.sleep(.6)
    assert client.get('/api/blocked').json[0]["ip"]=="192.0.2.77"
    assert client.get('/protected?test_ip=192.0.2.77').status_code==403
