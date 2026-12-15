import base64, io, os, unittest, wave
from unittest.mock import patch
import models

@patch.dict(os.environ,VOICE_URL=models.HY_ASR_URL,VOICE_MODEL='hy-asr-3.0',VOICE_KEY='synthetic')
class HyTests(unittest.TestCase):
    def audio(self,n=1600):
        b=io.BytesIO()
        with wave.open(b,'wb') as w:
            w.setparams((1,2,16000,0,'NONE','not compressed'))
            w.writeframes(bytes(n*2))
        return b.getvalue()
    @patch('models.httpx.Client')
    def test_hy(self,client):
        post=client.return_value.__enter__.return_value.post
        reply=post.return_value.json
        reply.return_value={'status':'completed','output':{'text':' Hello '}}
        raw=self.audio()
        self.assertEqual(models.transcript(raw,'audio/wav'),'Hello')
        post.assert_called_once_with(models.HY_ASR_URL,headers={'Authorization':'Bearer synthetic'},
            json=dict(model='hy-asr-3.0',source_type=1,data_len=len(raw),voice_encode_format='wav',
                      data=base64.b64encode(raw).decode()))
        reply.return_value={'status':'failed','output':{'text':'partial'}}
        with self.assertRaises(ValueError):models.transcript(raw,'audio/wav')
    @patch('models.httpx.Client')
    def test_refuse(self,client):
        for data,mime in [(self.audio(480001),'audio/wav'),(self.audio(),'audio/webm'),(self.audio()[:-1],'audio/wav')]:
            with self.assertRaises(ValueError):models.transcript(data,mime)
        with patch.dict(os.environ,VOICE_URL='https://wrong.invalid'):
            with self.assertRaises(ValueError):models.transcript(self.audio(),'audio/wav')
        client.assert_not_called()
