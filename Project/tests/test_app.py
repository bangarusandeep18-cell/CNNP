import os, unittest,tempfile,time
tmp=tempfile.TemporaryDirectory()
os.environ.update(NG_TEST='1',NG_DATA=tmp.name,ADMIN_PASSWORD='only-tests',VIEW_PASSWORD='viewer-tests')
from backend.app import app,validate,stats,transport,theory
class Checks(unittest.TestCase):
    def setUp(self):
        self.client=app.test_client()
    def post(self,url,**params):
        return self.client.post('/api/'+url,json=params,headers={'X-NetGuard':'1'})
    def test_auth(self):
        self.assertEqual(self.client.get('/api/state').status_code,401)
        self.assertEqual(self.post('login',role='viewer',password='viewer-tests').status_code,200)
        self.assertEqual(self.client.get('/api/state').status_code,200)
        self.assertEqual(self.post('action/fail').status_code,403)
        self.assertEqual(self.client.post('/api/logout',json={}).status_code,400)
    def test_admin(self):
        self.post('login',role='admin',password='only-tests')
        self.assertEqual(self.post('action/configure',cost='3; ls').status_code,400)
        self.assertEqual(self.post('action/unknown').status_code,400)
        self.assertEqual(self.post('action/transport').status_code,202)
        time.sleep(.15)
        self.assertIn(b'ABCDEFG',self.client.get('/api/export/logs').data)
        self.assertEqual(self.client.get('/api/export/config.json').status_code,404)
    def test_range(self):
        for invalid in [dict(rate=-1),dict(rate=True),dict(qos=1),dict(priority='bulk'),dict(vlan=99)]:
            self.assertFalse(validate('configure',invalid))
        self.assertTrue(validate('configure',dict(qos=True,rate=10)))
    def test_model(self):
        r=transport()
        self.assertEqual(r['payload'],'ABCDEFG')
        self.assertEqual(r['raw_RTO_ms'][0],270)
        self.assertEqual(r['seq_next'][1],[3,0])
        self.assertEqual(r['cwnd_MSS'][-1],['timeout',1])
        self.assertIn('fast recovery',dict(r['cwnd_MSS']))
        self.assertIn('fast retransmit',dict(r['cwnd_MSS']))
    def test_analysis(self):
        self.assertEqual(stats([1,2,5])['jitter'],2)
        self.assertEqual(stats(list(range(1,101)))['p95'],95)
        self.assertEqual(theory(10,0,2,1,1,2,3,1)['CRC32'],'0xcbf43926')
if __name__=='__main__': unittest.main()
