"""Linux single-family deployment from the extracted project directory, Python 3.12."""
import sys,subprocess,os,re,argparse,urllib.request,urllib.parse,json,time,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parent
os.chdir(ROOT)
IMAGE='eduloop-family:1.0.0-rc1'
def run(*cmd,**opts):
    return subprocess.run(cmd,check=True,**opts)
def verify_files():
    for line in (ROOT/'SHA256SUMS').read_text().splitlines():
        h,path=line.split('  ',1)
        if hashlib.sha256((ROOT/path).read_bytes()).hexdigest()!=h:raise SystemExit('文件校验失败 '+path)
    print('交付文件校验通过')
def origin():
    cfg={}
    for row in Path('.env').read_text().splitlines():
        if '=' in row and not row.startswith('#'):
            k,v=row.split('=',1);cfg[k.strip()]=v.strip()
    value=cfg.get('PUBLIC_ORIGIN','')
    u=urllib.parse.urlsplit(value)
    if u.scheme!='https' or not u.hostname or u.username or u.path or u.query or u.fragment:raise SystemExit('请在 .env 配置 PUBLIC_ORIGIN，使用不带路径的 HTTPS 地址')
    if len(cfg.get('PARENT_PASSWORD',''))<12 or len(cfg.get('STUDENT_PASSWORD',''))<8 or cfg['PARENT_PASSWORD']==cfg['STUDENT_PASSWORD']:raise SystemExit('请检查账户配置')
    if 'chi_sim' not in cfg.get('OCR_LANG','chi_sim+eng').split('+'):raise SystemExit('需启用简体中文 OCR')
    return value
def main():
    p=argparse.ArgumentParser()
    p.add_argument('action',choices=['verify','init','test','install','upgrade','check','backup'])
    p.add_argument('--project',default='eduloop')
    p.add_argument('--origin')
    p.add_argument('--output',type=Path)
    a=p.parse_args()
    if not re.fullmatch('[a-z0-9][a-z0-9_-]*',a.project):p.error('项目名无效')
    verify_files()
    if a.action=='verify':return
    if a.action=='init':
        if not a.origin:p.error('需要 --origin https://域名')
        run(sys.executable,'configure.py',a.origin)
        return
    base=origin()
    dc=['docker','compose','-p',a.project]
    run(*dc,'config','--quiet')
    if a.action=='backup':
        if not a.output:p.error('请用 --output 指定新的备份路径')
        r=run(*dc,'exec','-T','edu','python','manage.py','backup',stdout=subprocess.PIPE)
        run(*dc,'exec','-T','edu','python','manage.py','verify',input=r.stdout)
        with os.fdopen(os.open(a.output,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600),'wb') as f:
            f.write(r.stdout);f.flush();os.fsync(f.fileno())
        print('已保存并验证加密快照')
        return
    if a.action in ('test','install','upgrade'):
        run(*dc,'build','edu')
        # No family data or model credentials are mounted for the test run.
        run('docker','run','--rm','--network','none','--cap-drop','ALL','--read-only','--tmpfs','/tmp:mode=1777,size=256m',
            '--mount','type=bind,source='+str(ROOT/'tests')+',target=/opt/edu/tests,readonly',IMAGE,
            'sh','-ec','cp -R /opt/edu /tmp/check; cd /tmp/check; tesseract --list-langs | grep -x chi_sim; python -m unittest discover -s tests; python smoke.py')
        if a.action=='test':return
        vol=a.project+'_study-data'
        volumes=run('docker','volume','ls','-q',capture_output=True,text=True).stdout.splitlines()
        if a.action=='install':
            if vol in volumes:raise SystemExit('发现已有卷。请先核对原项目名与备份，再使用 upgrade')
        else:
            if vol not in volumes:raise SystemExit('未找到原数据卷，已停止升级')
            if not a.output:p.error('升级前请指定 --output 新备份路径')
            # Snapshot via the running previous container, including v0.8.
            code="import storage,sys\nwith storage.transaction() as db:\n assert storage.one(db,'meta','pack')\n sys.stdout.buffer.write(storage.snapshot(db))"
            data=run(*dc,'exec','-T','edu','python','-c',code,stdout=subprocess.PIPE).stdout
            if not data.startswith(b'gAAAA'):raise SystemExit('原服务未返回加密快照')
            with os.fdopen(os.open(a.output,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600),'wb') as f:
                f.write(data);f.flush();os.fsync(f.fileno())
            run('docker','run','--rm','-i','--network','none','--mount','type=volume,source='+vol+',target=/old,readonly',
                '--tmpfs','/tmp:mode=1777','-e','EDU_HOME=/tmp/replay',IMAGE,'sh','-ec',
                'mkdir /tmp/replay; cp /old/key /tmp/replay/key; python -c "import service,sys; print(service.backup_check(sys.stdin.buffer.read(), service.clock())[1])"',input=data)
        run(*dc,'up','-d','--no-build','--wait','--wait-timeout','100','edu')
    run(*dc,'exec','-T','edu','python','manage.py','status')
    with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(base+'/readyz',timeout=10) as r:
        if r.url!=base+'/readyz' or json.load(r)!={'ready':True}:raise SystemExit('站点未就绪')
    print('HTTPS 站点与容器健康检查通过。继续进行教材及平板验收。')
if __name__=='__main__':main()
