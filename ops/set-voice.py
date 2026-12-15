"""Configure an existing TokenHub English key locally. Never log credentials."""
from pathlib import Path
import sys,os,tempfile
p=Path(sys.argv[1])
lines=p.read_text().splitlines()
def value(name):
    rows=[x.partition('=')[2].strip() for x in lines if x.partition('=')[0].strip()==name]
    if len(rows)>1:raise SystemExit('重复字段 '+name)
    return rows[0].strip('"').strip("'") if rows else ''
key=value('ENGLISH_KEY')
if not key or not key.isascii() or any(c not in 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-._~+/=' for c in key):
    raise SystemExit('请先核对 ENGLISH_KEY')
if value('ENGLISH_URL')!='https://tokenhub.tencentmaas.com/v1/chat/completions' or value('ENGLISH_MODEL')!='hy4-flash':
    raise SystemExit('英语模型并非预期的广州 TokenHub 配置，停止复制')
if value('VOICE_KEY') or value('VOICE_URL') or value('VOICE_MODEL'):
    raise SystemExit('已有语音配置，停止覆盖')
updates=dict(VOICE_MODEL='hy-asr-3.0',VOICE_URL='https://tokenhub.tencentmaas.com/v1/tenlai/asrproxy/hy/sentence_recognition',
             VOICE_KEY=key,VOICE_COST='"TokenHub 广州语音识别，按量目录价约 0.00022 元/秒，以实际账单为准"',
             VOICE_RETENTION='"英文录音由腾讯云处理，按 TokenHub 条款 2.14 在服务必要期间保留，存在法定及协议例外，无固定清除期限承诺"')
lines=[x for x in lines if x.partition('=')[0].strip() not in updates]
with tempfile.NamedTemporaryFile('w',dir=p.parent,delete=False) as f:
    f.write('\n'.join(lines+[k+'='+v for k,v in updates.items()])+'\n')
os.replace(f.name,p)
