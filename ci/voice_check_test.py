"""Offline ASR diagnostic tests with no external calls."""
from pathlib import Path
import contextlib, io, os, sys, runpy, json, base64
from unittest.mock import patch
import httpx
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'EduLoop'))
probe=runpy.run_path(str(root/'ops/voice-check.py'))
def test_probe():
    for http,body,expected in [
        (200,{'output':{'status':'completed','text':'Hello I like apples'}},'3/3'),
        (200,{'output':{'text':'some text'}},'other/missing'),
        (200,{'output':{'status':'completed','text':''}},'非空=False'),
        (401,{'error':{'code':'401002','message':'FAKE_SECRET'}},'401002'),
        (402,{'error':{'code':401008}},'401008'),
        (403,{'error':{'code':'403002'}},'403002'),
        (403,{'error':{'code':'403005'}},'403005'),
        (429,{'error':{'code':429001}},'429001'),
        (503,{},'服务端异常')]:
        def send(self,request,**kwargs):
            payload=json.loads(request.content)
            raw=base64.b64decode(payload['data'])
            assert raw.startswith(b'RIFF') and len(raw)==payload['data_len']==68364
            return httpx.Response(http,json=body,request=request)
        capture=io.StringIO()
        with patch.dict(os.environ,VOICE_KEY='FAKE_SECRET',VOICE_MODEL='hy-asr-3.0',VOICE_URL=probe['ENDPOINT']),patch.object(httpx.Client,'send',send),contextlib.redirect_stdout(capture):
            result=probe['diagnose']()
        assert expected in result and 'FAKE_SECRET' not in result+capture.getvalue(),expected
    print('9 ASR probe scenarios passed')
if __name__=='__main__':test_probe()
