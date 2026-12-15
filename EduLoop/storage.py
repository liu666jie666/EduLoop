import os,sqlite3,json,secrets,time,hashlib
from pathlib import Path
from contextlib import contextmanager
from cryptography.fernet import Fernet
from datetime import datetime,timezone,timedelta
ROOT=Path(__file__).resolve().parent
HOME=Path(os.getenv('EDU_HOME',ROOT/'var')).resolve()
def uid():return secrets.token_hex(16)
def dump(x):return json.dumps(x,ensure_ascii=False,separators=(',',':'),allow_nan=False)
def sha(s):return hashlib.sha256(s.encode()).hexdigest()

def atomic_write(path,data):
    tmp=path.with_name(path.name+'.'+uid()+'.tmp')
    try:
        with os.fdopen(os.open(tmp,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600),'wb') as f:
            f.write(data);f.flush();os.fsync(f.fileno())
        tmp.replace(path)
        if os.name=='posix':
            fd=os.open(path.parent,os.O_RDONLY)
            try:os.fsync(fd)
            finally:os.close(fd)
    finally:tmp.unlink(missing_ok=True)

def init():
    HOME.mkdir(mode=0o700,parents=True,exist_ok=True)
    if not (HOME/'key').exists():
        if (HOME/'edu.db').exists() or any(HOME.glob('*.snapshot')):
            raise RuntimeError('已有数据但缺少密钥，请恢复原 key')
        atomic_write(HOME/'key',Fernet.generate_key())
    key=(HOME/'key').read_bytes()
    Fernet(key)
    if os.name=='posix':
        HOME.chmod(0o700)
        (HOME/'key').chmod(0o600)
    with sqlite3.connect(HOME/'edu.db') as db:
        db.executescript("""
        PRAGMA journal_mode=WAL;
        CREATE TABLE IF NOT EXISTS objects(seq INTEGER PRIMARY KEY,kind TEXT NOT NULL,id TEXT NOT NULL,body TEXT NOT NULL,UNIQUE(kind,id));
        CREATE INDEX IF NOT EXISTS bykind ON objects(kind,seq);
        CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY,role TEXT,expires INTEGER);
        CREATE TABLE IF NOT EXISTS keycheck(id INTEGER PRIMARY KEY,proof BLOB NOT NULL);
        """)
        row=db.execute("SELECT proof FROM keycheck WHERE id=1").fetchone()
        if not row:
            previous=sorted(HOME.glob('*.snapshot'))
            if previous:Fernet(key).decrypt(previous[-1].read_bytes())
            db.execute("INSERT INTO keycheck VALUES(1,?)",(Fernet(key).encrypt(b'eduloop'),))
        elif Fernet(key).decrypt(row[0])!=b'eduloop':raise RuntimeError('密钥校验失败')
    if os.name=='posix':(HOME/'edu.db').chmod(0o600)
def one(db,kind,key,default=None):
    r=db.execute('SELECT body FROM objects WHERE kind=? AND id=?',(kind,key)).fetchone()
    return json.loads(r[0]) if r else default
def allof(db,kind):
    return [json.loads(x[0]) for x in db.execute('SELECT body FROM objects WHERE kind=? ORDER BY seq',(kind,))]
def put(db,kind,key,val):
    db.execute('INSERT INTO objects(kind,id,body) VALUES(?,?,?) ON CONFLICT(kind,id) DO UPDATE SET body=excluded.body',(kind,key,dump(val)))
    return val
def rows(db):
    return [list(r) for r in db.execute('SELECT kind,id,body FROM objects ORDER BY seq')]
def snapshot(db):
    data=rows(db)
    payload=dict(schema=2,created=int(time.time()),rows=data,digest=sha(dump(data)))
    return Fernet((HOME/'key').read_bytes()).encrypt(dump(payload).encode())
def decode(blob):
    data=json.loads(Fernet((HOME/'key').read_bytes()).decrypt(blob))
    if data['schema'] not in (1,2) or not isinstance(data['rows'],list):raise ValueError('备份版本错误')
    if data['schema']==2 and data.get('digest')!=sha(dump(data['rows'])):raise ValueError('备份摘要无效')
    for row in data['rows']:
        if not isinstance(row,list) or len(row)!=3 or not all(isinstance(s,str) for s in row):raise ValueError('记录格式错误')
        json.loads(row[2])
    return data
def replace_rows(db,data):
    db.execute('DELETE FROM objects')
    db.executemany('INSERT INTO objects(kind,id,body) VALUES(?,?,?)',data['rows'])
    db.execute('DELETE FROM sessions')
def restore(db,blob):
    replace_rows(db,decode(blob))
@contextmanager
def staging(data):
    db=sqlite3.connect(':memory:')
    try:
        db.executescript("CREATE TABLE objects(seq INTEGER PRIMARY KEY,kind TEXT,id TEXT,body TEXT,UNIQUE(kind,id)); CREATE TABLE sessions(token TEXT);")
        replace_rows(db,data)
        yield db
    finally:db.close()
def daily(db):
    f=HOME/(datetime.now(timezone(timedelta(hours=8))).date().isoformat()+'.snapshot')
    if not f.exists() and db.execute('SELECT 1 FROM objects LIMIT 1').fetchone():
        atomic_write(f,snapshot(db))
        for old in sorted(HOME.glob('*.snapshot'))[:-7]:old.unlink()
@contextmanager
def transaction():
    db=sqlite3.connect(HOME/'edu.db',timeout=15)
    try:
        db.execute('PRAGMA synchronous=FULL')
        db.execute('BEGIN IMMEDIATE')
        yield db
        db.commit()
    except Exception:
        db.rollback();raise
    finally:db.close()
