"""Stateless review worker. Receives only the learning plan and derived evidence."""
import sys,json,hashlib

def inspect(x):
    failures=[]
    if x['author']==x['reviewer']:failures.append('ACCESS')
    if x.get('hardStop'):failures.append('DENIED')
    seen=set()
    for task in x['tasks']:
        k=task.get('node')
        if k not in x['map'] or k in seen or task['qid'] not in x['map'][k]['ids']:
            failures.append('NODE');continue
        seen.add(k)
        if any(x['map'][p]['color']=='红' for p in x['map'][k]['ancestors']):failures.append('BLOCKED:'+k)
        if task.get('mode') not in ['练习','复测','周测','模拟'] or task.get('due',0)>x['now']:failures.append('TIME:'+k)
        if task['mode'] in ('复测','周测') and (not x['map'][k]['anchor'] or x['now']-x['map'][k]['anchor']<86400):failures.append('TIME:'+k)
    for k,node in x['map'].items():
        if node['color']=='绿':
            p=node['proof']
            if not p or p['elapsed']<86400 or p['event'] not in x['verified'] or any(x['map'][a]['color']=='红' for a in node['ancestors']):failures.append('EVIDENCE:'+k)
    if not seen or x.get('criterion')!='closed+86400+correct':failures.append('EVIDENCE')
    return {'result':'fail' if failures else 'pass','reasons':failures,'digest':hashlib.sha256(json.dumps(x,sort_keys=True).encode()).hexdigest()}
if __name__=='__main__':print(json.dumps(inspect(json.load(sys.stdin))))
