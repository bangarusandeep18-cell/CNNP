import sqlite3,io,csv,secrets,hmac
from flask import Flask,request,session,abort,Response,send_from_directory,jsonify
from .jobs import *
from pathlib import Path
app=Flask(__name__,static_folder=None)
app.config.update(SECRET_KEY=secrets.token_bytes(32),MAX_CONTENT_LENGTH=4096,SESSION_COOKIE_SAMESITE='Strict',PERMANENT_SESSION_LIFETIME=14400)
public=Path(__file__).resolve().parents[1]/'public'
data.mkdir(exist_ok=True)
from contextlib import contextmanager
@contextmanager
def db():
    conn=sqlite3.connect(data/'records.db',timeout=6)
    try:
        with conn: yield conn
    finally: conn.close()
with db() as d:
    d.executescript('''pragma journal_mode=WAL;
    create table if not exists logs(id integer primary key, ts integer, actor text, action text, status text, detail text);
    create table if not exists metrics(ts integer, latency real, jitter real, loss real, mbps real, utilization real, path text);''')
def log(actor,a,status,detail):
    with db() as d:
        d.execute('insert into logs(ts,actor,action,status,detail) values(?,?,?,?,?)',
                  (int(time.time()),actor,a,status,json.dumps(detail,ensure_ascii=False)[:16000]))
def history():
    with db() as d:
        return [dict(zip(('id','ts','actor','action','status','detail'),r)) for r in d.execute('select * from logs order by id desc limit 60')]
state={'error':'Waiting for first probe'}
lock=threading.Lock()
job=None
def detail():
    devices={}
    for n in routers+list(plan)+['remote']:
        info=json.loads(sh(n,'ip -j addr'))
        active=[i for i in info if i['ifname']!='lo']
        devices[n]=dict(up=all('LOWER_UP' in i['flags'] for i in active),interfaces=[
            [i['ifname'],i['operstate'],i['mtu'],[a['local'] for a in i['addr_info']]] for i in active])
    linux=(run/'linux').exists()
    for n in ['core','access1','access2']+([] if linux else ['guard']):
        devices[n]=dict(up='UP' in json.loads(sh('',f'ip -j link show {n}'))[0]['flags'],type='Linux bridge' if linux else 'Open vSwitch')
    return dict(devices=devices,neighbors=vty('gw','show ip ospf neighbor'),routes=vty('gw','show ip route'),
        arp=sh('gw','ip neigh'),switch=sh('','bridge vlan show' if linux else 'ovs-vsctl show'),
        learning=sh('','bridge fdb show' if linux else 'ovs-appctl fdb/show core'),
        spanning=(run/'linux').read_text() if linux else sh('','ovs-appctl rstp/show')+'\n'+sh('','ovs-appctl bond/show'),
        firewall=sh('gw','nft list ruleset'),nat=sh('edge','nft list ruleset'),tc=tc('-s class show dev eth0'),
        listeners=sh('remote','ss -lntu'),lease=(run/'lease').read_text(),dns=dns(),mgmt=probe('mgmt',ip(226)))
def monitor():
    global state
    previous=None; cycle=0; full={}; last=None
    while True:
        try:
            if not (run/'ready').exists(): raise RuntimeError((run/'setup').read_text()[-1900:])
            if cycle%3==0: full=detail()
            cycle+=1
            raw=ping(count=5)
            times=[float(x) for x in re.findall(r'time[=<]([\d.]+)',raw)]
            now=time.monotonic()
            counter=int(sh('it','cat /sys/class/net/eth0/statistics/tx_bytes'))
            speed=round(8*(counter-previous[1])/1e6/(now-previous[0]),4) if previous else None
            previous=(now,counter)
            active=path(); c=config()
            rtt=round(statistics.mean(times),3) if times else None
            row=(int(time.time()),rtt,stats(times).get('jitter'),100-20*len(times),speed,
                 round(speed*100/c['rate'],2) if speed!=None else None,active)
            alarms=[]
            if len(times)<5: alarms.append('IT → remote packet loss')
            if active!='primary': alarms.append('Route is '+active)
            if full['dns']!=target: alarms.append('DNS check failed')
            if not full['mgmt']: alarms.append('Management probe failed')
            if not probe('hr',ip(129)): alarms.append('HR gateway unreachable')
            if 'netem' in sh('remote','tc qdisc'): alarms.append('Remote impairment enabled')
            for n,v in full['devices'].items():
                if not v['up']: alarms.append(n+' interface down')
            if alarms!=last:
                log('monitor','health','alert' if alarms else 'ok',dict(path=active,alerts=alarms))
                last=alarms
            with db() as d:
                d.execute('insert into metrics values (?,?,?,?,?,?,?)',row)
                if cycle%300==0: d.execute('delete from metrics where ts<?',(time.time()-604800,))
                rows=d.execute('select * from metrics order by rowid desc limit 90').fetchall()[::-1]
            samples=[x[1] for x in rows if x[1]!=None]
            state=dict(**full,metrics=rows,alerts=alarms,path=active,percentiles=stats(samples),
                       availability=round(100*len(samples)/len(rows),2),probe=raw,config=c,
                       bdp_bytes=round(c['rate']*125*rtt) if rtt!=None else None)
        except Exception as e:
            if state.get('error')!=str(e): log('monitor','error','error',str(e))
            state={'error':str(e)}
        time.sleep(1.6)
