"""Validate an additive curriculum release before installation."""
from rules import index
from pathlib import Path
import json,sys
def validate(pack,old=None):
    nodes,questions,paths,_=index(pack)
    if old:
        if old['version']==pack['version']:raise ValueError('更新需要新版本号')
        original,items,_,_=index(old)
        for k,n in original.items():
            if k not in nodes or any(n[field]!=nodes[k][field] for field in ('parents','name','subject','scope')):
                raise ValueError('需要单独迁移历史节点 '+k)
        for i,item in items.items():
            if questions.get(i)!=item:raise ValueError('不兼容的旧题 '+i)
    return dict(version=pack['version'],nodes=len(nodes),questions=len(questions),edges=sum(len(n['parents']) for n in nodes.values()))
def taxonomy(folder,edges):
    topic={};links={};report=[]
    for f in Path(folder).rglob('topics.json'):
        rows=json.loads(f.read_text(encoding='utf8'))
        for x in rows if isinstance(rows,list) else rows['topics']:
            if x['id'] in topic:raise ValueError('重复 ID '+x['id'])
            topic[x['id']]=dict(id=x['id'],name=x['name'],type=x['type'],book=f.parent.name)
            links[x['id']]=[]
    if not topic:raise ValueError('没有找到 topics.json')
    for f in Path(folder).rglob('dependencies.json'):
        rows=json.loads(f.read_text(encoding='utf8'))
        for x in rows if isinstance(rows,list) else rows['dependencies']:
            a,b=x['prerequisiteId'],x['topicId']
            if a not in topic or b not in topic or a in links[b]:raise ValueError('断链或重复 '+a+' -> '+b)
            links[b].append(a)
            report.append({'from':a,'to':b,'strength':x.get('strength'),'reason':x.get('reason')})
    seen=set()
    def visit(k,path):
        if k in path:raise ValueError('环路 '+' -> '.join(path+[k]))
        if k in seen:return
        for a in links[k]:visit(a,path+[k])
        seen.add(k)
    for k in topic:visit(k,[])
    for a,b in edges:
        if a not in links[b]:raise ValueError('已知先修方向错误 '+a+' -> '+b)
    return dict(topics=list(topic.values()),edges=report)
if __name__=='__main__':
    read=lambda p:json.loads(Path(p).read_text(encoding='utf8'))
    if sys.argv[1]=='taxonomy':
        print(json.dumps(taxonomy(sys.argv[2],read(sys.argv[3])),ensure_ascii=False,indent=2))
    else:print(validate(read(sys.argv[1]),read(sys.argv[2]) if len(sys.argv)>2 else None))
