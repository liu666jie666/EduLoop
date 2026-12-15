"""Server-only performance probe with isolated synthetic data."""
import os,tempfile,time,statistics
from pathlib import Path
tmp=tempfile.TemporaryDirectory(dir='.')
os.environ.update(EDU_HOME=tmp.name,PARENT_PASSWORD='benchmark-only',STUDENT_PASSWORD='testing-only',COOKIE_SECURE='0')
from fastapi.testclient import TestClient
import service as s
from storage import put,transaction
T=1797296400
s.clock=lambda:T
c=TestClient(s.app,headers={'x-edu':'1'})
assert c.post('/api/login',json=dict(role='parent',password='benchmark-only')).is_success
with transaction() as db:
    for i in range(10000):
        t=T-900000+i
        put(db,'event',str(i),dict(id=str(i),node='xc-001',qid='b1-0',time=t,start=t,mode='练习',hint=False,closed=True,anchor=None,approved=False,ok=True,exam=0,depth=1,rule='r',graph='g'))
    put(db,'config','main',dict(s.defaults,budget=40))
def timed(action,b):
    start=time.perf_counter()
    r=c.post('/api/'+action,json=b)
    assert r.status_code==200,r.text[:150]
    return time.perf_counter()-start,r.json()
times=[];sub=[]
for i in range(30):
    dt,state=timed('state',{})
    times.append(dt)
    q=next(t for t in state['tasks'] if t['node']!='xc-001')
    _,p=timed('start',{'node':q['node']})
    dt,r=timed('submit',dict(id=p['id'],revision=0,answers=[s.questions[p['items'][0]['qid']]['answer']]))
    sub.append(dt)
for k,v in [('state',times),('submit',sub)]:
    print(k,'n=30 median=%.3fs p95=%.3fs'%(statistics.median(v),sorted(v)[28]))
