import copy
import operations,storage,sqlite3
import catalog,scheduler,rotation
from contextvars import ContextVar
import os, time, re, json, secrets, subprocess, sys, hmac, collections, threading, io, base64
from datetime import timedelta
from fastapi import FastAPI, Request, Response, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from PIL import Image
from cryptography.fernet import InvalidToken
from storage import ROOT,HOME,init,uid,dump,sha,one,put,allof,snapshot,restore,daily,transaction
from rules import VERSION,DAY,index,check,local,date,blocked,replay,queue,trend
from reviewer import inspect
import scoring,models,dialogue,capture,variants,trials,diagnostics
from curriculum import choose,upgrade,repair_plan,diagnosis_view
from metrics import family_report,weekly_quality

app=FastAPI(docs_url=None,redoc_url=None,openapi_url=None)
pack=json.loads((ROOT/'content/xuchang.json').read_text(encoding='utf8'))
rotation.expand(pack)
graph=index(pack)
nodes,questions,paths,children=graph
current=ContextVar("current_graph",default=graph)
defaults=dict(budget=8,minutes=20,bed=21,wake=7,exam=0,depth=1,rest=6,accepted=False)
clock=lambda:int(time.time())
attempts=collections.defaultdict(list)
lock=threading.Lock()
def must(cond,msg='请求无效',code=422):
    if not cond:raise HTTPException(code,msg)
def required(b,k,maxlen=2000):
    v=b.get(k)
    must(isinstance(v,str) and 0<len(v.strip())<=maxlen,'请检查字段 '+k)
    return v.strip()

@app.middleware('http')
async def guard(request,call_next):
    if request.method=='POST':
        origin=os.getenv('PUBLIC_ORIGIN','').rstrip('/')
        if origin and request.headers.get('origin',origin)!=origin:return Response(status_code=403)
        if request.headers.get('x-edu')!='1' or request.headers.get('sec-fetch-site')=='cross-site':return Response(status_code=403)
        if not request.headers.get('content-length','').isdigit() or int(request.headers['content-length'])>16000000:return Response(status_code=413)
    try:r=await call_next(request)
    except sqlite3.Error:return JSONResponse({'detail':'存储暂不可用，未确认保存，请稍后重试'},503)
    r.headers.update({'Referrer-Policy':'no-referrer','Permissions-Policy':'camera=(), geolocation=(), microphone=(self)','X-Frame-Options':'DENY'})
    if request.url.path in ('/api/logout','/api/restore','/api/delete') and r.status_code==200:
        r.delete_cookie('edu',secure=os.getenv('COOKIE_SECURE','1')=='1',httponly=True,samesite='strict')
        r.headers['Clear-Site-Data']='"cache", "storage"'
    r.headers.update({'Cache-Control':'no-store','X-Content-Type-Options':'nosniff','Content-Security-Policy':"default-src 'self'; media-src 'self' blob:; img-src 'self' blob:; object-src 'none'; frame-ancestors 'none'; base-uri 'none'"})
    return r
@app.get('/')
def home():return FileResponse(ROOT/'static/index.html')
@app.get('/readyz')
def ready():
    try:
        with transaction() as db:
            operations.probe(db,pack['version'])
            catalog.load(db,pack,graph)
        return {'ready':True}
    except Exception:return JSONResponse({'ready':False},503)

@app.get('/{file}')
def static(file:str):
    must(file in ('app.js','tools.js','style.css'),'无此资源',404)
    return FileResponse(ROOT/'static'/file)
@app.post('/api/login')
def login(request:Request,b:dict,response:Response):
    role=b.get('role'); now=clock()
    must(role in ['parent','student'])
    ip=(request.client.host,role)
    with lock:
        attempts[ip]=[t for t in attempts[ip] if now-t<60]
        must(len(attempts[ip])<10,'请稍后重试',429)
        attempts[ip].append(now)
    a=os.environ.get('PARENT_PASSWORD','');s=os.environ.get('STUDENT_PASSWORD','')
    must(len(a)>=12 and len(s)>=8 and a!=s,'请配置两种不同的登录口令',503)
    must(hmac.compare_digest(required(b,'password',128).encode(),(a if role=='parent' else s).encode()),'口令不正确',401)
    with lock:attempts.pop(ip,None)
    token=secrets.token_urlsafe(32)
    with transaction() as db:
        db.execute('DELETE FROM sessions WHERE expires<=? OR token=?',(now,sha(request.cookies.get('edu',''))))
        db.execute('INSERT INTO sessions VALUES(?,?,?)',(sha(token),role,now+(3600 if role=='parent' else 28800)))
    response.set_cookie('edu',token,secure=os.getenv('COOKIE_SECURE','1')=='1',httponly=True,samesite='strict')
    return {'role':role}

def bindings(db):
    return {m['node']:m for m in allof(db,'book') if m['active'] and m['version']==pack['version']}

def eligible(k,book):
    graph=current.get()
    nodes,questions,paths,_=graph
    return all(nodes[a]['scope']!='六下待核' or a in book for a in [k,*paths[k]])

def visible(x):
    nodes,questions,_,_=current.get()
    return x['node'] in nodes and (x['qid'] in questions or x['qid'].startswith(('input-','var-')) or x['node'] in graph[0])

def active_events(db):
    revoked={v['event'] for v in allof(db,'revoke')}
    ledger=allof(db,'event')
    order={e['id']:i for i,e in enumerate(ledger)}
    live=[x for x in ledger if x['id'] not in revoked and visible(x)]
    live.sort(key=lambda e:order[e.get('originalEvent',e['id'])])
    book=bindings(db)
    for e in live:
        if e.get('binding') and any(book.get(k,{}).get('uid')!=v for k,v in e['binding'].items()):
            e['approved']=False
    return live

def debts(db,events):
    # Events are ordered. A successful independent attempt retires exactly its question.
    bad={}
    for e in events:
        if not e['ok'] or e['hint']:bad.setdefault(e['qid'],e)
        else:bad.pop(e['qid'],None)
    return bad

def from_input(db,qid):
    if qid.startswith('var-'):
        variant=one(db,'variant',qid)
        must(variant,'变式已失效')
        return variant
    x=one(db,'inbox',qid[6:])
    must(x and x['status']=='已确认','原题已失效')
    return dict(id=qid,node=x['node'],text=x['text'],answer=x['key'],hint=x['diagnosis'],kind='manual',level=1)

