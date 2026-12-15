from test_core import s,T,DAY
import test_core, unittest,os,json,base64,sqlite3,copy
from unittest.mock import patch
from cryptography.fernet import Fernet
import operations,storage,scheduler
class Ops(unittest.TestCase):
    setUp=test_core.Api.setUp
    call=test_core.Api.call
    login=test_core.Api.login
    def blob(self):
        return base64.b64encode(self.p.post('/api/backup',json={}).content).decode()
    def test_ready(self):
        self.assertEqual(self.c.get('/readyz').json(),{'ready':True})
        with patch.dict(os.environ,EDU_ENV='production',COOKIE_SECURE='0'):
            self.assertEqual(self.c.get('/readyz').status_code,503)
        with patch.dict(os.environ,PUBLIC_ORIGIN='https://family.invalid'):
            self.assertEqual(self.c.post('/api/state',json={},headers={'origin':'https://other.invalid'}).status_code,403)
        with s.transaction() as db:self.assertFalse(s.allof(db,'probe'))
    def test_key_mismatch(self):
        key=s.HOME/'key';old=key.read_bytes()
        try:
            key.write_bytes(Fernet.generate_key())
            self.assertEqual(self.c.get('/readyz').status_code,503)
            with self.assertRaises(s.InvalidToken):storage.init()
            key.unlink()
            with self.assertRaises(RuntimeError):storage.init()
        finally:key.write_bytes(old)
    def test_credential_rotation(self):
        operations.startup(s.pack['version'])
        self.login()
        operations.startup(s.pack['version'])
        self.call('state')
        with patch.dict(os.environ,PARENT_PASSWORD='different-test-password'):
            operations.startup(s.pack['version'])
            self.call('state',status=401)
    def test_replay_restore(self):
        self.call('config',True,accepted=True)
        for i,a in enumerate(['56','8']):
            s.clock=lambda:T+2*i*DAY;self.login()
            p=self.call('start',node='xc-040',closed=True)
            self.call('submit',id=p['id'],answers=[a],revision=0)
        blob=self.blob()
        self.call('check_backup',status=403,blob=blob)
        report=self.call('check_backup',True,blob=blob)
        self.assertEqual((report['events'],report['green']),(2,1))
        self.call('config',True,budget=14)
        r=self.call('restore',True,confirm='恢复',blob=blob)
        self.assertEqual(report,r['report'])
        self.assertTrue((s.HOME/'before-restore.bin').exists())
        self.login()
        self.assertEqual(self.call('state')['nodes'][40]['color'],'绿')
        self.call('delete',True,confirm='删除全部记录')
        self.assertFalse((s.HOME/'before-restore.bin').exists())
    def test_inconsistent_snapshot(self):
        self.call('config',True,budget=13)
        d=storage.decode(base64.b64decode(self.blob()))
        d['rows'].pop()
        blob=Fernet((s.HOME/'key').read_bytes()).encrypt(s.dump(d).encode())
        self.call('restore',True,confirm='恢复',blob=base64.b64encode(blob).decode(),status=422)
        self.assertEqual(self.call('state')['config']['budget'],13)
    def test_rollback_on_divergence(self):
        self.call('config',True,budget=12)
        blob=self.blob()
        self.call('config',True,budget=15)
        with patch('service.replay_digest',side_effect=[dict(digest='a'),dict(digest='b')]):
            self.call('restore',True,confirm='恢复',blob=blob,status=422)
        self.assertEqual(self.call('state')['config']['budget'],15)
    def test_unlocked_review(self):
        def stale(body):
            with s.transaction() as db:
                s.put(db,'permission','REVIEW',False)
            return []
        with patch.dict(os.environ,REVIEW_POLICY='agent',REVIEW_URL='https://review.invalid',REVIEW_MODEL='test'),patch('models.review',side_effect=stale):
            self.call('permission',True,role='REVIEW',on=True)
            self.call('start',node='xc-040',status=409)
            self.assertFalse(self.call('state')['run'])
    def test_lost_draft_reply(self):
        p=self.call('start',node='xc-040')
        b=dict(id=p['id'],answers=['56'],workings=['7×8=56'],writeId='same',revision=0)
        a=self.call('draft',**b)
        self.assertEqual(a,self.call('draft',**b))
        self.call('draft',status=409,**dict(b,answers=['0']))
        self.call('submit',**dict(b,revision=1))
        self.call('submit',**dict(b,revision=1))
        self.call('grade',True,id=p['id'],marks={'xc-040':dict(steps=[True],points=[True],confirmed=True)})
        self.assertEqual(len(self.call('trace',True)['events']),1)
    def test_after_outage(self):
        self.call('config',True,accepted=True)
        p=self.call('start',node='xc-040',closed=True)
        self.call('draft',id=p['id'],answers=['56'],revision=0)
        s.clock=lambda:p['end']+90
        out=self.call('submit',id=p['id'],answers=['56'],revision=1)
        self.assertIn('interruption',out)
        self.assertFalse(self.call('trace',True)['events'][0]['approved'])
    def test_reschedule(self):
        st={'x':dict(anchor=T,due=T+7*DAY)}
        cfg=dict(s.defaults,exam=T+3*DAY,studyStart=16,rest=6)
        p=scheduler.plan(st,cfg,T)['x']
        self.assertEqual(p['due'],T+2*DAY+11*3600+1800)
        self.assertTrue(scheduler.plan(st,dict(cfg,exam=T+DAY-1),T)['x']['practiceOnly'])
        self.call('config',True,exam=T+3*DAY,studyStart=16,reason='期末时间确定')
        self.assertEqual(self.call('state',True)['scheduleHistory'][0]['reason'],'期末时间确定')
    def test_legacy_restore(self):
        self.call('config',True,budget=10)
        with s.transaction() as db:legacy=s.dump(dict(schema=1,rows=storage.rows(db)))
        blob=Fernet((s.HOME/'key').read_bytes()).encrypt(legacy.encode())
        self.call('check_backup',True,blob=base64.b64encode(blob).decode())
    def test_replacement(self):
        k='xc-039'
        p=self.call('start',node=k)
        self.call('submit',id=p['id'],revision=0,answers=['I read. I swim.'])
        m=dict(confirmed=True,points=[True,False,True],steps=[],step='两项',rule='需两项活动')
        x=self.call('grade',True,id=p['id'],marks={k:m})['items'][0]
        good=dict(confirmed=True,points=[True]*3,steps=[])
        data=dict(event=x['event'],id=p['id'],mark=good,reason='重新核实，原答包含两项活动')
        self.call('amend',status=403,**data)
        y=self.call('amend',True,**data)['items'][0]
        self.assertTrue(y['ok'])
        self.call('amend',True,status=409,**data)
        self.assertFalse(self.call('state')['wrong'])
        trace=self.call('trace',True)
        self.assertEqual(len(trace['events']),1)
        self.assertEqual(trace['events'][0]['originalEvent'],x['event'])
        self.assertFalse(trace['corrections'][0]['prior']['ok'])
        self.assertEqual(trace['corrections'][0]['prior']['answer'],y['answer'])
    def test_published_recheck(self):
        p=self.call('start',node='xc-040')
        self.call('submit',id=p['id'],answers=['56'],revision=0)
        s.clock=lambda:T+7*DAY;self.login()
        r=self.call('state',True)['weeklyReview']
        self.assertEqual(r['tasks'],1)
        self.assertFalse(r['issues'])
    def test_terms_change(self):
        with patch.dict(os.environ,EDU_ENV='production',VOICE_MODEL='tiny',VOICE_URL='https://local.invalid/v1',VOICE_RETENTION='',VOICE_COST=''):
            self.call('permission',True,status=422,role='VOICE',on=True)
            os.environ.update(VOICE_RETENTION='不留存',VOICE_COST='本机')
            self.call('permission',True,role='VOICE',on=True)
            self.assertTrue(self.call('state')['voice'])
            os.environ['VOICE_RETENTION']='七天'
            self.assertFalse(self.call('state')['voice'])
    def test_logout(self):
        r=self.c.post('/api/logout',json={})
        self.assertIn('storage',r.headers['clear-site-data'])
        self.call('state',status=401)
