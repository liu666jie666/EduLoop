from test_core import s,T,DAY
import test_core,scoring,unittest,copy
from rules import check,index

class Rubric(unittest.TestCase):
    setUp=test_core.Api.setUp
    login=test_core.Api.login
    call=test_core.Api.call

    def test_arithmetic(self):
        for t in ['(2+3)×4=20','0.1+0.2=0.3','50%=1/2=0.5','-6+11−8=-3','1/3+1/6=1/2','（１＋２）÷２＝１.５']:
            self.assertIs(scoring.inspect(t),True,t)
        for t in ['3+4=5','1/2+1/3=2/5','2×2=4=3']:
            self.assertIs(scoring.inspect(t),False,t)
        for t in ['请说明','1/2÷1/4=2','1÷0=3','x=1','2²=4','1=','2**3=8','print(1)=1','1'*90+'=1','3厘米=30毫米']:
            self.assertIsNone(scoring.inspect(t),t)
    def test_pack_points(self):
        manual={k for k,q in s.questions.items() if q['kind']=='manual'}
        self.assertEqual({k for k in manual if not s.questions[k].get('practice')},set(scoring.EN))
        for k in manual:self.assertEqual(len(scoring.prepare(s.questions[k],'英语')['rubric']),3)
        for i in range(1,21):
            r=scoring.prepare(s.questions[f'xm-{i:02d}-2'],'数学')
            self.assertEqual(len(r['rubric']),2)
    def test_custom_policy(self):
        q=dict(kind='word',answer='color',matching=dict(ignoreCase=False,alternatives=['colour'],ignoreEndMark=True))
        self.assertTrue(check(q,'colour.'))
        self.assertFalse(check(q,'Color'))
        self.assertTrue(check(s.questions['xe-08-1'],'I’ll'))
        for bad in [dict(matching={'other':True}),dict(criteria=['A','A']),dict(criteria=[])]:
            pack=copy.deepcopy(s.pack);pack['nodes'][0]['questions'][0].update(bad)
            with self.assertRaises(ValueError):index(pack)
    def test_english_incomplete(self):
        k='xc-039'
        p=self.call('start',node=k,closed=True)
        self.assertEqual(len(p['items'][0]['rubric']),3)
        for field in ('original','key','keyId','hintText'):self.assertNotIn(field,p['items'][0])
        self.call('submit',id=p['id'],answers=['I play.'],revision=0)
        for m in [dict(ok=True),dict(points=[True]*3,steps=[]),dict(confirmed=True,points=[True,1,True],steps=[]),dict(confirmed=True,points=[True],steps=[])]:
            self.call('grade',True,status=422,id=p['id'],marks={k:m})
        self.assertIn(k,self.call('state')['pending'])
        self.assertFalse(self.call('trace',True)['events'])
        m=dict(confirmed=True,points=[True,False,False],steps=[],step='只有一句',rule='需要两项活动')
        item=self.call('grade',True,id=p['id'],marks={k:m})['items'][0]
        self.assertFalse(item['ok'])
        self.assertEqual(item['marks']['points'],m['points'])
        event=self.call('trace',True)['events'][0]
        self.assertEqual(event['gradedBy'],'家长')
        self.assertEqual(event['keyId'],item['keyId'])
    def test_math_draft(self):
        k='xc-040';p=self.call('start',node=k)
        args=dict(id=p['id'],answers=['56'],workings=['7×8=54\n换一种方法'])
        self.call('draft',revision=0,**args)
        self.assertEqual(self.call('state')['run']['items'][0]['working'],args['workings'][0])
        self.call('submit',revision=0,status=409,**args)
        x=self.call('submit',revision=1,**args)['items'][0]
        self.assertIs(x['objective'],True)
        self.assertIsNone(x['ok'])
        self.assertEqual([l['equal'] for l in x['lines']],[False,None])
        self.call('submit',revision=1,id=p['id'],answers=['56'],workings=['7×8=56'],status=409)
        m=dict(confirmed=True,points=[True],steps=[True,True])
        self.call('grade',True,id=p['id'],marks={k:m},status=422)
        m.update(steps=[False,True],step='第1步乘积为54',rule='七八五十六')
        x=self.call('grade',True,id=p['id'],marks={k:m})['items'][0]
        self.assertFalse(x['ok'])
    def test_process_missing(self):
        k='xm-03'
        for i,ans in enumerate(['28','120','60']):
            s.clock=lambda:T+2*i*DAY
            self.login()
            p=self.call('start',node=k,closed=True)
            x=self.call('submit',id=p['id'],revision=0,answers=[ans])['items'][0]
        self.assertIsNone(x['ok'])
        self.assertEqual(len(x['rubric']),2)
        m=dict(confirmed=True,points=[True,True],steps=[])
        self.call('grade',True,status=422,id=p['id'],marks={k:m})
        m.update(points=[False,False],step='未交过程',rule='需说明价格差的计算依据')
        self.assertFalse(self.call('grade',True,id=p['id'],marks={k:m})['items'][0]['ok'])
    def test_wrong_final_stays_wrong(self):
        k='xc-040';p=self.call('start',node=k)
        self.call('submit',id=p['id'],revision=0,answers=['57'],workings=['7×8=56'])
        m=dict(confirmed=True,points=[True],steps=[True],step='答成57',rule='核对乘积')
        self.assertFalse(self.call('grade',True,id=p['id'],marks={k:m})['items'][0]['ok'])
    def test_import_steps(self):
        a=dict(part='1',source='sample',answer='12',text='2×7',working='2×7=12')
        self.assertEqual(self.call('inbox',True,**a)['working'],a['working'])
        self.call('inbox',True,status=409,**dict(a,working='2×7=14'))
    def test_superscript_not_digit(self):
        self.assertFalse(check(dict(kind='number',answer='22',text='数值'),'2²'))
        self.assertTrue(check(dict(kind='number',answer='22',text='数值'),'２２'))
    def test_english_evidence_revoke(self):
        self.call('config',True,accepted=True)
        k='xc-039'
        def node():
            return next(n for n in self.call('state')['nodes'] if n['id']==k)
        for i in range(2):
            s.clock=lambda:T+2*i*DAY;self.login()
            p=self.call('start',node=k,closed=True)
            a=['I play. I read.','I walked. I read.'][i]
            self.call('submit',id=p['id'],answers=[a],revision=0)
            self.assertIsNone(node()['proof'])
            m=dict(confirmed=True,points=[True]*3,steps=[])
            x=self.call('grade',True,id=p['id'],marks={k:m})['items'][0]
        self.assertEqual(node()['proof']['event'],x['event'])
        self.call('revoke',True,event=x['event'],reason='评分有误')
        self.assertIsNone(node()['proof'])
    def test_legacy_pending(self):
        k='xc-039'
        p=self.call('start',node=k)
        self.call('submit',id=p['id'],revision=0,answers=['I play. I read.'])
        with s.transaction() as db:
            old=s.one(db,'paper',p['id'])
            for attr in ['working','scoreVersion','math','rubric','keyId','lines','original','objective']:
                old['items'][0].pop(attr,None)
            s.put(db,'paper',p['id'],old)
        x=self.call('grade',True,id=p['id'],marks={k:dict(ok=True)})
        self.assertEqual(x['status'],'已完成')