def context(db,now,events=None,papers=None):
    graph=current.get()
    nodes,questions,paths,_=graph
    if events is None:events=active_events(db)
    if papers is None:papers=allof(db,'paper')
    st=replay(graph,events)
    cfg=one(db,'config','main',defaults.copy())
    pending={x['node'] for x in allof(db,'inbox') if x['status']=='待复核' and x.get('node')}
    pending.update(x['node'] for p in papers if p['status']=='待核分' for x in p['items'])
    times=scheduler.plan(st,cfg,now)
    for k in st:
        if k in times:
            st[k]['schedule']=times[k]
            st[k]['due']=times[k]['due']
    tasks=queue(graph,st,now,0,pending)
    book=bindings(db)
    quality=weekly_quality(graph,events,st,now,{k for k in book if eligible(k,book)})
    existing={t['node'] for t in tasks}
    for report in quality.values():
        for k in report['available']:
            if k in existing or ({k}|set(paths[k]))&pending or blocked(k,st,paths):continue
            q=next(x for x in nodes[k]['questions'] if x['id']!=st[k]['last'])
            tasks.append(dict(node=k,qid=q['id'],mode='复测',due=now,rank=4))
    tasks.sort(key=lambda t:(t['rank'],t['due'],t['node']))
    first={}
    for qid,e in debts(db,events).items():first.setdefault(e['node'],qid)
    extra=variants.pending_variants(events,allof(db,'variant'))
    used,last=rotation.history(papers)
    for t in tasks:
        if t['node'] in first:t['qid']=first[t['node']]
        elif t['node'] in extra:
            t['qid']=extra[t['node']]
        else:
            topic=nodes[t['node']]
            options=topic['questions']
            previous=st[t['node']]['last']
            if cfg.get('rotation',True):
                seed=f"{date(now)}/{t['node']}/{previous}"
                t['qid']=rotation.pick(options,used,last,now,seed,previous)['id']
            else:
                core=[q for q in options if not q.get('practice')]
                pos=next((j for j,q in enumerate(core) if q['id']==previous),-1)
                t['qid']=core[(pos+1)%len(core)]['id']
    for t in tasks:
        if times.get(t['node'],{}).get('practiceOnly'):t['mode']='练习'
    return st,cfg,pending,tasks,quality

def rest(now,cfg):
    t=local(now)
    return t.hour>=cfg['bed'] or t.hour<cfg['wake'] or (t.weekday()==cfg['rest'] and t.hour>=12)
def today_usage(papers,now):
    today=[p for p in papers if date(p['start'])==date(now)]
    return sum(len(p['items']) for p in today),sum(min(p['end'],p.get('submitted',now))-p['start'] for p in today),any(p['kind'] in ('周测','模拟','起点测验') for p in today)

def terms(role):
    return dict(host=models.urlparse(os.getenv(role+'_URL','')).hostname,
        model=os.getenv(role+'_MODEL',''),cost=os.getenv(role+'_COST',''),retention=os.getenv(role+'_RETENTION',''))

def service_id(role):
    return sha(dump([role,os.getenv(role+'_URL',''),terms(role)]))

def configured(role):
    if not models.available(role):return False
    if os.getenv('EDU_ENV')=='production':
        info=terms(role)
        return bool(info['cost'].strip() and info['retention'].strip())
    return True

def consented(db,role):
    return configured(role) and one(db,'permission',role)==service_id(role)

def plan_id(db,st,cfg,now):
    return sha(dump([pack['version'],VERSION,catalog.state(db),'points-1',str(date(now)),cfg,st,bindings(db),allof(db,'inbox'),allof(db,'variant')]))

def unlocked(db,fn,*args):
    # Persist an audit round or submitted summary, then release the writer during inference.
    before=db.execute('PRAGMA data_version').fetchone()[0]
    db.commit()
    try:return fn(*args)
    finally:
        db.execute('BEGIN IMMEDIATE')
        if before!=db.execute('PRAGMA data_version').fetchone()[0]:
            raise HTTPException(409,'调用期间档案或权限有变更，已丢弃响应，请刷新')
        if session_end.get() and clock()>=session_end.get():raise HTTPException(401,'请重新登录')

session_end=ContextVar('session_end',default=0)

def audit(db,items,st,now,events):
    graph=current.get()
    nodes,questions,paths,_=graph
    selected={t['node'] for t in items}
    facts={k:dict(color=x['color'],proof=x['proof'],anchor=x['anchor'],ancestors=list(paths[k]),ids=[q['id'] for q in nodes[k]['questions'] if not q.get('practice') or k in selected]) for k,x in st.items()}
    for task in items:
        if task['qid'].startswith(('input-','var-')):
            imported=from_input(db,task['qid'])
            facts[imported['node']]['ids'].append(task['qid'])
    evidence=[e['id'] for e in events if e['ok'] and e['closed'] and not e['hint'] and e['approved'] and e['mode'] in ('复测','周测')]
    metadata={t['qid']:questions.get(t['qid']) or from_input(db,t['qid']) for t in items}
    body=dict(author='scheduler',reviewer='readonly-worker',tasks=items,now=now,map=facts,verified=evidence,criterion='closed+86400+correct')
    batch=uid()
    previous=None
    for rnd in (1,2):
        body['tasks']=[t.copy() for t in items]
        body['blueprint']=[dict(node=t['node'],kind=(questions.get(t['qid']) or metadata[t['qid']])['kind'],level=(questions.get(t['qid']) or metadata[t['qid']])['level']) for t in items]
        expected=inspect(body)
        result={'result':'fail','reasons':['ACCESS / STALE'],'digest':expected['digest']}
        try:
            proc=subprocess.run([sys.executable,'-I',str(ROOT/'reviewer.py')],input=dump(body).encode(),capture_output=True,timeout=3,check=True,env={'PYTHONUTF8':'1'})
            if json.loads(proc.stdout)==expected:result=expected
        except (subprocess.SubprocessError,OSError,ValueError):pass
        policy=os.getenv('REVIEW_POLICY','human')
        if (result['result']=='pass' or body.get('hardStop')) and policy=='agent':
            if not consented(db,'REVIEW'):
                result={**expected,'result':'fail','reasons':['ACCESS / 未授权审核模型']}
            else:
                try:
                    reasons=unlocked(db,models.review,body)
                    if body.get('hardStop'):reasons=body['priorDenial']
                    if reasons:result={**expected,'result':'fail','reasons':reasons}
                except (HTTPException,sqlite3.Error):raise
                except Exception:
                    result={**expected,'result':'fail','reasons':['ACCESS / 模型中断或返回格式错误']}
        ident=uid()
        put(db,'audit',ident,dict(id=ident,batch=batch,previous=previous,round=rnd,time=now,tasks=items,policy=policy,**result))
        if result['result']=='pass':return ident
        previous=ident
        if rnd==1 and policy=='agent':
            reasons=result['reasons']
            seen={i['qid'] for p in allof(db,'paper') if p['start']>now-7*DAY for i in p['items']}
            revised=repair_plan(items,reasons,nodes,questions,seen)
            if revised:items[:]=revised
            elif any(r.startswith('ITEM:') for r in reasons):break
            elif reasons!=['ACCESS / 模型中断或返回格式错误'] and reasons!=['ACCESS / STALE']:
                # Bind even a repeated refusal to a fresh preflight. An unsafe original cannot pass.
                body['priorDenial']=reasons
                body['hardStop']=True
    return None

