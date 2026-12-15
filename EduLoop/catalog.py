"""Append-only extension releases. Active revisions are selected inside the same SQLite transaction."""
from storage import ROOT,one,allof,put,sha,dump,uid,daily
from rules import index
from fastapi import HTTPException
import json,re

def require(ok,msg):
    if not ok:raise HTTPException(422,msg)

def text(obj,key,limit=120):
    v=obj.get(key)
    require(isinstance(v,str) and 0<len(v.strip())<=limit and len(v)<=limit,'字段缺失或过长 '+key)
    return v

def state(db):
    return one(db,'meta','catalog',dict(revision=0,active={}))

def key(code,v):return f'{code}@{v}'

def meta(d):
    return dict(code=d['code'],version=d['version'],title=d['title'],grade=d['grade'],term=d['term'],region=d['region'],
                textbook=d['textbook'],stage=d['stage'],source=d['source'],count=len(d['nodes']),questions=sum(len(n['questions']) for n in d['nodes']))

def summary(db):
    return dict(**state(db),releases=[meta(d) for d in allof(db,'release')],history=allof(db,'catalog_log')[-15:][::-1])

def combine(base,docs):
    records=list(base['nodes'])
    for d in docs:
        for n in d['nodes']:
            records.append(dict(n,scope=d['grade']+' · '+d['term'],extension=key(d['code'],d['version']),
                                textbook=d['textbook'],parents=n['parents']+d['links'].get(n['id'],[])))
    return index(dict(nodes=records))

def load(db,base,default):
    active=state(db)['active']
    if not active:return default
    docs=[one(db,'release',key(c,v)) for c,v in active.items()]
    require(all(d and d['base']==base['version'] for d in docs),'扩展课程与基础包不兼容')
    return combine(base,docs)

def validate(d,base,old):
    require(isinstance(d,dict) and d.get('format')=='eduloop-1' and d.get('base')==base['version'],'扩展格式或基础库版本不匹配')
    code=text(d,'code',20)
    require(re.fullmatch('[a-z][a-z0-9]{1,19}',code) and code not in ('xc','xm','xe','input','var','constructor','prototype'),'包编号需为 2 至 20 位小写字母或数字，以字母开头且不能使用保留前缀')
    require(type(d.get('version')) is int and d['version']==(old['version']+1 if old else 1),'请使用下一连续整数版本，从 1 开始')
    for k in ('title','stage','region','textbook','grade','term','source'):text(d,k)
    require(':' not in d['grade']+d['term'],'年级和学期请勿使用英文冒号')
    rows=d.get('nodes');links=d.get('links',{})
    require(isinstance(rows,list) and 1<=len(rows)<=100 and isinstance(links,dict),'每包 1 至 100 个主题，links 应为对象')
    d['links']=links
    ids=set();qids=set();baseids={n['id'] for n in base['nodes']}
    def valid(x):return isinstance(x,str) and re.fullmatch(code+'-[A-Za-z0-9_-]{1,48}',x)
    for i,n in enumerate(rows,1):
        label='第 '+str(i)+' 个主题'
        require(isinstance(n,dict) and valid(n.get('id')) and n['id'] not in ids,label+' 编号重复或前缀错误')
        k=n['id'];ids.add(k)
        for field in ('name','unit','goal'):text(n,field,240)
        require(n.get('subject') in ('数学','英语'),k+' 学科无效')
        ps=n.get('parents')
        require(isinstance(ps,list) and all(valid(p) for p in ps) and len(set(ps))==len(ps),k+' 包内先修编号错误或重复')
        external=links.get(k,[])
        require(isinstance(external,list) and all(isinstance(p,str) and p in baseids for p in external) and len(set(external))==len(external),k+' 跨年级映射无效')
        qs=n.get('questions')
        require(isinstance(qs,list) and 2<=len(qs)<=30,k+' 需要 2 至 30 道题')
        seen=set()
        for q in qs:
            require(isinstance(q,dict) and valid(q.get('id')) and q['id'] not in qids,k+' 题号重复或前缀错误')
            qids.add(q['id'])
            for f in ('text','answer','hint'):text(q,f,2000)
            require(q['text'].strip() not in seen,k+' 练习和复测题干不能相同')
            seen.add(q['text'].strip())
            require(type(q.get('level')) is int and 1<=q['level']<=3,q['id']+' 难度应为 1 至 3')
            require(q.get('kind')!='manual' or q.get('criteria'),q['id']+' 开放题缺评分点')
    require(not ids.intersection(qids) and set(links)<=ids,'映射主题不存在或题号与主题编号重复')
    if old:
        require(all(d[f]==old[f] for f in ('grade','stage','region','term','textbook')),'课程范围变更请使用新包编号')
        lookup={n['id']:n for n in rows}
        for n in old['nodes']:
            k=n['id'];new=lookup.get(k)
            require(new and {f:v for f,v in new.items() if f!='questions'}=={f:v for f,v in n.items() if f!='questions'} and new['questions'][:len(n['questions'])]==n['questions'] and links.get(k,[])==old['links'].get(k,[]),k+' 旧内容须保留，只能追加新题或新主题')
    try:combine(base,[d])
    except (ValueError,TypeError,KeyError,AttributeError) as e:raise HTTPException(422,'课程校验失败 '+str(e)[:200])

