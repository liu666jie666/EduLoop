"""Actual loopback HTTP smoke test, no access to the household data directory."""
import os,secrets,subprocess,tempfile,time,sys,httpx,socket
with tempfile.TemporaryDirectory(dir='.') as tmp:
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
    pw=secrets.token_urlsafe(20)
    env=dict(os.environ,EDU_HOME=tmp,PARENT_PASSWORD=pw,STUDENT_PASSWORD=secrets.token_urlsafe(10),COOKIE_SECURE='0')
    proc=subprocess.Popen([sys.executable,'-m','uvicorn','service:app','--host','127.0.0.1','--port',str(port),'--no-access-log'],env=env)
    try:
        with httpx.Client(base_url='http://127.0.0.1:'+str(port),headers={'x-edu':'1'},trust_env=False) as c:
            for i in range(50):
                try:
                    assert c.get('/').is_success
                    break
                except httpx.ConnectError:time.sleep(.2)
            assert c.get('/tools.js').is_success
            assert c.get('/app.js').is_success and c.get('/style.css').is_success
            assert c.get('/service.py').status_code==404
            assert c.post('/api/state',json={}).status_code==401
            assert c.post('/api/login',json={'role':'parent','password':pw}).is_success
            assert len(c.post('/api/state',json={}).json()['nodes'])==82
            assert c.post('/api/logout',json={}).is_success
            assert c.post('/api/state',json={}).status_code==401
            print('HTTP smoke passed')
    finally:
        proc.terminate();proc.wait(timeout=10)