def event(db,p,item,ok,now,cfg,reason=''):
    graph=current.get()
    nodes,questions,paths,_=graph
    book=bindings(db)
    related=[item['node'],*paths[item['node']]]
    e=dict(binding={k:book[k]['uid'] for k in related if k in book},id=p['id']+'-'+item['node'],node=item['node'],qid=item['qid'],start=p['start'],time=now,
        anchor=item['anchor'],mode=item['mode'],closed=p['closed'],hint=item.get('hint',False),ok=ok,depth=cfg['depth'],
        exam=cfg['exam'],graph=nodes[item['node']].get('extension',pack['version']),rule=VERSION,approved=cfg['accepted'] and p.get('verified',False) and eligible(item['node'],book) and item.get('eligible',True),reason=reason)
    if item.get('scoreVersion'):
        e.update(scoreVersion=item['scoreVersion'],keyId=item['keyId'],gradedBy='家长' if item.get('marks') else '规则',
                 confirmedBy='家长' if p.get('status')=='待核分' else '规则',marks=item.get('marks'))
    must(not one(db,'event',e['id']),'重复事件',409)
    put(db,'event',e['id'],e)
    item['event']=e['id']
def settle(db,p,now,cfg):
    for x in p['items']:event(db,p,x,x['ok'],now,cfg,x.get('diagnosis',''))
    p.update(status='已完成',finished=now)
    put(db,'paper',p['id'],p)
def submit(db,p,now,cfg):
    graph=current.get()
    nodes,questions,paths,_=graph
    p['submitted']=now
    if now>p['end']+30:
        p['verified']=False
        p['interruption']='超过交卷时刻 30 秒才重新连接，按练习记录'
    for x in p['items']:
        q=x.get('original') or questions[x['qid']]
        result=check(q,x.get('answer',''))
        x['ok']=scoring.evaluate(x,q,result) if x.get('scoreVersion') else result
    if any(x['ok'] is not True or x.get('hint') for x in p['items']) or p['kind']=='周测':
        p['status']='待核分';put(db,'paper',p['id'],p)
    else:settle(db,p,now,cfg)
def exposed(p,parent=False):
    graph=current.get()
    nodes,questions,paths,_=graph
    if not p:return None
    out={**p,'items':[]}
    for item in p['items']:
        q=item.get('original') or questions[item['qid']]
        x=dict(**{k:v for k,v in item.items() if k not in ('original','keyId')},text=q['text'],type=q['kind'],name=item.get('topicName') or nodes[item['node']]['name'])
        if p['status']!='作答中' or x.get('hint'):x['hintText']=q['hint']
        if p['status']!='作答中':
            x['key']=q['answer']
            if 'keyId' in item:x['keyId']=item['keyId']
        out['items'].append(x)
    if p['kind']=='模拟' and p['status']=='已完成' and not p.get('revoked'):
        result={}
        for i,x in enumerate(p['items']):
            subject=nodes[x['node']]['subject']
            row=result.setdefault(subject,dict(correct=0,total=0,wrong=[]))
            row['total']+=1
            if x['ok']:row['correct']+=1
            else:row['wrong'].append(i)
        out['breakdown']=dict(subjects=result,correct=sum(r['correct'] for r in result.values()),total=len(p['items']))
    return out
def week_choices(st,tasks,now,subject,book=None):
    choices=[t for t in tasks if t['node'] in nodes and eligible(t['node'],book or {}) and t['qid'] in questions and t['mode']=='复测' and nodes[t['node']]['subject']==subject]
    return choices

def make_week(st,tasks,now,subject,book=None):
    start=date(now)-timedelta(days=date(now).weekday())
    choices=week_choices(st,tasks,now,subject,book)
    # Match both recency and difficulty quotas by backtracking over six slots.
    bins=collections.defaultdict(list)
    for x in choices:
        bins[questions[x['qid']]['level'],date(st[x['node']]['anchor'])>=start].append(x)
    for a in range(3):
        for b in range(3):
            c=3-a-b
            if not 0<=c<=2:continue
            picks=[]
            for level,n in enumerate((a,b,c),1):
                picks+=bins[level,True][:n]+bins[level,False][:2-n]
            if len(picks)==6:return [{**x,'mode':'周测'} for x in picks]
    return []
def exam_plan(db,subject,now,cfg,papers,st,tasks,book,running):
    today=date(now)
    monday=today-timedelta(days=today.weekday())
    todays=[p for p in papers if date(p['start'])==today]
    def same(p):
        return nodes[p['items'][0]['node']]['subject']==subject
    def taken(kind):
        return any(p['kind']==kind and same(p) and not p.get('revoked')
                   and monday<=date(p['start'])<=today for p in papers)
    common=''
    if running:common='请先交完当前试卷'
    elif any(p['kind'] in ('专项','模拟') for p in todays):
        common='今天已开专项或模拟，请另选一天，开题前先测验'
    elif rest(now,cfg):common='当前是休息时间，请在可用时段开考'
    elif (12 if today.weekday()==cfg['rest'] else cfg['bed'])*3600-(local(now).hour*3600+local(now).minute*60+local(now).second)<600:
        common='距休息不足 10 分钟，请另选时段'
    reason=common
    if taken('周测'):reason='本周该科已测，请下周再安排'
    elif any(p['kind']!='周测' or same(p) for p in todays) and not reason:
        reason='今天已开其他测验或同科试卷，请另选一天'
    # Formal tests use the original blueprint, independently of randomized practice.
    core=[]
    for t in tasks:
        k=t['node']
        if k not in nodes or t['qid'] not in questions or nodes[k]['subject']!=subject:continue
        bank=[q for q in nodes[k]['questions'] if not q.get('practice')]
        q=next(q for q in bank if q['id']!=st[k]['last'])
        core.append(dict(t,qid=q['id']))
    choices=week_choices(st,core,now,subject,book)
    fresh=sum(date(st[t['node']]['anchor'])>=monday for t in choices)
    old=len(choices)-fresh
    levels=[sum(questions[t['qid']]['level']==level for t in choices) for level in (1,2,3)]
    weekly=make_week(st,core,now,subject,book)
    if not weekly and not reason:
        reason='本周和往周各需 3 个到期主题，请分天练习，完成核分后再看' if min(old,fresh)<3 else '难度配比不足，基础、应用、迁移各需 2 题，且本周和往周各 3 题'
    base=[]
    for level in (1,2,3):
        group=[dict(t,mode='练习') for t in core if t['node'] in nodes and nodes[t['node']]['scope']=='综合'
               and nodes[t['node']]['subject']==subject and t['qid'] in questions
               and nodes[t['node']]['questions'][0]['level']==level and t['rank']>=2]
        base.extend(group[:2])
    why=common
    if taken('起点测验'):why='本周已做过起点测验'
    elif not why and any(p['kind']!='起点测验' or same(p) for p in todays):why='请另选一天做起点测验'
    elif not why and len(base)!=6:why='可用综合主题不足，请先核分或补练'
    grant=one(db,'week',str(today)+subject,{}).get('approved',False)
    future=one(db,'week','next-'+subject,{}).get('day','')
    info=dict(reason=reason,approved=grant or future==str(today),scheduled=future if future>str(today) else '',
              fresh=fresh,old=old,levels=levels,baselineReason=why)
    return info,weekly,base

