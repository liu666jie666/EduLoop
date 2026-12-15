"""Container operations. Backup data uses stdin/stdout, never command-line secrets."""
import argparse,sys,json,os,fcntl
from storage import HOME,transaction,one,snapshot
def main():
    p=argparse.ArgumentParser()
    p.add_argument('action',choices=['backup','verify','restore','status'])
    p.add_argument('--replace',action='store_true')
    args=p.parse_args()
    if not (HOME/'key').is_file() or not (HOME/'edu.db').is_file():raise SystemExit('请核对数据卷')
    if args.action=='restore':
        if not args.replace:raise SystemExit('恢复会替换数据，需要 --replace')
        handle=open(HOME/'server.lock','a')
        try:fcntl.flock(handle,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:raise SystemExit('必须先停服')
    import service as s,operations,base64
    blob=sys.stdin.buffer.read() if args.action in ('verify','restore') else None
    with transaction() as db:
        if args.action=='backup':
            if not one(db,'meta','pack'):raise SystemExit('请先登录并读取学习台')
            data=snapshot(db)
            s.backup_check(data,s.clock())
            sys.stdout.buffer.write(data)
            return
        if args.action=='status':
            operations.probe(db,s.pack['version'],True)
            result=dict(release=operations.VERSION,state=s.replay_digest(db,s.clock()),health=s.diagnostics.health(db))
        elif args.action=='restore':
            result=s.dispatch(db,'restore',dict(confirm='恢复',blob=base64.b64encode(blob).decode()),'parent',s.clock())
        else:result=s.backup_check(blob,s.clock())[1]
    print(json.dumps(result,ensure_ascii=False))
if __name__=='__main__':main()
