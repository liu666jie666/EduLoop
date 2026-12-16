"""Versioned pack migration, exposure-aware assembly and diagnosis."""
from storage import ROOT, HOME, put, one, snapshot, sha
from verify_pack import validate
from rules import DAY
import json

def upgrade(db,pack):
    old_id=one(db,'meta','pack')
    if not old_id:
        put(db,'meta','pack',pack['version'])
    elif old_id!=pack['version']:
        prev=json.loads((ROOT/'content/previous.json').read_text(encoding='utf8'))
        if prev['version']!=old_id:return False
        validate(pack,prev)
        tmp=HOME/'v04.tmp'
        tmp.write_bytes(snapshot(db))
        tmp.replace(HOME/'v04-before-upgrade.bin')
        db.execute("DELETE FROM objects WHERE kind IN ('plans','permission')")
        put(db,'meta','pack',pack['version'])
    return True

def choose(n,form,recent):
    n=dict(n, questions=[q for q in n['questions'] if not q.get('practice')])
    i=int(form=='B')
    target=n['questions'][i]
    def suitable(q):
        return q['level']==target['level'] and q['kind']==target['kind'] and q['id'] not in recent
    # Keep the opposite primary question available for its own paper.
    candidates=[target]+n['questions'][i+2::2]+n['questions'][3-i::2]+[n['questions'][1-i]]
    return next((q for q in candidates if suitable(q)),target)

def alternate(task,nodes,qs,seen):
    if task['qid'] not in qs or task.get('rank') in (0,1):return None
    old=qs[task['qid']]
    pool=[q for q in nodes[task['node']]['questions'] if task['mode']=='练习' or not q.get('practice')]
    for q in pool[2:]+pool[:2]:
        if q['id']!=old['id'] and q['id'] not in seen and (q['kind'],q['level'])==(old['kind'],old['level']):
            return dict(task,qid=q['id'])
    return None

def repair_plan(items,reasons,nodes,qs,seen):
    # Denials involving evidence, prerequisites or permissions cannot be cured by swapping questions.
    affected={r.split(':',1)[1] for r in reasons if r.startswith('ITEM:')}
    if not affected or any(not r.startswith('ITEM:') for r in reasons):return None
    if not affected<={x['node'] for x in items}:return None
    replaced=[alternate(x,nodes,qs,seen) if x['node'] in affected else x.copy() for x in items]
    return replaced if all(replaced) else None

def diagnosis_view(events,nodes,st,paths):
    by_node={}
    for e in events:
        if e['node'] not in by_node:by_node[e['node']]=[]
        by_node[e['node']].append(e)
    out=[]
    for k,history in by_node.items():
        errors=[e for e in history if not e['ok'] or e['hint']]
        if not errors:continue
        x=st[k]
        routes=[p for p in paths[k] if st[p]['color']=='红' and not any(st[t]['color']=='红' for t in paths[p])]
        probes=[p for p in nodes[k]['parents'] if st[p]['suspect']]
        targets=routes or probes or [k]
        last=errors[-1]
        out.append(dict(node=k,last=last['time'],reason=last.get('reason',''),miss=len(errors),total=len(history),
                        kind='前置修复' if routes else '先修诊断' if probes else '原题重做' if x['color']=='红' else '等待复测' if x['color']=='黄' else '延迟已通过',
                        targets=targets,paths=[paths[k][a][::-1] for a in targets if a!=k]))
    return sorted(out,key=lambda i:(i['kind']=='延迟已通过',-i['last']))
