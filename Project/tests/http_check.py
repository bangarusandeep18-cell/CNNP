"""Exercise the running Compose service from inside its container."""
import os, json, urllib.request as u, http.cookiejar, time
client=u.build_opener(u.ProxyHandler({}),u.HTTPCookieProcessor(http.cookiejar.CookieJar()))
def get(path,obj=None):
    body=None if obj is None else json.dumps(obj).encode()
    return client.open(u.Request('http://127.0.0.1:8080/'+path,data=body,
                    headers={'Content-Type':'application/json','X-NetGuard':'1'}),timeout=10)
def state():
    return json.load(get('api/state'))
assert b'root' in get('').read()
assert json.load(get('api/login',dict(role='admin',password=os.environ['ADMIN_PASSWORD'])))['role']=='admin'
s=state()
assert s['metrics'] and s['devices']['it']['up'],s.get('error')
with get('api/events') as stream:
    assert stream.readline().startswith(b'data: ')
print('PASS dashboard, login, state, SSE',s['path'],s['metrics'][-1])
for a in ['baseline','multicast','capture']:
    assert get('api/action/'+a,{}).status==202
    for i in range(45):
        time.sleep(.5)
        s=state()
        if not s['job']: break
    result=next(x for x in s['logs'] if x['action']==a)
    assert result['status']=='ok',result
    print('PASS',a)
assert len(get('api/export/it.pcap').read())>24
assert b'latency' in get('api/export/metrics').read()
print('PASS capture and CSV exports')
get('api/logout',{})
