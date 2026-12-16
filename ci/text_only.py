"""Verify typed practice without live cloud calls, in the temporary RC1 test copy."""
import os,sys,unittest,httpx
from pathlib import Path
from unittest.mock import patch
sys.path[:0]=[str(Path.cwd()),str(Path.cwd()/'tests')]
import test_core
from test_core import s

class TextOnly(unittest.TestCase):
    setUp=test_core.Api.setUp
    login=test_core.Api.login
    call=test_core.Api.call

    def practice(self,scene):
        self.call('chat',scene=scene,text='I played football yesterday.')
        self.call('chat',scene=scene,text='I played with a friend.')
        result=self.call('chat',scene=scene,text='I used the past tense.')
        self.assertTrue(result['feedback'])
        self.call('chat',scene=scene,text='Yesterday I played football with a friend.')
        self.login()
        self.assertTrue(self.call('state')['chats'][scene]['rewrite'])
        return result

    @patch('models.transcript')
    @patch('models.infer')
    def test_text_only(self,post,voice):
        for scene in s.dialogue.SCENES:
            self.assertFalse(self.practice(scene).get('model'))
        post.assert_not_called()
        voice.assert_not_called()

    @patch.dict(os.environ,REVIEW_POLICY='human',ENGLISH_URL='https://english.invalid',ENGLISH_MODEL='synthetic',VOICE_MODEL='synthetic',VOICE_URL='https://asr.invalid')
    @patch('models.transcript')
    def test_metered_service_unavailable(self,voice):
        self.call('permission',True,role='VOICE',on=True)
        self.call('permission',True,role='ENGLISH',on=True)
        # Patch only outbound inference, leaving the FastAPI test clients untouched.
        with patch('models.infer',side_effect=httpx.HTTPStatusError('402',request=httpx.Request('POST','https://english.invalid'),response=httpx.Response(402))) as infer:
            result=self.practice('yesterday')
            self.assertIn('使用本地反馈',result['feedback'])
            self.assertEqual(infer.call_count,1)
            self.assertEqual(infer.call_args.args[0],'ENGLISH')
        p=self.call('start',node='xc-040',closed=True)
        self.call('submit',id=p['id'],revision=0,answers=['56'])
        self.assertEqual(self.call('state')['history'][0]['correct'],1)
        voice.assert_not_called()

if __name__=='__main__':unittest.main()
