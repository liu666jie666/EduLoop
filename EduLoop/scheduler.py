"""Compute the last feasible half-hour in the family's local availability."""
from rules import local,DAY
from datetime import timedelta

def plan(state,cfg,now):
    exam=cfg['exam'];result={}
    if not exam:return result
    if exam<=now:return dict(expired=True)
    # A slot must fit before the exam, before bedtime and outside the weekly break.
    d=local(exam)
    latest=None
    for offset in range(3):
        day=d-timedelta(days=offset)
        start=day.replace(hour=cfg.get('studyStart',cfg['wake']),minute=0,second=0,microsecond=0)
        stop=day.replace(hour=12 if day.weekday()==cfg['rest'] else cfg['bed'],minute=0,second=0,microsecond=0)
        candidate=min(exam,int(stop.timestamp()))-1800
        if candidate>=int(start.timestamp()) and now<min(exam,int(stop.timestamp())):
            latest=candidate;break
    for k,x in state.items():
        if not x['anchor']:continue
        row={'original':x['due'],'due':x['due'],'reason':'按原计划'}
        if latest is None or latest<x['anchor']+DAY:
            row.update(reason='考前仅可练习，保留考后复测',practiceOnly=True)
        elif x['due']>latest:
            row.update(due=latest,reason='提前至考前最后可用时段')
        result[k]=row
    return result