def snapshot():
    status=run/'status'
    check=run/'check'
    docker='waiting for Docker health check'
    for source in (status,check):
        if source.exists() and time.time()-source.stat().st_mtime<35:
            docker=source.read_text().strip()
            break
    with db() as conn:
        latest=dict(conn.execute('select action,status from logs where id in (select max(id) from logs group by action)'))
    return dict(**state,job=job,logs=history(),latest=latest,hasBackup=(data/'backup.json').exists(),container=str(os.getenv('HOSTNAME'))+' · '+docker,captures=[f.name for f in data.glob('*.pcap')],
                comparisons={k:json.loads((data/(k+'.json')).read_text()) for k in ['before','after'] if (data/(k+'.json')).exists()})
@app.before_request
def protect():
    if request.method=='POST' and (not request.is_json or request.headers.get('X-NetGuard')!='1'): abort(400)
    if request.path.startswith('/api/') and request.path!='/api/login' and 'role' not in session: abort(401)
@app.after_request
def headers(resp):
    resp.headers['Cache-Control']='no-store'
    resp.headers['X-Content-Type-Options']='nosniff'
    resp.headers['Content-Security-Policy']="default-src 'self'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'"
    return resp
@app.get('/')
def index(): return send_from_directory(public,'index.html')
@app.get('/favicon.ico')
def favicon(): return Response('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32"><path d="M16 3 28 10V22L16 29 4 22V10Z" fill="#101d30" stroke="#52debb" stroke-width="4"/></svg>',mimetype='image/svg+xml')
@app.get('/assets/<name>')
def assets(name): return send_from_directory(public/'assets',name)
@app.get('/health')
def health(): return ('ready',200) if 'error' not in state and state['path']!='unreachable' else ('initializing or unavailable',503)
@app.post('/api/login')
def login():
    p=request.json
    if not isinstance(p,dict): abort(400)
    role=p.get('role')
    if role not in ('admin','viewer'): abort(400)
    key=os.getenv('ADMIN_PASSWORD' if role=='admin' else 'VIEW_PASSWORD','')
    if not key or key.startswith('replace-with') or not hmac.compare_digest(str(p.get('password','')).encode(),key.encode()):
        log(role,'login','denied','Invalid credentials')
        time.sleep(.35)
        abort(401)
    session.clear();session.permanent=True;session['role']=role
    log(role,'login','ok','Local console')
    return jsonify(role=role)
@app.post('/api/logout')
def logout():
    session.clear()
    return {}
@app.get('/api/state')
def current(): return dict(snapshot(),role=session['role'])
@app.get('/api/events')
def stream():
    def gen():
        for _ in range(25):
            yield 'data: '+json.dumps(snapshot())+'\n\n'
            time.sleep(2)
    return Response(gen(),mimetype='text/event-stream')
@app.get('/api/export/<name>')
def export(name):
    if name in ['gw.pcap','it.pcap','remote.pcap']: return send_from_directory(data,name,as_attachment=True)
    if name not in ['logs','metrics']: abort(404)
    f=io.StringIO()
    with db() as d:
        cur=d.execute('select * from '+name)
        w=csv.writer(f)
        w.writerow([i[0] for i in cur.description])
        w.writerows(cur)
    return Response(f.getvalue(),mimetype='text/csv',headers={'Content-Disposition':f'attachment; filename={name}.csv'})
actions='baseline security transfer sockets capture diagnose ansible backup restore traffic multicast transport fail recover disconnect connect wrong_vlan fix_vlan dns_down dns_up loss clear_loss configure theory'.split()
def validate(a,p):
    if a not in actions or not isinstance(p,dict): return False
    if a=='configure':
        schema=dict(vlan=[10,30],cost=range(2,46),rate=range(3,31),priority=['voice','video'],policy=['standard','strict'],qos=[True,False])
        return bool(p) and all(k in schema and type(v)==type(defaults[k]) and v in schema[k] for k,v in p.items())
    if a=='theory':
        return (set(p)==set('bw snr levels power gain loss delay jitter'.split()) and all(type(x) in (int,float) and abs(x)<=1e9 for x in p.values())
            and abs(p['snr'])<=200 and p['levels']>=2 and p['bw']>0 and min(p['delay'],p['jitter'])>=0)
    return not p
def worker(role,a,p):
    global job
    try: log(role,a,'ok',execute(a,p))
    except Exception as e: log(role,a,'error',str(e))
    finally:
        job=None;lock.release()
@app.post('/api/action/<a>')
def action(a):
    global job
    if session['role']!='admin': abort(403)
    if a=='stop' and job=='traffic':
        stop.set()
        return {'stopping':True}
    if not validate(a,request.json): abort(400)
    if not lock.acquire(False): abort(409)
    job=a;stop.clear()
    log('admin',a,'started',request.json)
    threading.Thread(target=worker,args=('admin',a,request.json),daemon=True).start()
    return {'started':a},202
if os.getenv('NG_TEST')!='1':
    threading.Thread(target=monitor,daemon=True).start()
