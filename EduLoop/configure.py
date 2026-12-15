"""Create local credentials once. Never include generated .env in release archives."""
import os,secrets,sys
os.umask(0o077)
from urllib.parse import urlsplit
from pathlib import Path
path=Path(__file__).resolve().parent/'.env'
origin=sys.argv[1].rstrip('/') if len(sys.argv)>1 else ''
if origin:
    u=urlsplit(origin)
    if u.scheme!='https' or not u.hostname or u.username or u.path or u.query or u.fragment or any(c.isspace() for c in origin):raise SystemExit('需要 HTTPS 站点根地址')
with path.open('x',encoding='utf8') as f:
    f.write('PUBLIC_ORIGIN='+origin+'\n')
    path.chmod(0o600)
    f.write('PARENT_PASSWORD='+secrets.token_urlsafe(20)+'\nSTUDENT_PASSWORD='+secrets.token_urlsafe(10)+'''
COOKIE_SECURE=1
REVIEW_POLICY=human
OCR_LANG=chi_sim+eng
REVIEW_URL=
REVIEW_MODEL=
REVIEW_KEY=
ENGLISH_URL=
ENGLISH_MODEL=
ENGLISH_KEY=
VOICE_URL=
VOICE_MODEL=
VOICE_KEY=
REVIEW_COST=
REVIEW_RETENTION=
ENGLISH_COST=
ENGLISH_RETENTION=
VOICE_COST=
VOICE_RETENTION=
''')
print('已生成 .env，请在服务器上单独查看口令，不要公开或提交到代码仓库。')
