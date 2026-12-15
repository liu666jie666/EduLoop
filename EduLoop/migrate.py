"""Offline, append-only pack upgrade. Stop the service before --apply or --rollback."""
import argparse,json,os,sys
from storage import ROOT,HOME,init,transaction,one,put,snapshot,restore
from verify_pack import validate
from pathlib import Path

active=ROOT/'content/xuchang.json'
def read(f):return json.loads(f.read_text(encoding='utf8'))
def replace(blob):
    tmp=active.with_suffix('.pending')
    tmp.write_bytes(blob)
    tmp.replace(active)

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('pack',nargs='?',type=Path)
    group=parser.add_mutually_exclusive_group()
    group.add_argument('--apply',action='store_true')
    group.add_argument('--rollback',action='store_true')
    args=parser.parse_args()
    old=read(active);previous=HOME/'before-upgrade.pack';backup=HOME/'before-upgrade.bin'
    if args.rollback:
        init()
        with transaction() as db:
            restore(db,backup.read_bytes())
            if one(db,'meta','pack')!=read(previous)['version']:raise ValueError('旧库和课程不匹配')
            db.execute("DELETE FROM objects WHERE kind IN ('plans','permission')")
            replace(previous.read_bytes())
        print('已回滚，升级后的作答没有保留。')
        return
    if not args.pack:parser.error('需要完整新包')
    incoming=read(args.pack)
    print(validate(incoming,old))
    if not args.apply:return
    init()
    with transaction() as db:
        if db.execute("SELECT 1 FROM objects WHERE kind='release' LIMIT 1").fetchone():
            raise ValueError('存在已安装的扩展包，基础版本变更须同时迁移扩展版本和映射。请在离线副本处理。')
        if one(db,'meta','pack')!=old['version']:raise ValueError('请先启动旧版并登录读取档案')
        if db.execute("""SELECT 1 FROM objects WHERE kind='paper' AND json_extract(body,'$.status')!='已完成'""").fetchone():
            raise ValueError('请先交卷并复核')
        previous.write_bytes(active.read_bytes());backup.write_bytes(snapshot(db))
        db.execute("DELETE FROM objects WHERE kind IN ('plans','permission')")
        db.execute('DELETE FROM sessions')
        put(db,'meta','pack',incoming['version'])
        cfg=one(db,'config','main')
        if cfg:put(db,'config','main',{**cfg,'accepted':False})
        replace(args.pack.read_bytes())
    print('已安装。请重启并核对课程，重新授权模型。')
if __name__=='__main__':main()