def weekly_review(db,papers,now):
    monday=date(now)-timedelta(days=date(now).weekday())
    start=monday-timedelta(days=7)
    record=one(db,'weekly_review',str(start))
    selected=[p for p in papers if start<=date(p['start'])<monday]
    signature=sha(dump([(p['id'],one(db,'audit',p.get('audit','')),p.get('revoked'),[(x.get('event'),x.get('mode'),x['qid'],x['node']) for x in p['items']]) for p in selected]))
    if record and record['signature']==signature:return record
    issues=[]
    for p in selected:
        review=one(db,'audit',p.get('audit',''))
        plan=[(x['node'],x['qid'],x.get('mode')) for x in p['items']]
        if not review or review.get('result')!='pass' or [(x.get('node'),x.get('qid'),x.get('mode')) for x in review.get('tasks',[])]!=plan:
            issues.append(dict(paper=p['id'],reason='原审核缺失或计划不一致'))
        if p.get('revoked') or p['status']!='已完成':issues.append(dict(paper=p['id'],reason='存在撤销或未完成核分'))
    report=dict(start=str(start),time=now,papers=len(selected),tasks=sum(len(p['items']) for p in selected),issues=issues,signature=signature)
    if selected:
        daily(db)
        put(db,'weekly_review',str(start),report)
    return report

def history_rows(papers,offset=0):
    return [dict(id=p['id'],kind=p['kind'],status=p['status'],start=p['start'],count=len(p['items']),
            correct=sum(x.get('ok') is True for x in p['items']),revoked=p.get('revoked',False)) for p in papers[::-1][offset:offset+50]]

def reports(papers):
    out={}
    for subject in ('数学','英语'):
        weekly={}
        for p in papers:
            if p['kind']!='周测' or p['status']!='已完成' or not p['closed'] or not p.get('verified') or p.get('revoked'):continue
            if nodes[p['items'][0]['node']]['subject']!=subject:continue
            day=date(p['start']);week=day.toordinal()-day.weekday()
            weekly.setdefault(week,sum(i['ok'] for i in p['items'])/6)
        pairs=sorted(weekly.items())
        baseline=round(100*(pairs[-1][1]-pairs[0][1]),1) if len(pairs)>=2 else None
        rising=len(pairs)>=3 and pairs[-1][0]-pairs[-3][0]==14 and pairs[-3][1]<pairs[-2][1]<pairs[-1][1]
        out[subject]=dict(delta=baseline,rising=rising,scores=[dict(day=str(date(0).fromordinal(w)),correct=round(s*6)) for w,s in pairs],change=trend(pairs))
    return out

def ocr(b):
    raw=base64.b64decode(required(b,'image',14500000),validate=True)
    must(len(raw)<=10485760,'图片超过 10 MB')
    return capture.extract(raw)

def diagnosis(b):
    step=required(b,'step');rule=required(b,'rule')
    must(not any(t in step+rule for t in ('粗心','不认真','马虎')),'请写可核实的首错步骤和缺失规则')
    return step+' ｜ '+rule

def dispatch(db,action,b,role,now):
    token=current.set(catalog.load(db,pack,graph) if action not in ('restore','delete','backup') else graph)
    try:return handle(db,action,b,role,now)
    finally:current.reset(token)

def replay_digest(db,now):
    token=current.set(catalog.load(db,pack,graph))
    try:
        events=active_events(db)
        st,cfg,pending,tasks,_=context(db,now,events)
        for p in allof(db,'paper'):
            if p['status'] not in ('已完成','待核分','作答中'):raise ValueError()
            exposed(p)
        status=[(k,x['color'],x['anchor'],x['due'],x['proof']) for k,x in st.items()]
        return dict(events=len(events),green=sum(x['color']=='绿' for x in st.values()),tasks=len(tasks),
                    digest=sha(dump([status,sorted(pending),tasks,cfg])))
    finally:current.reset(token)

def backup_check(blob,now):
    data=storage.decode(blob)
    with storage.staging(data) as tmp:
        version=one(tmp,'meta','pack')
        must(version in (pack['version'],'xc-2026-12.1'),'备份题库版本不符')
        report=replay_digest(tmp,now)
        report.update(version=version,created=data.get('created'),rows=len(data['rows']))
        return data,report

