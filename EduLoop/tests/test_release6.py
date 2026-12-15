from test_core import s, T, ev, DAY
import test_core,unittest,os,io,base64
from unittest.mock import patch
from PIL import Image,ImageDraw,ImageFont
from rules import check

class Release(unittest.TestCase):
    setUp=test_core.Api.setUp
    login=test_core.Api.login
    call=test_core.Api.call
    def test_sheet(self):
        img=Image.new('RGB',(1200,480),'white')
        draw=ImageDraw.Draw(img)
        font=ImageFont.load_default(size=62)
        for i,text in enumerate(['1. Find the sum of 23 and 45','2. Find the sum of 80 and 33','3. Find the sum of 75 and 12']):
            draw.text((35,i*130+30),text,font=font,fill='black')
        data=io.BytesIO();img.save(data,format='PNG')
        result=self.call('photo',True,image=base64.b64encode(data.getvalue()).decode())
        self.assertEqual([x['part'] for x in result['groups']],['1','2','3'],result['lines'])
        for g in result['groups']:
            self.assertTrue(all(0<=v<=1 for v in g['rows'][0]['rect']))
        self.assertNotIn('image',result)
    def test_group(self):
        group=s.capture.group([dict(text=t,confidence=c) for t,c in [('1. 3.14 × 2',95),('答：6.28',93),('（2）填空',50),('第3题 test',95)]])
        self.assertEqual(group[0]['answer'],'6.28')
        self.assertEqual(len(group),3)
        self.assertTrue(group[1]['uncertain'])
        self.assertEqual(s.capture.group([dict(text='3.14',confidence=95)])[0]['part'],'待核1')
    def test_atomic(self):
        row=dict(text='1 + 2',part='1',answer='5')
        self.call('batch',status=403,source='demo',rows=[row])
        self.call('batch',True,source='demo',rows=[row])
        r=self.call('batch',True,source='demo',rows=[row])
        self.assertEqual(r,dict(added=0,duplicates=1))
        self.call('batch',True,status=409,source='demo',rows=[dict(row,part='2'),dict(row,answer='4')])
        self.assertEqual(len(self.call('state',True)['inbox']),1)
        self.assertEqual(len(self.call('trace',True)['events']),0)
    def test_full_variant(self):
        k='xc-040'
        self.call('config',True,accepted=True)
        def openq(t):
            s.clock=lambda:t;self.login()
            return self.call('start',node=k,closed=True)
        a=openq(T)
        self.call('submit',id=a['id'],answers=['63'],revision=0)
        self.call('grade',True,id=a['id'],marks={k:dict(step='乘积错误',rule='缺少口诀')})
        r=self.call('state',True)
        self.assertNotIn('variants',self.call('state'))
        q=r['variants'][0]
        self.assertEqual(q['focus'],'基础')
        self.call('variant',id=q['id'],verified=True,status=403)
        self.call('variant',True,id=q['id'],verified=True)
        self.assertFalse(self.call('state',True)['variants'])
        b=openq(T+DAY)
        self.assertEqual(a['items'][0]['qid'],b['items'][0]['qid'])
        self.call('submit',id=b['id'],answers=['56'],revision=0)
        c=openq(T+3*DAY)
        self.assertEqual(c['items'][0]['qid'],q['id'])
        self.assertNotIn('key',c['items'][0]);self.assertNotIn('original',c['items'][0])
        end=self.call('submit',id=c['id'],answers=[q['answer']],revision=0)
        self.assertTrue(end['items'][0]['ok'])
        self.assertEqual(self.call('state')['nodes'][40]['proof']['question'],q['id'])
    def test_variant_keys(self):
        covered=set()
        for k in s.nodes:
            for i in range(8):
                for f in ['基础','迁移']:
                    q=s.variants.proposal(ev(k,T),i,f)
                    if q:
                        covered.add(k)
                        self.assertIs(check(q,q['answer']),None if q['kind']=='manual' else True,q)
        self.assertEqual(covered,set(s.nodes))
    def test_voice(self):
        data=dict(audio=base64.b64encode(bytes.fromhex('1a45dfa3')+b'x'*80).decode(),mime='audio/webm')
        with patch.dict(os.environ,VOICE_URL='https://voice.invalid/audio',VOICE_MODEL='demo'),patch('models.transcript',return_value='I read a book.') as stt:
            self.call('transcribe',status=403,**data)
            stt.assert_not_called()
            self.call('permission',True,role='VOICE',on=True)
            self.assertTrue(self.call('state')['voice'])
            r=self.call('transcribe',**data)
            self.assertEqual(r['text'],'I read a book.')
            self.assertEqual(self.call('state')['chats']['yesterday'],{})
            c=self.call('chat',text=r['text'])
            self.assertIn('story',c['question'])
            self.assertNotIn('feedback',c)
            self.call('permission',True,role='VOICE',on=False)
            self.call('transcribe',status=403,**data)
            stt.assert_called_once()
    def test_trial(self):
        with s.transaction() as db:
            for i,n in enumerate([4,4,3,3,3]):
                t=T+(i-2)*7*DAY
                if t>T:break
                s.put(db,'paper',str(i),dict(id=str(i),kind='周测',status='已完成',start=t,submitted=t+60,end=t+120,verified=True,closed=True,items=[dict(node='xc-040',qid='b40-0',ok=j<n) for j in range(6)]))
        self.call('trial',op='start',status=403)
        item=self.call('trial',True,op='start',subject='数学',minutes=15)
        self.call('config',True,minutes=30,status=409)
        self.call('trial',True,op='keep',id=item['id'],status=422)
        with s.transaction() as db:
            for i in [1,2]:
                t=T+i*7*DAY
                s.put(db,'paper','after'+str(i),dict(id='after'+str(i),kind='周测',status='已完成',start=t,submitted=t+60,end=t+120,verified=True,closed=True,items=[dict(node='xc-040',qid='b40-0',ok=j<3) for j in range(6)]))
        s.clock=lambda:T+14*DAY+120;self.login()
        self.assertIn('建议撤销',self.call('state',True)['trial']['status'])
        self.call('trial',True,op='undo',id=item['id'])
        self.assertEqual(self.call('state')['config']['minutes'],20)
    def test_health(self):
        self.assertNotIn('health',self.call('state'))
        health=self.call('state',True)['health']
        self.assertIn('eng',health['languages'])
        self.assertNotIn(os.environ['PARENT_PASSWORD'],str(health))
    def test_bad_clip(self):
        with patch.dict(os.environ,VOICE_URL='https://voice.invalid/audio',VOICE_MODEL='test'),patch('models.transcript') as mock:
            self.call('permission',True,role='VOICE',on=True)
            self.call('transcribe',status=422,audio=base64.b64encode(b'bad'*50).decode(),mime='audio/webm')
            mock.assert_not_called()
