import unittest,os,tempfile,base64,io,copy,json
from datetime import datetime
from unittest.mock import patch
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
from fastapi.testclient import TestClient
tmp=tempfile.TemporaryDirectory(dir='.')
os.environ.update(EDU_HOME=tmp.name,PARENT_PASSWORD='family-password',STUDENT_PASSWORD='student-pass',COOKIE_SECURE='0',OCR_LANG='eng')
import service as s
from storage import transaction
from rules import *
T=int(datetime(2026,12,15,9,tzinfo=TZ).timestamp())
def ev(k,t,ok=True,base=None,**kwargs):
    obj=dict(id=str(t)+k,node=k,time=t,start=t,mode='复测',hint=False,closed=True,anchor=base,approved=True,ok=ok,exam=0,depth=1,rule=VERSION,graph='xc',qid='b0-0')
    return dict(obj,**kwargs)
class Rules(unittest.TestCase):
    def test_dependencies(self):
        p='xc-042';n='xc-001';d='xc-002'
        e=[ev(p,T),ev(n,T),ev(d,T),ev(p,T+DAY,base=T),ev(n,T+DAY,base=T),ev(d,T+DAY,base=T)]
        run=lambda:replay(s.graph,e)
        self.assertEqual(run()[d]['color'],'绿')
        e.append(ev(p,T+DAY+1,False)); self.assertEqual(run()[d]['color'],'黄')
        self.assertNotIn(d,[x['node'] for x in queue(s.graph,run(),T+4*DAY)])
        e.append(ev(p,T+DAY+2));self.assertEqual(run()[d]['color'],'黄')
    def test_streak(self):
        p='xc-042';k='xc-001'
        e=[ev(p,T),ev(p,T+DAY,base=T),ev(k,T+DAY+1,False)]
        self.assertEqual(replay(s.graph,e)[p]['color'],'绿')
        e.append(ev(k,T+DAY+2,False))
        self.assertEqual(replay(s.graph,e)[p]['color'],'黄')
        e.append(ev(k,T+DAY+3,False))
        self.assertFalse(replay(s.graph,e)[p]['suspect'])
    def test_evidence(self):
        k='xc-040'
        for gap,kwargs,green in [(DAY-1,{},False),(DAY,{},True),(DAY,{'hint':True},False),(DAY,{'closed':False},False),(DAY,{'approved':False},False),(DAY,{'mode':'练习'},False),(DAY,{'start':T+3600},False)]:
            x=replay(s.graph,[ev(k,T),ev(k,T+gap,base=T,**kwargs)])[k]
            self.assertEqual(x['color']=='绿',green)
    def test_grading(self):
        for q in s.questions.values():self.assertIs(check(q,q['answer']),None if q['kind']=='manual' else True)
        for v in ['3/0','0.6米','0.60000001','60%']:self.assertFalse(check(s.questions['b1-1'],v))
        self.assertTrue(check(s.questions['b1-1'],'６/１０'))
    def test_schedule(self):
        self.assertEqual([spacing(0,True,False,T,T+g*DAY) for g in (7,30,365)],[2,7,30])
        self.assertTrue(trend([(1,.8),(8,.8),(15,.6)]))
        self.assertFalse(trend([(1,.8),(8,.8),(22,.6)]))
    def test_graph_errors(self):
        for parent in ['bad','xc-000']:
            p=copy.deepcopy(s.pack);p['nodes'][0]['parents']=[parent]
            with self.assertRaises(ValueError):index(p)
    def test_week(self):
        st=replay(s.graph,[])
        now=T+4*DAY
        for i in range(6):
            st['xc-%03d'%i].update(anchor=now-(2 if i<3 else 8)*DAY,color='黄')
        tasks=queue(s.graph,st,now)
        self.assertEqual(len(s.make_week(st,tasks,now,'数学')),6)
        self.assertFalse(s.make_week(st,tasks,now,'英语'))