def handle(db,action,b,role,now):
    graph=current.get()
    nodes,questions,paths,_=graph
    parent=role=='parent'
    if action in ('amend','check_backup','catalog','trial','batch','variant','book','authorize','permission','config','photo','inbox','confirm','grade','revoke','daily','backup','restore','audit','delete','approve_week','legacy','trace'):
        must(parent,'需要家长身份',403)
    if action=='permission':
        daily(db)
        r=b['role'];must(r in ('REVIEW','ENGLISH','VOICE'))
        must(type(b['on']) is bool and (not b['on'] or configured(r)),'请先配置模型、费用与保留说明')
        put(db,'permission',r,service_id(r) if b['on'] is True else False)
        put(db,'consent',uid(),dict(time=now,role=r,on=b['on'] is True,**terms(r)))
        return {'ok':True}
    if action=='backup':
        must(upgrade(db,pack),'请先迁移课程')
        return Response(snapshot(db),media_type='application/octet-stream')
    if action in ('restore','check_backup'):
        blob=base64.b64decode(b['blob'],validate=True)
        try:data,report=backup_check(blob,now)
        except (sqlite3.Error,InvalidToken,ValueError,KeyError,TypeError,IndexError,AttributeError):
            raise HTTPException(422,'备份损坏、密钥错误或无法重放，当前数据已保留')
        if action=='check_backup':return report
        must(b.get('confirm')=='恢复')
        must(not db.execute("SELECT 1 FROM objects WHERE kind='paper' AND json_extract(body,'$.status')='作答中'").fetchone(),'请先结束当前作答')
        if one(db,'meta','pack'):storage.atomic_write(HOME/'before-restore.bin',snapshot(db))
        storage.replace_rows(db,data)
        db.execute("DELETE FROM objects WHERE kind IN ('permission','plans','week')")
        must(upgrade(db,pack),'备份题库版本不符')
        restored=replay_digest(db,now)
        must(all(report[k]==v for k,v in restored.items()),'恢复前后证据不一致，已回滚')
        return {'logout':True,'report':report}
    if action=='delete':
        must(b.get('confirm')=='删除全部记录')
        db.execute('DELETE FROM objects');db.execute('DELETE FROM sessions')
        for f in [*HOME.glob('*.snapshot'),HOME/'before-upgrade.bin',HOME/'v04-before-upgrade.bin',HOME/'before-restore.bin',HOME/'before-upgrade.pack']:
            f.unlink(missing_ok=True)
        return {'logout':True}
    if action in ('amend','trial','batch','variant','book','submit','hint','draft','grade','start','confirm','revoke','inbox','daily','config','chat','approve_week','legacy'):daily(db)
    must(upgrade(db,pack),'课程版本不兼容，请先迁移',409)
    must(one(db,'meta','pack')==pack['version'],'课程版本已变，请先迁移',409)
    if action=='catalog':return catalog.operate(db,b,pack,now)
    if action in ('draft','paper','hint','submit','grade'):
        rec=db.execute("SELECT body FROM objects WHERE kind='paper' AND json_extract(body,'$.status')='作答中' LIMIT 1").fetchone()
        running=json.loads(rec[0]) if rec else None
    else:
        papers=allof(db,'paper')
        running=next((p for p in papers if p['status']=='作答中'),None)
    if running and now>=running['end']:
        daily(db)
        submit(db,running,now,one(db,'config','main',defaults))
        running=None
        if action not in ('state','submit','paper'):
            return JSONResponse({'detail':'上次练习已到时交卷，请刷新'},status_code=409)
    if action in ('draft','paper','hint','submit','grade'):
        return paper_action(db,action,b,running,now,one(db,'config','main',defaults))
    events=active_events(db)
    st,cfg,pending,tasks,quality=context(db,now,events,papers)
    book=bindings(db)
    active=one(db,'trial','active')
    if action=='trial':
        must(not running,'请先交卷')
        if b['op']=='start':
            must(not active and b['subject'] in ('数学','英语'),'已有进行中的调整或科目无效')
            try:change=trials.begin(papers,nodes,b['subject'],now,cfg,b.get('minutes'))
            except ValueError as e:raise HTTPException(422,str(e))
            change['id']=uid()
            cfg['minutes']=change['after']
            put(db,'trial','active',change)
        else:
            must(active and active['id']==b.get('id') and b['op'] in ('undo','keep'),'没有对应的进行中调整',409)
            result=trials.assess(active,papers,nodes,now)
            if b['op']=='keep':
                must(now>=active['until'] and None not in result['scores'] and '失效' not in result['status'],'需要完成两周可比测验')
            else:cfg['minutes']=active['before']
            change=dict(result,ended=now,decision=b['op'])
            put(db,'trial','active',None)
        put(db,'trial_history',change['id'],change)
        put(db,'config','main',cfg)
        return change
    if action=='book':
        k=b['node']
        must(k in nodes and nodes[k]['scope']=='六下待核' and not running and not pending,'请先完成作答和待复核项目')
        must(b['version']==pack['version'] and b['previous']==book.get(k,{}).get('uid',''),'教材记录已更新，请刷新',409)
        active=b.get('active') is True
        record=dict(node=k,version=pack['version'],time=now,uid=uid(),active=active)
        if active:
            record.update(edition=required(b,'edition',100),unit=required(b,'unit',100),page=required(b,'page',40))
        put(db,'bookhistory',record['uid'],record)
        return put(db,'book',k,record)
    day=str(date(now))
    count,seconds,special=today_usage(papers,now)
    policy=os.getenv('REVIEW_POLICY','human')
    must(policy in ('human','agent'),'审核方式未配置',503)
    tests={sub:exam_plan(db,sub,now,cfg,papers,st,tasks,book,running) for sub in ('数学','英语')} if action in ('start','state','authorize') else {}
    reviewed=tasks+[t for info,weekly,_ in tests.values() for t in weekly]
    signature=sha(plan_id(db,st,cfg,now)+dump([(t['node'],t['qid'],t['mode']) for t in reviewed]))
    approved=one(db,'plans',day,{})
    allowed=approved.get('signature')==signature
    if action=='authorize':
        daily(db)
        must(b['signature']==signature and b.get('confirm') is True,'状态改变，请重新核对队列',409)
        return put(db,'plans',day,dict(signature=signature,time=now,ids=[t['qid'] for t in reviewed]))
    if action=='history':
        offset=b.get('offset',0)
        must(type(offset) is int and 0<=offset<=len(papers))
        return dict(total=len(papers),items=history_rows(papers,offset))
    if action=='state':
        wrong={}
        for p in papers:
            if p['status']!='已完成':continue
            for x in p['items']:
                if x.get('void') or not visible(x):continue
                if x['ok'] and not x.get('hint'):wrong.pop(x['qid'],None)
                else:wrong[x['qid']]=dict(node=x['node'],text=(x.get('original') or questions[x['qid']])['text'],diagnosis=x.get('diagnosis',''))
        for qid,e in debts(db,events).items():
            if qid.startswith('input-'):
                q=from_input(db,qid)
                wrong[qid]=dict(text=q['text'],node=q['node'],diagnosis=q['hint'])
        result=dict(voiceWav=models.hy_voice(),voice=consented(db,'VOICE'),quality=quality,packVersion=pack['version'],diagnostics=diagnosis_view(events,nodes,st,paths),authorized=allowed,policy=os.getenv('REVIEW_POLICY','human'),role=role,now=now,date=day,config=cfg,usage=[count,seconds],rest=rest(now,cfg),pending=list(pending),
            nodes=[dict(id=k,name=n['name'],extension=n.get('extension'),goal=n.get('goal'),unit=n.get('unit'),textbook=n.get('textbook'),eligible=eligible(k,book),questionCount=len(n['questions']) if cfg.get('rotation',True) else sum(not q.get('practice') for q in n['questions']),subject=n['subject'],scope=n['scope'],parents=n['parents'],**st[k],blocks=blocked(k,st,paths)) for k,n in nodes.items()],
            tasks=[dict(node=t['node'],level=(questions.get(t['qid']) or from_input(db,t['qid']))['level'],variant=t['qid'].startswith('var-'),mode=t['mode'],rank=t['rank']) for t in tasks],
            run=exposed(running),wrong=list(wrong.values()),report=reports(papers),scenes=dialogue.prompts(),chats={k:one(db,'chat',day if k=='yesterday' else day+'-'+k,{}) for k in dialogue.SCENES},
            history=history_rows(papers),historyTotal=len(papers))
        result['exams']={k:v[0] for k,v in tests.items()}
        result['special']=special
        result['practiceStop']=('今天已安排测验，专项请另选一天' if special else
            '今天训练已达上限，明天再继续' if count>=cfg['budget'] or seconds>=cfg['minutes']*60 else '')
        result['bankSize']=len(questions) if cfg.get('rotation',True) else sum(not q.get('practice') for q in questions.values())
        if parent:result.update(weeklyReview=weekly_review(db,papers,now),scheduleHistory=allof(db,'reschedule')[-5:][::-1],catalog=catalog.summary(db),health=diagnostics.health(db),trial=trials.assess(active,papers,nodes,now),trialHistory=allof(db,'trial_history')[-8:][::-1],variants=variants.candidates(events,allof(db,'variant'),questions),savedVariants=allof(db,'variant')[-50:],book=book,family=family_report(now,allof(db,'daily'),events,papers),signature=signature,proposals=[dict(**t,text=(questions.get(t['qid']) or from_input(db,t['qid']))['text']) for t in reviewed],permissions={r:dict(on=consented(db,r),configured=configured(r),**terms(r)) for r in ['REVIEW','ENGLISH','VOICE']},inbox=sorted(allof(db,'inbox'),key=lambda x:(x['status']!='待复核',-x['time']))[:100],reviews=[exposed(p,True) for p in papers if p['status']=='待核分'],
            audits=allof(db,'audit')[-12:][::-1],days=allof(db,'daily')[-28:][::-1],legacy=one(db,'legacy','summary',{}))
        return result
    if action=='trace':
        trace=[];replay(graph,events,trace)
        return dict(corrections=allof(db,'correction'),archived=[e for e in allof(db,'event') if not visible(e)],bookHistory=allof(db,'bookhistory'),log=trace,events=events,revocations=allof(db,'revoke'))
    if action=='legacy':
        obj=b['archive']
        must(obj.get('v')==2 and isinstance(obj['log'],list),'需要 v0.2 / 0.3 JSON 备份')
        put(db,'legacy','raw',obj)
        return put(db,'legacy','summary',dict(rounds=len(obj['log']),time=now))
    if action=='config':
        must(not running,'请交卷后更改设置',409)
        must(not active,'请先结束单变量观察，避免同时更改训练设置',409)
        previous=cfg.copy()
        must(isinstance(b.get('reason',''),str),'请核对改期原因')
        for k,lo,hi in [('studyStart',5,22),('budget',1,40),('minutes',5,120),('bed',18,23),('wake',5,12),('depth',1,2),('rest',0,6),('exam',0,4102444800)]:
            if k in b:
                must(type(b[k])==int and lo<=b[k]<=hi,'配置值越界 '+k)
                cfg[k]=b[k]
        must(cfg['wake']<=cfg.get('studyStart',cfg['wake'])<cfg['bed'],'可用时段应在起床与停止时间之间')
        if any(previous.get(k)!=cfg.get(k) for k in ('exam','wake','bed','rest','studyStart')):
            put(db,'reschedule',uid(),dict(time=now,before=previous,after=cfg,reason=(b.get('reason') or '家庭调整考试或可用时段')[:160],
                previous=scheduler.plan(replay(graph,events),previous,now),updated=scheduler.plan(replay(graph,events),cfg,now)))
        if 'rotation' in b:
            must(type(b['rotation']) is bool)
            cfg['rotation']=b['rotation']
        if 'accepted' in b:cfg['accepted']=b['accepted'] is True
        return put(db,'config','main',cfg)
    if action=='daily':
        for k,a,z in [('sleep',0,24),('fatigue',1,5),('blocks',0,48)]:
            must(type(b[k]) in (float,int) and a<=b[k]<=z)
        must(re.fullmatch(r'([01]\d|2[0-3]):[0-5]\d',b['wake']))
        return put(db,'daily',day,dict(day=day,wake=b['wake'],sleep=b['sleep'],fatigue=b['fatigue'],blocks=b['blocks'],
            plan=required(b,'plan'),confirmed=b.get('confirmed') is True,executed=b.get('executed') is True))
    if action=='chat':
        must(not running and not rest(now,cfg),'作答中或休息时暂停对话')
        scene=b.get('scene','yesterday')
        must(scene in dialogue.SCENES,'对话情境不存在')
        key=day if scene=='yesterday' else day+'-'+scene
        c=one(db,'chat',key,dict(turns=[]))
        msg=required(b,'text')
        must(b.get('version',c.get('version',0))==c.get('version',0),'对话已更新，请刷新',409)
        if len(c['turns'])<2:
            must(re.search('[A-Za-z]',msg),'请先用英文作答')
            c['turns'].append(msg)
            if len(c['turns'])==1:c['question']=dialogue.followup(scene,msg)
        elif not c.get('summary'):
            c.update(summary=msg,time=now,scene=scene)
            c['feedback']=dialogue.feedback(scene,c['turns'])
            c['version']=c.get('version',0)+1
            put(db,'chat',key,c)
            if consented(db,'ENGLISH'):
                try:
                    c['feedback']=unlocked(db,models.english,c);c['model']=True
                except (HTTPException,sqlite3.Error):raise
                except Exception:c['feedback']='模型未返回，使用本地反馈。'+c['feedback']
            c['feedbackAt']=clock()
            return put(db,'chat',key,c)
        else:
            must(re.search('[A-Za-z]',msg),'请用英文改写')
            c['rewrite']=msg
        c['version']=c.get('version',0)+1
        return put(db,'chat',key,c)
    if action=='variant':
        must(not running,'请先交卷')
        existing=one(db,'variant',b['id'])
        if existing:return existing
        options=variants.candidates(events,allof(db,'variant'),questions)
        selected=next((q for q in options if q['id']==b['id']),None)
        must(selected and b.get('verified') is True,'建议已更新，请重新核题',409)
        selected.pop('reason')
        return put(db,'variant',selected['id'],dict(**selected,approvedAt=now))
    if action in ('batch','inbox'):
        must(not running,'请交卷后导入',409)
        source=required(b,'source',160)
        rows=b['rows'] if action=='batch' else [b]
        must(isinstance(rows,list) and 0<len(rows)<=100,'每次选择 1 至 100 题')
        results=[]
        for r in rows:
            part=required(r,'part',60)
            must('|' not in source+part,'请勿使用竖线作为编号')
            ident=sha(source+'|'+part)
            original=required(r,'text')
            answer=r.get('answer','')
            must(isinstance(answer,str) and len(answer)<=2000)
            saved=one(db,'inbox',ident)
            working=r.get('working','')
            must(isinstance(working,str) and len(working)<=2000)
            fingerprint=sha(dump([original,answer]+([working] if working else [])))
            if saved:
                same=saved.get('fingerprint',sha(dump([saved['text'],saved['answer']])))==fingerprint
                must(same,'第 '+part+' 题与已有内容冲突，本批未写入。已存：'+saved['text'][:80]+' ｜ 新录：'+original[:80],409)
                results.append(saved if action=='inbox' else dict(**saved,duplicate=True));continue
            results.append(put(db,'inbox',ident,dict(id=ident,part=part,source=source,text=original,answer=answer,working=working,fingerprint=fingerprint,
                node=r.get('node') if r.get('node') in nodes else None,time=now,status='待复核')))
        return results[0] if action=='inbox' else dict(added=sum(not r.get('duplicate') for r in results),duplicates=sum(bool(r.get('duplicate')) for r in results))
    if action=='confirm':
        x=one(db,'inbox',b['id']);must(x and x['status']=='待复核')
        if b.get('discard'):x['status']='已排除'
        else:
            must(not running,'有正在进行的练习，请先交卷',409)
            k=b['node'];must(k in nodes)
            working=b.get('working',x.get('working',''))
            must(isinstance(working,str) and len(working)<=2000)
            x.update(working=working,node=k,answer=required(b,'answer'),text=required(b,'text'),key=required(b,'key'),diagnosis=diagnosis(b),status='已确认')
            event(db,dict(id=x['id'],start=now,closed=False),dict(node=k,qid='input-'+x['id'],anchor=st[k]['anchor'],mode='录入'),False,now,cfg,x['diagnosis'])
        return put(db,'inbox',x['id'],x)
    if action=='approve_week':
        must(b['subject'] in ('数学','英语'))
        sub=b['subject']
        if 'schedule' in b:
            value=b['schedule']
            must(isinstance(value,str))
            if one(db,'week','next-'+sub,{}).get('day')==day:
                put(db,'week',day+sub,dict(approved=True))
            if value:
                target=date(now).fromisoformat(value)
                must(str(target)==value and date(now)<target<=date(now)+timedelta(days=28),'请选择未来 28 天内的日期')
            return put(db,'week','next-'+sub,dict(day=value))
        on=b.get('on',True)
        must(type(on) is bool)
        if not on and one(db,'week','next-'+sub,{}).get('day')==day:
            put(db,'week','next-'+sub,dict(day=''))
        return put(db,'week',day+sub,dict(approved=on))
    if action=='start':
        must(not b.get('kind') or b['kind'] in ['专项','模拟','周测','起点测验'])
        must(not running,'已有进行中的练习',409)
        must(all(e['time']<=now for e in events),'服务器时间异常，请核对后重试',409)
        must(not rest(now,cfg),'处于家庭休息时间')
        kind=b.get('kind','专项');must(kind in ('专项','模拟','周测','起点测验'))
        minutes=cfg['minutes'];limited=False
        if kind=='专项':
            must(not special,'今天已安排测验，专项请另选一天')
            must(count<cfg['budget'] and seconds<minutes*60,'今日预算已用完')
            found=next((t for t in tasks if t['node']==b['node']),None)
            must(found,'当前节点未到期、待核分或前置受阻',409)
            items=[found];limit=minutes*60-seconds
        elif kind=='模拟':
            must(count==0 and b.get('approved') is True and parent,'须家长确认，模拟替代当日训练')
            must(b['form'] in ('A','B'))
            items=[];limit=1800
            recent={i['qid'] for p in papers if p['start']>now-7*DAY for i in p['items']}
            for k,n in nodes.items():
                if n.get('extension') or n['scope']!='综合' or not k.startswith('xc-'):continue
                must(not blocked(k,st,paths) and not ({k}|set(paths[k]))&pending,'模拟卷存在受阻或待复核节点')
                q=choose(n,b['form'],recent)
                if q['id'] in recent:limited=True
                items.append(dict(node=k,qid=q['id'],mode='模拟'))
            must(len(items)==20)
        else:
            subject=b['subject']
            must(subject in tests,'请选择数学或英语')
            info,weekly,baseline=tests[subject]
            limit=600
            if kind=='起点测验':
                must(parent and b.get('approved') is True,'请家长确认起点测验',403)
                must(b.get('closed') is True,'请先勾选闭卷独立作答')
                must(not info['baselineReason'],info['baselineReason'])
                items=baseline
            else:
                must(info['approved'] and b.get('closed') is True,'需要家长当日授权及闭卷声明')
                must(not info['reason'],info['reason'])
                items=weekly
        until=int(local(now).replace(hour=12 if local(now).weekday()==cfg['rest'] else cfg['bed'],minute=0,second=0).timestamp())
        must(now+limit<=until or kind=='专项','时间不足，请另选时段')
        if policy=='human' and not parent:
            must(allowed and all(t['qid'] in approved['ids'] for t in items),'请家长在复核页确认今日最新队列',409)
        approval=audit(db,items,st,now,events)
        if not approval:return JSONResponse({'detail':'审核未通过，请家长检查审核记录'},status_code=409)
        opened=clock()
        must(now<=opened<until and date(now)==date(opened) and (kind=='专项' or opened+limit<=until),'审核期间可用时间已变化，请重新开题',409)
        now=opened
        p=dict(id=uid(),kind=kind,form=b['form'] if kind=='模拟' else None,closed=b.get('closed') is True,start=now,end=min(until,now+limit),status='作答中',audit=approval,
               verified=cfg['accepted'] and kind!='起点测验',limited=limited,revision=0,items=[dict(**i,eligible=eligible(i['node'],book),anchor=st[i['node']]['anchor'],answer='') for i in items])
        for x in p['items']:
            q=questions.get(x['qid']) or from_input(db,x['qid'])
            x.update(scoring.prepare(q,nodes[x['node']]['subject']))
            x.update(topicName=nodes[x['node']]['name'],edition=nodes[x['node']].get('extension',pack['version']),original=q,keyId=sha(dump([q['id'],q['kind'],q['answer'],q.get('matching',{}),x['rubric'],x['scoreVersion']])))
        put(db,'paper',p['id'],p)
        return exposed(p)
    if action=='amend':
        must(not running,'请先交卷')
        eid=required(b,'event',160)
        previous=one(db,'event',eid)
        must(previous and not one(db,'revoke',eid) and visible(previous),'该项已变更或未启用',409)
        paper=one(db,'paper',b['id'])
        must(paper and paper['status']=='已完成' and not paper.get('revoked'),'仅可重新核对完整作答')
        x=next((v for v in paper['items'] if v.get('event')==eid),None)
        must(x and x.get('marks') and x.get('scoreVersion')=='points-1','仅支持按原评分点重新核分')
        original=copy.deepcopy(x)
        mark=b['mark']
        try:ok=scoring.grade(x,mark)
        except ValueError as exc:raise HTTPException(422,str(exc))
        for field in ('diagnosis','firstError','missingRule'):x.pop(field,None)
        if not ok or x.get('hint'):
            x.update(diagnosis=diagnosis(mark),firstError=required(mark,'step'),missingRule=required(mark,'rule'))
        note=required(b,'reason',500)
        new_id=uid()
        correction=dict(event=eid,replacement=new_id,time=now,reason=note,prior=original)
        put(db,'correction',new_id,correction)
        put(db,'revoke',eid,dict(event=eid,time=now,reason=note,replacement=new_id))
        replacement=dict(previous,id=new_id,originalEvent=previous.get('originalEvent',eid),correctedAt=now,ok=ok,
                         marks=x['marks'],reason=x.get('diagnosis',''),confirmedBy='家长')
        put(db,'event',new_id,replacement)
        x.update(ok=ok,event=new_id,correctedAt=now)
        put(db,'paper',paper['id'],paper)
        db.execute("DELETE FROM objects WHERE kind IN ('plans','week')")
        context(db,now)
        return exposed(paper)
    if action=='revoke':
        must(not running,'先结束当前练习')
        event_id=required(b,'event')
        must(one(db,'event',event_id) and not one(db,'revoke',event_id))
        put(db,'revoke',event_id,dict(event=event_id,time=now,reason=required(b,'reason')))
        db.execute("DELETE FROM objects WHERE kind IN ('plans','week')")
        for p in papers:
            for x in p['items']:
                if x.get('event')==event_id:
                    x['void']=True;p['revoked']=True;put(db,'paper',p['id'],p)
        return {'ok':True}
    raise HTTPException(404,'接口不存在')

