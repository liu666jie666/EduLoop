import unittest
import test_core
from test_core import s,T,DAY
from rules import date,check
import rotation

class Rotation(unittest.TestCase):
    login=test_core.Api.login
    call=test_core.Api.call
    def setUp(self):
        test_core.Api.setUp(self)
        s.defaults.pop('rotation')

    def test_pool(self):
        data=self.call('state')
        self.assertEqual(data['bankSize'],len(s.questions))
        self.assertGreater(len(s.questions),2500)
        self.assertGreaterEqual(min(n['questionCount'] for n in data['nodes']),14)
        extra=[q for q in s.questions.values() if q.get('practice')]
        self.assertEqual(len({q['text'] for q in extra}),len(extra))
        for q in extra:
            self.assertIs(check(q,q['answer']),None if q['kind']=='manual' else True)
        for node in s.nodes.values():
            seen=set()
            pool=node['questions']
            for i in range(10):
                q=rotation.pick(pool,{k:1 for k in seen},{k:T for k in seen},T,str(i),None)
                self.assertNotIn(q['id'],seen)
                seen.add(q['id'])

    def test_reviewed_rotation(self):
        before=self.call('state',True)
        self.assertEqual(before['proposals'],self.call('state',True)['proposals'])
        t=next(t for t in before['proposals'] if t['qid'].startswith('rot-') and s.questions[t['qid']]['kind']=='number')
        self.call('authorize',True,signature=before['signature'],confirm=True)
        p=self.c.post('/api/start',json=dict(node=t['node'],closed=True)).json()
        x=p['items'][0]
        self.assertEqual(x['qid'],t['qid'])
        self.assertNotIn('key',x)
        self.call('submit',id=p['id'],revision=0,answers=['-999999'])
        self.call('grade',True,id=p['id'],marks={t['node']:dict(step='计算过程错误',rule='检查运算符')})
        s.clock=lambda:T+DAY*2
        self.login()
        redo=self.call('start',node=t['node'])
        self.assertEqual(redo['items'][0]['qid'],x['qid'])
        self.call('submit',id=redo['id'],revision=0,answers=[s.questions[x['qid']]['answer']])
        s.clock=lambda:T+DAY*6
        self.login()
        fresh=self.call('start',node=t['node'])
        self.assertNotEqual(fresh['items'][0]['qid'],x['qid'])

    def test_booking(self):
        day=str(date(T+DAY))
        self.call('approve_week',subject='数学',schedule=day,status=403)
        self.call('approve_week',True,subject='数学',schedule=str(date(T)),status=422)
        self.call('approve_week',True,subject='数学',schedule=day)
        a=self.call('state')['exams']['数学']
        self.assertEqual(a['scheduled'],day)
        self.assertFalse(a['approved'])
        s.clock=lambda:T+DAY
        self.login()
        self.assertTrue(self.call('state')['exams']['数学']['approved'])
        self.call('approve_week',True,subject='数学',on=False)
        self.assertFalse(self.call('state')['exams']['数学']['approved'])
        self.call('approve_week',True,subject='数学',schedule=str(date(T+2*DAY)))
        self.call('approve_week',True,subject='数学',schedule='')
        self.assertFalse(self.call('state')['exams']['数学']['scheduled'])

    def test_baseline(self):
        a=self.call('state')['exams']['数学']
        self.assertIn('本周和往周',a['reason'])
        self.assertFalse(a['baselineReason'])
        args=dict(kind='起点测验',closed=True,approved=True,subject='数学')
        self.call('start',status=403,**args)
        p=self.call('start',True,**args)
        self.assertEqual(len(p['items']),6)
        self.assertEqual(p['end']-p['start'],600)
        self.call('submit',id=p['id'],revision=0,answers=[s.questions[x['qid']]['answer'] for x in p['items']])
        state=self.call('state')
        self.assertFalse(state['report']['数学']['scores'])
        self.assertTrue(state['special'])
        self.call('start',True,status=422,**args)
        self.call('start',True,node='xc-040',status=422)

    def test_conflict(self):
        p=self.call('start',node='xc-040')
        self.call('submit',id=p['id'],revision=0,answers=[s.questions[p['items'][0]['qid']]['answer']])
        self.call('approve_week',True,subject='英语')
        reason=self.call('state')['exams']['英语']['reason']
        self.assertIn('专项',reason)
        self.assertEqual(self.c.post('/api/start',json=dict(kind='周测',subject='英语',closed=True)).json()['detail'],reason)