class Api(unittest.TestCase):
    def setUp(self):
        # Legacy scoring fixtures use the fixed sequence and known answers.
        stable=patch.dict(s.defaults,rotation=False)
        stable.start()
        self.addCleanup(stable.stop)
        s.clock=lambda:T
        s.attempts.clear()
        with transaction() as db:
            db.execute('delete from objects');db.execute('delete from sessions')
        self.p,self.c=[TestClient(s.app,headers={'x-edu':'1'}) for _ in range(2)]
        self.login()
    def login(self):
        for cl,role,pw in [(self.p,'parent','family-password'),(self.c,'student','student-pass')]:
            self.assertEqual(cl.post('/api/login',json=dict(role=role,password=pw)).status_code,200)
    def call(self,action,parent=False,status=200,**data):
        if action=='start' and not parent and os.environ.get('REVIEW_POLICY','human')=='human':
            self.call('authorize',True,signature=self.call('state',True)['signature'],confirm=True)
        r=(self.p if parent else self.c).post('/api/'+action,json=data)
        self.assertEqual(r.status_code,status,r.text[:300])
        return r.json()
    def test_roles(self):
        for k in ('grade','photo','backup','restore','daily','config','trace','delete','revoke','inbox','confirm'):
            self.call(k,status=403)
        self.assertEqual(TestClient(s.app).post('/api/state',json={}).status_code,403)
    def test_retest_revoke(self):
        self.call('config',True,accepted=True)
        a=self.call('start',node='xc-040',closed=True)
        self.assertNotIn('key',a['items'][0])
        b=dict(id=a['id'],revision=0,answers=['56'],is_delayed=True)
        self.call('submit',**b);self.call('submit',**b)
        self.call('submit',status=409,id=a['id'],revision=0,answers=['11'])
        self.assertEqual(self.call('state')['nodes'][40]['color'],'黄')
        s.clock=lambda:T+2*DAY
        self.login()
        a=self.call('start',node='xc-040',closed=True)
        self.call('submit',id=a['id'],revision=0,answers=['8'])
        x=self.call('state')['nodes'][40]
        self.assertEqual(x['color'],'绿')
        self.call('revoke',True,event=x['proof']['event'],reason='外部提示')
        self.assertEqual(self.call('state')['nodes'][40]['color'],'黄')
    def test_expiration(self):
        a=self.call('start',node='xc-040',closed=True)
        self.call('draft',id=a['id'],answers=['56'],revision=0)
        self.call('draft',id=a['id'],answers=['12'],revision=0,status=409)
        s.clock=lambda:T+1201
        p=self.call('submit',id=a['id'],revision=0,answers=['2'])
        self.assertEqual(p['items'][0]['answer'],'56')
    def test_manual_and_wrong(self):
        a=self.call('start',node='xc-039')
        p=self.call('submit',id=a['id'],answers=['I play. I read.'],revision=0)
        self.assertEqual(p['status'],'待核分')
        self.call('grade',True,id=a['id'],marks={'xc-039':dict(confirmed=True,points=[True]*3,steps=[])})
        a=self.call('start',node='xc-040')
        self.call('submit',id=a['id'],answers=['0'],revision=0)
        self.call('grade',True,id=a['id'],marks={'xc-040':dict(step='粗心',rule='乘法')},status=422)
        self.call('grade',True,id=a['id'],marks={'xc-040':dict(step='记错乘积',rule='口诀')})
        self.call('start',node='xc-001',status=409)
    def test_ocr(self):
        im=Image.new('RGB',(900,200),'white')
        ImageDraw.Draw(im).text((20,20),'12 + 23 = 35',font=ImageFont.load_default(size=72),fill='black')
        f=io.BytesIO();im.save(f,format='PNG')
        x=self.call('photo',True,image=base64.b64encode(f.getvalue()).decode())
        self.assertIn('23',''.join(x['lines']))
        payload=dict(source=x['source'],part='1',text='12+23',answer='33')
        a=self.call('inbox',True,**payload);self.assertEqual(self.call('inbox',True,**payload),a)
        self.call('inbox',True,**dict(payload,part='2'))
        self.assertEqual(len(self.call('state',True)['inbox']),2)
    def test_summary(self):
        for t in ['I played.','I was happy.']:
            self.assertNotIn('feedback',self.call('chat',text=t))
        self.call('chat',text=' ',status=422)
        self.assertIn('feedback',self.call('chat',text='I used played.'))
    def test_backup(self):
        self.call('config',True,budget=9)
        blob=self.p.post('/api/backup',json={}).content
        self.call('config',True,budget=10)
        self.call('restore',True,confirm='恢复',blob=base64.b64encode(blob[:-8]).decode(),status=422)
        self.assertEqual(self.call('state')['config']['budget'],10)
        self.call('restore',True,confirm='恢复',blob=base64.b64encode(blob).decode())
        self.login()
        self.assertEqual(self.call('state')['config']['budget'],9)
    def test_timeout(self):
        with patch('service.subprocess.run',side_effect=s.subprocess.TimeoutExpired('worker',3)):
            self.call('start',node='xc-040',status=409)
        a=self.call('state',True)
        self.assertEqual(len(a['audits']),2);self.assertFalse(a['run'])
    def test_mock(self):
        a=self.call('start',True,kind='模拟',form='A',approved=True)
        self.assertEqual(len(a['items']),20)
        self.call('hint',id=a['id'],revision=0,status=422)
        self.call('submit',id=a['id'],answers=['']*20,revision=0)
        self.assertEqual(self.call('state',True)['reviews'][0]['status'],'待核分')
    def test_rest(self):
        s.clock=lambda:T+12*3600;self.login()
        self.call('start',node='xc-040',status=422)
    def test_approval(self):
        self.assertEqual(self.c.post('/api/start',json={'node':'xc-040'}).status_code,409)
        a=self.call('state',True)
        self.call('config',True,budget=3)
        self.call('authorize',True,signature=a['signature'],confirm=True,status=409)
    def test_input_exact(self):
        a=self.call('inbox',True,text='9 × 7 = ?',answer='62',source='sheet',part='2')
        self.call('confirm',True,id=a['id'],text=a['text'],answer='62',key='63',node='xc-040',step='把乘积写成62',rule='七九六十三')
        s.clock=lambda:T+DAY;self.login()
        p=self.call('start',node='xc-040',closed=True)
        self.assertEqual(p['items'][0]['text'],a['text'])
        self.assertNotIn('63',json.dumps(p['items'][0].get('original')))
        self.assertNotIn('original',p['items'][0])
        self.call('submit',id=p['id'],revision=0,answers=['63'],workings=['9×7=63'])
        self.call('grade',True,id=p['id'],marks={'xc-040':dict(confirmed=True,points=[True]*3,steps=[True])})
        self.assertFalse(self.call('state')['wrong'])
    def test_agent(self):
        with patch.dict(os.environ,{'REVIEW_POLICY':'agent','REVIEW_MODEL':'abc','REVIEW_URL':'https://model.invalid/review'}),patch('models.infer',return_value='{"result":"fail","reasons":["BLOCKED"]}') as agent:
            self.call('start',node='xc-040',status=409)
            agent.assert_not_called()
            self.call('permission',True,role='REVIEW',on=True)
            self.call('start',node='xc-040',status=409)
            self.assertEqual(agent.call_count,2)
            agent.return_value='{"result":"pass","reasons":[]}'
            self.call('start',node='xc-040')
    def test_hints(self):
        a=self.call('start',node='xc-040',closed=True)
        self.call('hint',id=a['id'],revision=0)
        self.call('submit',id=a['id'],revision=1,answers=['56'])
        self.call('grade',True,id=a['id'],marks={'xc-040':dict(step='不会求积',rule='乘法口诀')})
        self.assertEqual(self.call('state')['nodes'][40]['color'],'黄')
    def test_special_week(self):
        with transaction() as db:
            for i in range(6):
                x=ev('xc-%03d'%i,T-(1 if i<3 else 8)*DAY,False,qid='b%d-0'%i)
                s.put(db,'event',x['id'],x)
        self.call('approve_week',True,subject='数学')
        # An upstream red removes the downstream tasks rather than allowing an invalid sheet.
        self.call('start',kind='周测',subject='数学',closed=True,status=422)
    def test_delete(self):
        self.call('config',True,budget=16)
        self.call('daily',True,sleep=9,wake='07:00',blocks=1,fatigue=2,plan='明天七点先练一道题')
        self.call('delete',True,confirm='删除全部记录')
        self.call('state',status=401)
        self.assertFalse(list(s.HOME.glob('*.snapshot')))
    def test_weekly_eligible_and_report(self):
        self.call('config',True,accepted=True)
        with transaction() as db:
            for i in range(40,46):
                x=ev('xc-%03d'%i,T-(1 if i<3 else 8)*DAY,False,qid='b%d-0'%i)
                # use six independent on-graph anchors with earlier positive practice
                x['ok']=True
                x['time']=x['start']=T-(0 if i<43 else 8)*DAY
                s.put(db,'event',x['id'],x)
        s.clock=lambda:T+2*DAY
        self.login()
        self.call('approve_week',True,subject='数学')
        a=self.call('start',kind='周测',subject='数学',closed=True)
        answers=[s.questions[i['qid']]['answer'] for i in a['items']]
        self.call('submit',id=a['id'],revision=0,answers=answers[:4]+['',''])
        marks={x['node']:dict(step='未作答',rule='等待诊断') for x in a['items'][4:]}
        self.call('grade',True,id=a['id'],marks=marks,confirmed=True)
        self.assertEqual(self.call('state')['report']['数学']['scores'][-1]['correct'],4)
    def test_renders(self):
        import shutil
        if not shutil.which('node'):self.skipTest('node not installed')
        a=self.call('start',node='xc-040')
        self.call('submit',id=a['id'],answers=['1'],revision=0)
        f=s.HOME/'render.json'
        f.write_text(json.dumps(self.call('state',True)))
        s.subprocess.run(['node','tests/render.js',str(f)],check=True)
    def test_new_pack(self):
        self.assertEqual(len(s.nodes),82)
        self.assertEqual(sum(not q.get('practice') for q in s.questions.values()),234)
        self.call('config',True,accepted=True)
        k='xm-03'
        def run(a):
            paper=self.call('start',node=k,closed=True)
            self.call('submit',id=paper['id'],revision=0,answers=[a])
            return paper['items'][0]['qid']
        self.assertEqual(run('28'),'xm-03-0')
        s.clock=lambda:T+2*DAY;self.login()
        self.assertEqual(run('120'),'xm-03-1')
        st=self.call('state')
        node=next(n for n in st['nodes'] if n['id']==k)
        self.assertIsNone(node['proof'])
        self.assertEqual(node['color'],'黄')
        s.clock=lambda:T+4*DAY;self.login()
        self.assertEqual(run('60'),'xm-03-2')
    def test_remediation(self):
        def wrong(k):
            p=self.call('start',node=k)
            self.call('submit',id=p['id'],revision=0,answers=['0'])
            self.call('grade',True,id=p['id'],marks={k:dict(step='第一步',rule='未约分')})
        wrong('xc-001');wrong('xc-042')
        msg=next(x for x in self.call('state')['diagnostics'] if x['node']=='xc-001')
        self.assertEqual(msg['paths'],[['xc-042','xc-001']])
        self.assertEqual(msg['kind'],'前置修复')
    def test_dialogue(self):
        for k in s.dialogue.SCENES:
            for i,text in enumerate(['It is cold.','I like summer.']):
                a=self.call('chat',scene=k,text=text,version=i)
                self.assertNotIn('feedback',a)
            self.call('chat',scene=k,text='重复',version=1,status=409)
            c=self.call('chat',scene=k,text='我说了天气。',version=2)
            self.assertIn('feedback',c)
            self.call('chat',scene=k,text='I like winter.',version=3)
        self.assertEqual(len(self.call('state')['chats']),12)
    def test_fresh_paper(self):
        p=self.call('start',node='xc-020')
        self.call('submit',id=p['id'],revision=0,answers=['5000'])
        s.clock=lambda:T+DAY;self.login()
        m=self.call('start',True,kind='模拟',approved=True,form='A')
        self.assertEqual(m['items'][0]['qid'],'b20-2')
        self.assertFalse(m['limited'])
    def test_review_revision(self):
        with patch.dict(os.environ,{'REVIEW_POLICY':'agent','REVIEW_MODEL':'abc','REVIEW_URL':'https://model.invalid/review'}),patch('models.review',side_effect=[['ITEM:xc-020'],[]]):
            self.call('permission',True,role='REVIEW',on=True)
            m=self.call('start',True,kind='模拟',approved=True,form='A')
            self.assertEqual(m['items'][0]['qid'],'b20-2')
            a,b=self.call('state',True)['audits']
            self.assertEqual(a['previous'],b['id'])
            self.assertNotEqual(a['digest'],b['digest'])
            self.assertEqual([b['result'],a['result']],['fail','pass'])
    def test_no_bypass(self):
        with patch.dict(os.environ,{'REVIEW_POLICY':'agent','REVIEW_MODEL':'abc','REVIEW_URL':'https://model.invalid/review'}),patch('models.review',side_effect=[['EVIDENCE'],[]]):
            self.call('permission',True,role='REVIEW',on=True)
            self.call('start',node='xc-020',status=409)
            self.assertIsNone(self.call('state')['run'])
    def test_old_migration(self):
        with transaction() as db:
            s.put(db,'meta','pack','xc-2026-12.1')
            s.put(db,'event','old',ev('xc-040',T-100,qid='b40-0'))
            s.put(db,'permission','REVIEW',True)
        state=self.call('state')
        self.assertEqual(state['packVersion'],s.pack['version'])
        self.assertEqual(state['nodes'][40]['count'],1)
        self.assertTrue((s.HOME/'v04-before-upgrade.bin').exists())
        with transaction() as db:self.assertIsNone(s.one(db,'permission','REVIEW'))
    def test_cohort_and_draw(self):
        from metrics import weekly_quality
        days=T-16*DAY
        events=[ev('xc-040',days),ev('xc-040',days+DAY,base=days),ev('xc-042',T-3*DAY,False)]
        st=replay(s.graph,events)
        old=weekly_quality(s.graph,events,st,T)['数学']
        self.assertEqual(old['sample'],['xc-040'])
        self.assertEqual(old['tested'],0)
        self.assertEqual(old['opening'],1)
        events.extend([ev('xc-040',T,base=days+DAY),ev('xc-042',T,base=T-3*DAY)])
        current=weekly_quality(s.graph,events,replay(s.graph,events),T)['数学']
        self.assertEqual(current['sample'],old['sample'])
        self.assertEqual((current['passed'],current['tested'],current['resolved']),(1,1,1))
    def test_no_samples_for_late_hint(self):
        days=T-16*DAY
        events=[ev('xc-040',days),ev('xc-040',days+DAY,base=days),
                ev('xc-040',T,base=days+DAY,hint=True)]
        st=replay(s.graph,events)
        quality=s.weekly_quality(s.graph,events,st,T)['数学']
        self.assertFalse(quality['available'])
        self.assertEqual(quality['tested'],0)
    def test_all_questions_exposed(self):
        n=s.nodes['xc-021']
        for f in ['A','B']:
            q=s.choose(n,f,{q['id'] for q in n['questions']})
            self.assertEqual(q['id'],n['questions'][int(f=='B')]['id'])
    def test_school_gate(self):
        self.call('config',True,accepted=True)
        st=self.call('state')
        self.assertEqual(sum(n['scope']=='六下待核' for n in st['nodes']),30)
        self.assertEqual(sum(n['questionCount'] for n in st['nodes']),234)
    def test_binding_invalidation(self):
        self.call('config',True,accepted=True)
        k='xm-03'
        args=dict(node=k,version=s.pack['version'],previous='',active=True,edition='模拟版',unit='测试',page='18')
        self.call('book',status=403,**args)
        x=self.call('book',True,**args)
        self.call('book',True,status=409,**args)
        for t,ans in [(T,'28'),(T+2*DAY,'120')]:
            s.clock=lambda:t;self.login()
            p=self.call('start',node=k,closed=True)
            self.call('submit',id=p['id'],answers=[ans],revision=0)
        def state():
            return next(x for x in self.call('state')['nodes'] if x['id']==k)
        self.assertEqual(state()['color'],'绿')
        self.call('book',True,**dict(args,previous=x['uid'],active=False))
        self.assertFalse(state()['eligible'])
        self.assertIsNone(state()['proof'])
        self.call('book',True,**args)
        self.assertEqual(state()['color'],'黄')