def operate(db,b,base,now):
    op=b.get('op');s=state(db);active=s['active']
    if op=='example':return json.loads((ROOT/'content/example-grade5.json').read_text())
    if op=='read':
        doc=one(db,'release',key(b['code'],b['version']))
        require(doc,'未安装该版本')
        return doc
    if b.get('revision')!=s['revision']:raise HTTPException(409,'课程目录已更新，请刷新并重新预览')
    if op in ('preview','install'):
        d=b.get('document')
        require(isinstance(d,dict) and len(dump(d).encode())<=524288,'请选择不超过 512 KiB 的 JSON 课程包')
        docs=allof(db,'release')
        old=next((r for r in reversed(docs) if r['code']==d.get('code')),None)
        validate(d,base,old)
        c=d['code'];v=d['version']
        require(sum(len(dump(r).encode()) for r in docs)+len(dump(d).encode())<=4000000,'已达扩展库容量，请先评估备份与容量')
        token=sha(dump([s,d]))
        if op=='preview':
            current=one(db,'release',key(c,active.get(c)))
            before={n['id']:n for n in (current or {}).get('nodes',[])}
            changes=[dict(id=n['id'],name=n['name'],added=n['id'] not in before,
                          extra=len(n['questions'])-len(before.get(n['id'],{}).get('questions',[]))) for n in d['nodes']]
            return dict(**meta(d),token=token,previous=active.get(c),changes=changes)
        require(b.get('token')==token,'内容已改变，请重新预览')
    else:
        c=b.get('code');v=b.get('version')
        require(op in ('enable','disable','rollback') and isinstance(c,str) and type(v) is int and one(db,'release',key(c,v)),'版本不存在')
        if op=='disable':require(active.get(c)==v,'仅可停用当前版本')
        elif op=='rollback':require(c in active and v<active[c],'请选择早期版本')
        else:require(c not in active or v>active[c],'该版本已启用或需要回滚')
    require(b.get('confirm') is True,'请确认教材与题目')
    require(not db.execute("""SELECT 1 FROM objects WHERE (kind='paper' AND json_extract(body,'$.status')!='已完成') OR
       (kind='inbox' AND json_extract(body,'$.status')='待复核' AND json_extract(body,'$.node') LIKE ?) LIMIT 1""",(c+'-%',)).fetchone(),'先交卷、核分并处理相关收件箱')
    daily(db)
    prior=active.get(c)
    if op=='install':put(db,'release',key(c,v),d)
    if op=='disable':del active[c]
    else:active[c]=v
    s['revision']+=1
    put(db,'meta','catalog',s)
    load(db,base,None)
    db.execute("DELETE FROM objects WHERE kind IN ('plans','week')")
    put(db,'catalog_log',uid(),dict(code=c,op=op,previous=prior,current=active.get(c),time=now,revision=s['revision']))
    return summary(db)
