"""Weekly family report. Missing values always stay missing."""
from datetime import timedelta
from rules import date,DAY

def family_report(now,entries,events,papers):
    today=date(now)
    start=today-timedelta(days=today.weekday())
    records={r['day']:r for r in entries}
    def adherence(a,b):
        days=[r for k,r in records.items() if str(a)<=k<str(b)]
        return dict(sleep=len(days),plans=sum(r['confirmed'] for r in days),done=sum(r['executed'] for r in days),blocks=sum(r['blocks'] for r in days))
    this=adherence(start,start+timedelta(days=7))
    prev=adherence(start-timedelta(days=7),start)
    prior=adherence(start-timedelta(days=14),start-timedelta(days=7))
    alerts=[k for k in ('sleep','plans','done') if prev[k]==prior[k]==0 and records and min(records)<=str(start-timedelta(days=14))]
    pending={};first=[]
    for x in events:
        q=x['qid']
        if q in pending and not x['hint'] and x['time']-pending[q]>=DAY:
            base=pending.pop(q)
            if x['time']-base<=3*DAY and date(x['time'])>=start:first.append(x['ok'])
        if not x['ok'] or x['hint']:pending[q]=x['time']
    return dict(current=this,previous=prev,alerts=alerts,correct=sum(first),total=len(first),
        overdue=sum(now-t>3*DAY for t in pending.values()),remaining=len(pending),
        recorded=str(today) in records,planned=records.get(str(today),{}).get('confirmed',False),
        weekly=any(date(p['start'])>=start and p['kind']=='周测' and p['status']=='已完成' for p in papers))

def weekly_quality(graph,events,st,now,confirmed=()):
    """Rebuild the opening cohort from the non-revoked ledger, stable draw within a week."""
    from rules import local,replay
    from hashlib import sha256
    monday=local(now).replace(hour=0,minute=0,second=0,microsecond=0)-timedelta(days=date(now).weekday())
    since=int(monday.timestamp())
    before=replay(graph,[e for e in events if e['time']<since])
    nodes,_,paths,children=graph
    result={}
    for subject in ('数学','英语'):
        keys=[k for k in nodes if not nodes[k].get('extension') and nodes[k]['subject']==subject and (nodes[k]['scope']!='六下待核' or k in confirmed)]
        red={k for k in keys if children[k] and before[k]['color']=='红'}
        current={k for k in keys if children[k] and st[k]['color']=='红'}
        eligible=[k for k in keys if before[k]['color']=='绿' and before[k]['proof']
                  and since-before[k]['anchor']>=7*DAY and since-before[k]['proof']['start']>=7*DAY]
        sample=sorted(eligible,key=lambda k:sha256(f'{since}|{k}'.encode()).digest())[:5]
        measured={};seen=set()
        for e in events:
            k=e['node']
            if k not in sample or k in seen or e['time']<since:continue
            seen.add(k)
            if (e['mode']=='复测' and e['closed'] and e['approved'] and not e['hint']
                and e['start']>=since and e['anchor']==before[k]['anchor'] and e['start']-e['anchor']>=7*DAY):
                measured[k]=e['ok']
        result[subject]=dict(opening=len(red),resolved=len(red-current),new=len(current-red),
            turnedGreen=sum(st[k]['color']=='绿' for k in red),remaining=len(current),sample=sample,
            tested=len(measured),passed=sum(measured.values()),available=[k for k in sample if k not in seen],
            low=len(measured)>=5 and sum(measured.values())/len(measured)<.8)
    return result
