"""Production startup checks and minimal unauthenticated readiness result."""
import os,sqlite3,shutil,secrets
from cryptography.fernet import Fernet
from storage import HOME,ROOT,one,sha,transaction
import diagnostics

VERSION='1.0.0-rc.1'

def credentials():
    a=os.getenv('PARENT_PASSWORD','');b=os.getenv('STUDENT_PASSWORD','')
    return 12<=len(a)<=128 and 8<=len(b)<=128 and a!=b and a.strip()==a and b.strip()==b

def probe(db,version,full=False):
    if not credentials():raise ValueError('登录口令配置缺失或不合格')
    if os.getenv('EDU_ENV')=='production':
        if os.getenv('COOKIE_SECURE','1')!='1':raise ValueError('生产环境需要安全 Cookie')
        if not os.getenv('PUBLIC_ORIGIN','').startswith('https://'):raise ValueError('请配置 HTTPS 站点')
        if not os.getenv('OCR_LANG','chi_sim+eng').split('+') or set(os.getenv('OCR_LANG','chi_sim+eng').split('+'))-set(diagnostics.languages()):raise ValueError('缺少 OCR 语言包')
    if os.getenv('REVIEW_POLICY','human') not in ('human','agent'):raise ValueError('审核策略无效')
    if os.getenv('REVIEW_POLICY')=='agent' and not (os.getenv('REVIEW_URL') and os.getenv('REVIEW_MODEL') and os.getenv('REVIEW_COST') and os.getenv('REVIEW_RETENTION')):raise ValueError('未配置审核模型')
    if shutil.disk_usage(HOME).free<64*1024*1024:raise ValueError('数据卷空间过低')
    key=Fernet((HOME/'key').read_bytes())
    if key.decrypt(db.execute('SELECT proof FROM keycheck WHERE id=1').fetchone()[0])!=b'eduloop':raise ValueError('密钥错误')
    if one(db,'meta','pack',version) not in (version,'xc-2026-12.1'):raise ValueError('课程库版本不匹配')
    if full and db.execute('PRAGMA quick_check').fetchone()[0]!='ok':raise ValueError('数据库校验未通过')
    db.execute('SAVEPOINT probe')
    try:
        db.execute('INSERT INTO objects(kind,id,body) VALUES(?,?,?)',('probe',secrets.token_hex(16),'null'))
    finally:
        db.execute('ROLLBACK TO probe');db.execute('RELEASE probe')

def startup(version):
    with transaction() as db:
        probe(db,version,True)
        # Rotate or invalidate sessions after credential changes, using a keyed fingerprint.
        import hmac
        finger=hmac.digest((HOME/'key').read_bytes(),(os.environ['PARENT_PASSWORD']+'\0'+os.environ['STUDENT_PASSWORD']).encode(),'sha256')
        db.execute('CREATE TABLE IF NOT EXISTS session_epoch(id INTEGER PRIMARY KEY,stamp BLOB)')
        old=db.execute('SELECT stamp FROM session_epoch WHERE id=1').fetchone()
        if not old or not hmac.compare_digest(finger,old[0]):
            db.execute('DELETE FROM sessions')
            db.execute('INSERT OR REPLACE INTO session_epoch VALUES(1,?)',(finger,))
