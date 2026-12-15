"""Loopback TLS, second-instance refusal, crash, restart and encrypted restore drill."""
import tempfile,sys,os,subprocess,socket,ssl,httpx,time,secrets,base64,sqlite3
from pathlib import Path
def run():
    with tempfile.TemporaryDirectory(dir='.') as root:
        home=Path(root).resolve()
        crt=str(home/'cert.pem');key=str(home/'tls.key')
        subprocess.run(['openssl','req','-x509','-newkey','rsa:2048','-sha256','-days','1','-nodes','-keyout',key,'-out',crt,'-subj','/CN=localhost','-addext','subjectAltName=IP:127.0.0.1'],stderr=subprocess.DEVNULL,check=True)
        with socket.socket() as sock:
            sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
        url=f'https://127.0.0.1:{port}'
        env=dict(os.environ,EDU_ENV='production',EDU_BIND='127.0.0.1',PUBLIC_ORIGIN=url,EDU_PORT=str(port),EDU_TLS_CERT=crt,EDU_TLS_KEY=key,EDU_HOME=str(home/'data'),COOKIE_SECURE='1',OCR_LANG='eng',REVIEW_POLICY='human',PARENT_PASSWORD=secrets.token_urlsafe(22),STUDENT_PASSWORD=secrets.token_urlsafe(14))
        cmd=[sys.executable,'serve.py']
        with httpx.Client(base_url=url,trust_env=False,verify=ssl.create_default_context(cafile=crt),headers={'X-Edu':'1','origin':url}) as c:
            def boot():
                p=subprocess.Popen(cmd,env=env,stderr=subprocess.PIPE)
                for _ in range(75):
                    if p.poll()!=None:raise RuntimeError(p.stderr.read().decode()[-800:])
                    try:
                        if c.get('/readyz').status_code==200:return p
                    except httpx.TransportError:pass
                    time.sleep(.15)
                p.terminate();p.wait();raise RuntimeError('startup timeout')
            def call(action,**data):
                r=c.post('/api/'+action,json=data)
                assert r.status_code==200,(action,r.status_code,r.text[:140])
                if action=='login':
                    cookie=r.headers['set-cookie'].lower()
                    assert all(x in cookie for x in ('secure','httponly','samesite=strict'))
                return r.content if action=='backup' else r.json()
            def login():call('login',role='parent',password=env['PARENT_PASSWORD'])
            p=boot()
            try:
                clash=subprocess.run(cmd,env=env,capture_output=True,timeout=5)
                assert clash.returncode!=0 and '已有服务' in clash.stderr.decode()
                login()
                state=call('state')
                # Use a legal local schedule at any hour. At night exercise persistence via config.
                call('config',budget=21)
                paper=None
                if not state['rest']:
                    paper=call('start',node='xc-040')
                    call('draft',id=paper['id'],revision=0,writeId='persist',answers=['56'],workings=[''])
                p.kill();p.wait()
                p=boot()
                login()
                after=call('state')
                assert after['config']['budget']==21
                if paper:
                    assert after['run']['items'][0]['answer']=='56'
                    call('submit',id=paper['id'],revision=1,answers=['56'])
                saved=base64.b64encode(call('backup')).decode()
                result=call('check_backup',blob=saved)
                call('config',budget=22)
                r=call('restore',blob=saved,confirm='恢复')
                assert r['report']['digest']==result['digest']
                assert c.post('/api/state',json={}).status_code==401
                login();assert call('state')['config']['budget']==21
                print('TLS, secure session, singleton, SIGKILL restart, backup replay, session invalidation OK')
                print('draft after restart:', 'OK' if paper else 'not run during rest window')
            finally:
                c.close()
                if p.poll() is None:
                    p.terminate()
                    try:p.wait(timeout=12)
                    except subprocess.TimeoutExpired:p.kill();p.wait();raise
if __name__=='__main__':run()
