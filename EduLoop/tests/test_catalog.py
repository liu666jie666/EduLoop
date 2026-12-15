from test_core import s,T,DAY
import test_core,unittest,copy,json,base64

class Catalog(unittest.TestCase):
    login=test_core.Api.login
    call=test_core.Api.call
    def setUp(self):
        test_core.Api.setUp(self)
        self.d=self.call('catalog',True,op='example')
    def act(self,op,rev=0,version=1,status=200,**kw):
        return self.call('catalog',True,op=op,revision=rev,code='demo5',version=version,status=status,confirm=True,**kw)
    def install(self,doc=None,rev=0):
        doc=doc or self.d
        preview=self.act('preview',rev,document=doc)
        return self.act('install',rev,document=doc,token=preview['token'])
    def second(self):
        doc=copy.deepcopy(self.d);doc['version']=2
        doc['nodes'][0]['questions'].append(dict(id='demo5-p3',text='计算 1.2 × 3',answer='3.6',hint='12 × 3 后换算。',level=1,kind='number'))
        return doc
    def test_preview_and_access(self):
        self.call('catalog',op='example',status=403)
        self.call('catalog',op='read',code='demo5',version=1,status=403)
        p=self.act('preview',document=self.d)
        self.assertEqual(p['questions'],4)
        self.assertEqual(len(self.call('state')['nodes']),82)
        self.d['title']='改变预览'
        self.act('install',document=self.d,token=p['token'],status=422)
        self.assertFalse(self.call('state',True)['catalog']['releases'])
        self.install()
        self.assertEqual(self.act('read'),self.d)
        self.act('disable',status=409)
        self.assertNotIn('catalog',self.call('state'))
    def test_bad_packages(self):
        for path,value in [(('version',),2),(('base',),'old'),(('code',),'xc'),(('links',),{'demo5-dec':['no']}),
                           (('nodes',1,'id'),'demo5-dec'),(('nodes',0,'parents'),['demo5-cost']),
                           (('nodes',0,'parents'),['demo5-missing']),(('nodes',0,'questions',1,'id'),'demo5-p1'),
                           (('nodes',1,'questions',1,'level'),0),(('nodes',1,'questions',0,'answer'),'???')]:
            d=copy.deepcopy(self.d);cur=d
            for k in path[:-1]:cur=cur[k]
            cur[path[-1]]=value
            self.act('preview',document=d,status=422)
        self.assertEqual(len(self.call('state')['nodes']),82)
        self.call('start',node='xc-040')
    def test_base_exam(self):
        initial=self.call('state',True)
        self.call('authorize',True,signature=initial['signature'],confirm=True)
        self.install()
        new=self.call('state')
        self.assertFalse(new['authorized'])
        self.assertEqual(initial['nodes'],new['nodes'][:82])
        self.assertEqual(len(new['nodes']),84)
        a=self.call('start',True,kind='模拟',form='A',approved=True)
        want=[n['questions'][0]['id'] for n in s.nodes.values() if n['scope']=='综合']
        self.assertEqual([x['qid'] for x in a['items']],want)
        self.assertEqual(len(want),20)
    def test_archive(self):
        self.install()
        p=self.call('start',node='demo5-dec')
        self.assertNotIn('key',p['items'][0])
        self.act('disable',1,status=422)
        self.call('submit',id=p['id'],revision=0,answers=['4.8'])
        self.act('disable',1)
        self.call('start',node='demo5-dec',status=409)
        self.assertEqual(self.call('paper',id=p['id'])['items'][0]['key'],'4.8')
        self.assertEqual(len(self.call('trace',True)['archived']),1)
        self.act('enable',2)
        self.assertEqual(self.call('state')['nodes'][-2]['count'],1)
        self.assertEqual(len(s.nodes),82)
    def test_rollback(self):
        self.install()
        doc=self.second()
        bad=copy.deepcopy(doc);bad['nodes'][0]['questions'][0]['answer']='0'
        self.act('preview',1,document=bad,status=422)
        self.install(doc,1)
        for i,a in enumerate(['4.8','9','4']):
            s.clock=lambda:T+DAY*3*i;self.login()
            p=self.call('start',node='demo5-dec')
            self.call('submit',id=p['id'],revision=0,answers=[a])
        self.assertEqual(p['items'][0]['qid'],'demo5-p3')
        self.act('rollback',2,status=422)
        self.call('grade',True,id=p['id'],marks={'demo5-dec':dict(step='未保留小数',rule='小数乘整数')})
        self.act('rollback',2)
        self.assertFalse(self.call('state')['wrong'])
        self.assertEqual(self.call('paper',id=p['id'])['items'][0]['answer'],'4')
        self.act('enable',3,version=2)
        self.assertEqual(len(self.call('state')['wrong']),1)
    def test_backup_catalog(self):
        self.install()
        blob=self.p.post('/api/backup',json={}).content
        self.act('disable',1)
        self.call('restore',True,confirm='恢复',blob=base64.b64encode(blob).decode())
        self.login()
        self.assertEqual(len(self.call('state')['nodes']),84)
    def test_mapped_prerequisite(self):
        self.install()
        p=self.call('start',node='xc-040')
        self.call('submit',id=p['id'],revision=0,answers=['0'])
        self.call('grade',True,id=p['id'],marks={'xc-040':dict(step='计算成零',rule='乘法')})
        self.call('start',node='demo5-cost',status=409)
    def test_week_selection(self):
        self.install()
        with s.transaction() as db:
            g=s.catalog.load(db,s.pack,s.graph)
            state=s.replay(g,[])
            now=T+4*DAY
            for i,k in enumerate(['xc-%03d'%j for j in range(6)]+['demo5-dec','demo5-cost']):
                state[k].update(anchor=now-(2 if i<3 else 8)*DAY,color='黄')
            t=s.queue(g,state,now)
            base=[x for x in t if x['node'] in s.nodes]
            expected=s.make_week(state,base,now,'数学')
            self.assertEqual(len(expected),6)
            self.assertEqual(s.make_week(state,t,now,'数学'),expected)
    def test_mock_total(self):
        self.install()
        p=self.call('start',True,kind='模拟',form='A',approved=True)
        self.assertNotIn('breakdown',p)
        wrong={0,1,10,11,12,13}
        answers=[];marks={}
        for i,x in enumerate(p['items']):
            self.assertNotIn('key',x)
            answers.append('' if i in wrong else s.questions[x['qid']]['answer'])
            if i in wrong:marks[x['node']]=dict(step='未写答案',rule='需要补讲')
            elif x['type']=='manual':marks[x['node']]=dict(points=[True]*3,steps=[],confirmed=True)
        pending=self.call('submit',id=p['id'],revision=0,answers=answers)
        self.assertNotIn('breakdown',pending)
        done=self.call('grade',True,id=p['id'],marks=marks)
        result=done['breakdown']
        self.assertEqual(result['correct'],14)
        self.assertEqual(result['subjects']['数学'],dict(total=10,correct=8,wrong=[0,1]))
        self.assertEqual(result['subjects']['英语'],dict(total=10,correct=6,wrong=[10,11,12,13]))
        self.assertEqual(len(self.call('state')['wrong']),6)
        self.call('revoke',True,event=done['items'][0]['event'],reason='核分更正')
        self.assertNotIn('breakdown',self.call('paper',id=p['id']))
    def test_history_paging(self):
        p=self.call('start',node='xc-040')
        self.call('submit',id=p['id'],revision=0,answers=['56'])
        with s.transaction() as db:
            item=s.one(db,'paper',p['id'])
            for i in range(50):s.put(db,'paper',str(i),dict(item,id=str(i)))
        page=self.call('history',offset=50)
        self.assertEqual(page['total'],51)
        self.assertEqual(page['items'][0]['id'],p['id'])
        self.assertNotIn('items',page['items'][0])
        self.call('history',offset=-1,status=422)
