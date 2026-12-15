"""Single-variable, parent-controlled two-week learning block trials."""
from datetime import timedelta
from rules import DAY,date,trend

def series(papers,nodes,subject,now):
    results={}
    for p in papers:
        if p['kind']!='周测' or p['status']!='已完成' or p.get('revoked') or not p.get('verified') or not p['closed']:continue
        if nodes[p['items'][0]['node']]['subject']!=subject or p['start']>now:continue
        d=date(p['start'])
        results.setdefault(d.toordinal()-d.weekday(),(p['id'],sum(x['ok'] for x in p['items']),p['start']))
    return results

def begin(papers,nodes,subject,now,cfg,minutes):
    s=series(papers,nodes,subject,now)
    w=date(now).toordinal()-date(now).weekday()
    if w not in s or not trend([(k,s[k][1]/6) for k in sorted(s)]):
        raise ValueError('本周需要有连续三次有效周测，最近两周环比未升且非满分')
    if type(minutes)!=int or not 5<=minutes<=120 or cfg['minutes']==minutes:
        raise ValueError('请设置不同的学习分钟数（5 至 120）')
    return dict(subject=subject,started=now,week=w,before=cfg['minutes'],after=minutes,
                baseline=s[w][1],paper=s[w][0],until=now+14*DAY,ended=None)

def assess(item,papers,nodes,now):
    if not item or item.get('ended'):return item
    s=series(papers,nodes,item['subject'],now)
    k=item['week'];status='观察中'
    scores=[s.get(k+i,(None,None))[1] for i in (7,14)]
    if s.get(k,(None,))[0]!=item['paper']:status='基线失效，请撤销'
    elif now>=item['until']:
        if None in scores:status='有效周测不足，不作比较'
        elif sum(scores)>2*item['baseline']:status='观察期平均分上升，建议保留'
        else:status='观察期未提升，建议撤销'
    return dict(item,status=status,scores=scores)
