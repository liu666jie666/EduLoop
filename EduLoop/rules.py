"""Pure rules. All timestamps are integer UTC seconds."""
from datetime import datetime, timedelta, timezone
from fractions import Fraction
import math, re, unicodedata
from collections import defaultdict

TZ=timezone(timedelta(hours=8))
DAY=86400
VERSION='r-1.2.1'
def local(t):
    return datetime.fromtimestamp(t,TZ)

def date(t):
    return local(t).date()

def normalized(value):
    return ' '.join(unicodedata.normalize('NFKC',value).replace('−','-').lower().split())

def check(q,value):
    v=normalized(value)
    if not v: return False
    if q['kind']=='manual':return None
    a=normalized(q['answer'])
    if q['kind']=='word':
        opts=q.get('matching',{})
        def clean(s):
            s=unicodedata.normalize('NFKC',s).replace('’',"'")
            if opts.get('ignoreCase',True):s=s.lower()
            if opts.get('collapseSpaces',True):s=' '.join(s.split())
            if opts.get('ignoreEndMark',False):s=s.removesuffix('.') if s.endswith('.') else s.rstrip('?!')
            return s
        return bool(clean(value)) and any(clean(value)==clean(t) for t in [q['answer'],*opts.get('alternatives',[])])
    if re.search(r'[^0-9０-９.．＋+－−/％%／\s-]',value):return False
    if v.endswith('%')!=a.endswith('%'): return False
    if not re.fullmatch(r'[+-]?(?:\d{1,14}(?:\.\d{1,14})?|\.\d{1,14}|\d{1,14}/[1-9]\d{0,13})%?',v):return False
    if '写成小数' in q['text'] and '/' in v:return False
    return Fraction(v.rstrip('%'))==Fraction(a.rstrip('%'))

def index(pack):
    nodes={}; questions={}; paths={};children=defaultdict(set)
    for n in pack['nodes']:
        k=n['id']
        if k in nodes or not re.fullmatch('[A-Za-z0-9_-]+',k):raise ValueError('重复或无效 ID '+k)
        if len(n['questions'])<2:raise ValueError('缺练习或复测 '+k)
        nodes[k]=n
        for q in n['questions']:
            if q['id'] in questions or not q['text'] or not q['answer']:raise ValueError('题目异常 '+k)
            if 'matching' in q:
                m=q['matching']
                keys={'ignoreCase','collapseSpaces','ignoreEndMark'}
                if (q['kind']!='word' or not isinstance(m,dict) or set(m)-keys-{'alternatives'}
                    or any(type(m[t])!=bool for t in keys if t in m) or not isinstance(m.get('alternatives',[]),list)
                    or any(not isinstance(t,str) or not t.strip() for t in m.get('alternatives',[]))):
                    raise ValueError('答案匹配配置错误 '+q['id'])
            if 'criteria' in q:
                c=q['criteria']
                if (not isinstance(c,list) or not 1<=len(c)<=12 or any(not isinstance(t,str) or not t.strip() or len(t)>160 for t in c)
                    or len(set(c))!=len(c) or (q['kind']!='manual' and n['subject']!='数学')):
                    raise ValueError('评分点错误 '+q['id'])
            if q['kind'] not in ['word','manual','number'] or check(q,q['answer']) is False:raise ValueError(q['id'])
            questions[q['id']]={**q,'node':k}
    def visit(k,stack):
        if k in paths:return paths[k]
        if k not in nodes or k in stack:raise ValueError('断链或成环 '+' → '.join(stack+[k]))
        paths_k={}
        for p in nodes[k]['parents']:
            for root,path in visit(p,stack+[k]).items():paths_k[root]=[k]+path
            paths_k[p]=[k,p]
        paths[k]=paths_k
        for p in paths_k:children[p].add(k)
        return paths_k
    for k in nodes:visit(k,[])
    return nodes,questions,paths,children

def spacing(days,ok,verified,t,exam):
    if not ok:return max(1,min(3,days//2))
    if verified and days:return min(90,days*2)
    gap=math.ceil((exam-t)/DAY) if exam else 0
    if gap<=0:return 2
    return 1 if gap<=3 else 2 if gap<=14 else 7 if gap<=60 else 14 if gap<365 else 30

def empty():
    return dict(color='灰',anchor=None,proof=None,streak=0,suspect=False,count=0,days=0,due=0,last=None)

def blocked(k,state,paths):
    return [v for p,v in paths[k].items() if state[p]['color']=='红']

def replay(graph,events,trace=None):
    nodes,_,paths,children=graph
    s={k:empty() for k in nodes}
    for e in events:
        k=e['node'];x=s[k];at=e['time'];start=e['start'];base=x['anchor']
        blocks=blocked(k,s,paths)
        elapsed=start-base if base is not None else None
        valid=(e['mode'] in ('复测','周测') and e['closed'] and not e['hint']
               and e['anchor']==base and elapsed is not None and elapsed>=DAY
               and at>=start and date(start)!=date(base) and not blocks
               and e.get('approved',False) and e['ok'])
        before=x['color']
        if e['hint']:
            if before!='红':x.update(color='黄',proof=None)
        elif e['ok']:
            x.update(streak=0,suspect=False)
            if valid:
                x.update(color='绿',proof=dict(event=e['id'],anchor=base,start=start,elapsed=elapsed,
                         rule=e['rule'],graph=e['graph'],question=e['qid'],mode=e['mode']))
            elif before!='绿':x.update(color='黄',proof=None)
        else:
            x.update(color='红',proof=None,streak=x['streak']+1)
            if x['streak']==2:
                parents=set(nodes[k]['parents'])
                if e['depth']==2:parents.update(a for p in list(parents) for a in nodes[p]['parents'])
                for p in parents:
                    y=s[p]
                    if y['color']=='绿':y.update(color='黄',proof=None)
                    else:y['suspect']=True
            for c in children[k]:
                if s[c]['color']=='绿':s[c].update(color='黄',proof=None)
        days=spacing(x['days'],e['ok'] and not e['hint'],valid,at,e['exam'])
        if before=='红' and not valid:days=min(days,x['days'] or 1)
        x.update(anchor=max(at,base or 0),last=e['qid'],count=x['count']+1,days=days)
        x['due']=x['anchor']+days*DAY
        if trace is not None:trace.append(dict(event=e['id'],previous=before,current=x['color'],elapsed=elapsed,blocked=blocks,proof=x['proof']))
    return s

def queue(graph,s,now,exam=0,frozen=()):
    nodes,_,paths,children=graph
    out=[]
    for k,x in s.items():
        if k in frozen or any(p in frozen for p in paths[k]) or blocked(k,s,paths):continue
        due=x['due']
        if exam and x['anchor'] and x['anchor']+DAY<=exam-1800:due=min(due,exam-1800)
        if due>now:continue
        color=x['color']
        rank=(0 if children[k] else 1) if color=='红' else 2 if x['suspect'] else {'黄':3,'绿':4,'灰':5}[color]
        items=nodes[k]['questions']
        q=next((q for q in items if q['id']==x['last']),items[0]) if color=='红' else next(q for q in items if q['id']!=x['last'])
        out.append(dict(node=k,qid=q['id'],rank=rank,due=due,mode='复测' if x['anchor'] and now-x['anchor']>=DAY else '练习'))
    return sorted(out,key=lambda r:(r['rank'],r['due'],r['node']))

def trend(scores):
    if len(scores)<3:return False
    a,b,c=scores[-3:]
    return (b[0]-a[0]==c[0]-b[0]==7 and a[1]>=b[1]>=c[1] and c[1]<1)