def paper_action(db,action,b,running,now,cfg):
    p=one(db,'paper',b['id']);must(p,'作答不存在',404)
    if action=='paper':return exposed(p)
    if action=='grade':
        must(now>=p.get('submitted',now),'服务器时间异常',409)
        must(p['status']=='待核分' and not running,'状态已变更或有练习进行中',409)
        if p['kind']=='周测':p['verified']=p['verified'] and b.get('confirmed') is True
        for x in p['items']:
            if x['ok'] is None:
                mark=b.get('marks',{}).get(x['node'],{})
                if x.get('scoreVersion'):
                    try:x['ok']=scoring.grade(x,mark)
                    except ValueError as exc:raise HTTPException(422,str(exc))
                else:
                    result=mark.get('ok');must(type(result)==bool);x['ok']=result
            if not x['ok'] or x.get('hint'):
                m=b['marks'][x['node']]
                x.update(firstError=required(m,'step'),missingRule=required(m,'rule'))
                x['diagnosis']=diagnosis(m)
        settle(db,p,now,cfg)
        return exposed(p)
    must(now>=p['start'],'服务器时间异常',409)
    if p['status']!='作答中':
        if action=='submit':
            must(p.get('submitted')>=p['end'] or (b.get('answers')==[x['answer'] for x in p['items']] and b.get('workings',[x.get('working','') for x in p['items']])==[x.get('working','') for x in p['items']]),'重复提交的内容不同',409)
            return exposed(p)
        return JSONResponse({'detail':'已经交卷，请刷新'},status_code=409)
    if action=='draft' and b.get('writeId') and b.get('writeId')==p.get('writeId'):
        must(b.get('answers')==[x['answer'] for x in p['items']] and b.get('workings')==[x.get('working','') for x in p['items']],'重复保存的内容不同',409)
        return exposed(p)
    must(b['revision']==p['revision'],'其他设备已修改，请刷新',409)
    if action=='draft' and b.get('writeId'):p['writeId']=required(b,'writeId',80)
    if action=='hint':
        must(p['kind']=='专项','测验期间禁止提示')
        p['items'][0]['hint']=True
        p['items'][0].setdefault('hintAt',now)
    else:
        answers=b['answers'];must(isinstance(answers,list) and len(answers)==len(p['items']))
        workings=b.get('workings',[x.get('working','') for x in p['items']])
        must(isinstance(workings,list) and len(workings)==len(answers))
        for x,a,w in zip(p['items'],answers,workings):
            must(isinstance(w,str) and len(w)<=2000 and len(w.splitlines())<=30,'每题步骤最多 30 行、2000 字')
            must(not w or x.get('math'),'本题不支持步骤')
            if x.get('math'):x['working']=w
            must(isinstance(a,str) and len(a)<=2000)
            x['answer']=a
    p['revision']+=1
    if action=='submit':submit(db,p,now,cfg)
    else:put(db,'paper',p['id'],p)
    return exposed(p)

@app.post('/api/{action}')
def api(action:str,b:dict,request:Request):
    now=clock()
    if action in ('photo','transcribe'):
        token=sha(request.cookies.get('edu',''))
        with transaction() as db:
            session=db.execute('SELECT role FROM sessions WHERE token=? AND expires>?',(token,now)).fetchone()
            must(session,'请重新登录',401)
            if action=='photo':must(session[0]=='parent','需要家长身份',403)
            else:
                must(consented(db,'VOICE'),'语音尚未授权，请使用文字',403)
                must(not rest(now,one(db,'config','main',defaults)) and not db.execute("SELECT 1 FROM objects WHERE kind='paper' AND json_extract(body,'$.status')='作答中'").fetchone(),'作答或休息中')
        try:
            if action=='photo':return ocr(b)
            raw=base64.b64decode(required(b,'audio',4200000),validate=True)
            mime=required(b,'mime',60).split(';')[0]
            must(16<len(raw)<=3*1024*1024 and mime in (('audio/wav',) if models.hy_voice() else ('audio/webm','audio/mp4','audio/ogg')),'音频格式或大小无效')
            valid={'audio/wav':raw[:4]==b'RIFF' and raw[8:12]==b'WAVE','audio/webm':raw.startswith(bytes.fromhex('1a45dfa3')),'audio/mp4':raw[4:8]==b'ftyp','audio/ogg':raw.startswith(b'OggS')}
            must(valid[mime],'不支持的录音容器，请使用文字')
            return {'text':models.transcript(raw,mime)}
        except HTTPException:raise
        except Exception:raise HTTPException(422,'识别未完成，请检查文件与识别服务，或使用文字录入')
    with transaction() as db:
        token=sha(request.cookies.get('edu',''))
        row=db.execute('SELECT role,expires FROM sessions WHERE token=? AND expires>?',(token,now)).fetchone()
        must(row,'请重新登录',401)
        if action=='logout':
            db.execute('DELETE FROM sessions WHERE token=?',(token,))
            return {'logout':True}
        session_end.set(row[1])
        try:return dispatch(db,action,b,row[0],now)
        except (KeyError,ValueError,TypeError,InvalidToken,IndexError,AttributeError,Image.DecompressionBombError):
            raise HTTPException(422,'数据格式错误，请核对输入、备份或版本')
        except (OSError,subprocess.SubprocessError):raise HTTPException(503,'本地读写或识别失败，请检查服务配置')
init()
