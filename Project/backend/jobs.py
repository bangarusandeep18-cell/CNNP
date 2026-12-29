from network.common import *
from network.qos import shape,tc
from network.deploy import apply
from .models import stats,transport,theory
import re,statistics,signal,threading,hashlib
from concurrent.futures import ThreadPoolExecutor
stop=threading.Event()

def require(ok,evidence):
    if not ok: raise RuntimeError(str(evidence))
    return evidence

def probe(n='it',dest=target):
    return 'bytes from' in ping(n,dest)

def dns():
    return sh('it','dig +short +tries=1 +time=1 @10.44.0.226 app.campus.test',False)
def security():
    allowed=probe('it',ip(200))
    hr=probe('hr',ip(129))
    denied=not probe('hr',ip(200))
    hr_it=probe('hr',ip(10))
    expected=config()['policy']=='standard'
    return require(hr and allowed and denied and hr_it==expected,
                   dict(IT_to_finance=allowed,HR_gateway=hr,HR_denied=denied,
                        HR_to_IT=hr_it,expected_HR_to_IT=expected))
def baseline():
    evidence=dict(lease=(run/'lease').read_text(),dns=dns(),remote=probe(),ipv6=probe('it','fd44:40::2'),
                  arp=sh('it','ip neigh'),ospf=vty('gw','show ip ospf neighbor'),route=route(),
                  management=probe('mgmt',ip(226)))
    require(evidence['dns']==target and evidence['remote'] and evidence['ipv6'] and evidence['management']
            and evidence['ospf'].count('Full')==2 and '10.44.0.129' in evidence['lease'],evidence)
    return dict(**evidence,**security())
def fail(action):
    up=action in ['recover','connect']
    want='primary' if up else 'backup'
    before=path()
    monitor=sp.Popen(argv('it','ping -n -i 0.05 -W 1 '+target),stdout=sp.PIPE,text=True)
    t=time.monotonic()
    elapsed=None
    try:
        for dev in (['lan','wan'] if action in ['fail','recover'] else ['wan']):
            sh('primary','ip link set dev '+dev+(' up' if up else ' down'))
        while time.monotonic()-t<22:
            if path()==want and probe():
                elapsed=round(time.monotonic()-t,3)
                break
            time.sleep(.05)
    finally:
        monitor.send_signal(signal.SIGINT)
        out=monitor.communicate(timeout=3)[0]
    verify=ping(count=6)
    info=dict(before=before,after=path(),seconds=elapsed,under_5s=elapsed is not None and elapsed<5,
              loss=out.split('statistics ---')[-1],verification=verify,route=route())
    return require(elapsed is not None and '6 received' in verify,info)
def fault(a):
    if a in ('wrong_vlan','fix_vlan'): tag(30 if a=='wrong_vlan' else config()['vlan'])
    elif a in ('dns_down','dns_up'):
        sh('servers','ip link set dev eth0 '+('down' if a=='dns_down' else 'up'))
        if a=='dns_up': sh('servers','ip route replace default via '+ip(225))
    elif a=='loss':
        sh('remote','tc qdisc replace dev eth0 root netem delay 30ms 5ms loss 12%')
    else: sh('remote','tc qdisc del dev eth0 root',False)
    return diagnose(False)
def diagnose(fix=True):
    failures=[]
    tests=[('HR gateway unreachable','wrong VLAN','ovs port or bridge',lambda:probe('hr',ip(129)),'fix_vlan'),
           ('name resolution failed','server link down','dig A',lambda:dns()==target,'dns_up'),
           ('primary unavailable','primary interface down','route get',lambda:path()=='primary','recover'),
           ('impaired replies','netem active','tc qdisc',lambda:'netem' not in sh('remote','tc qdisc show'),'clear_loss')]
    for problem,hyp,test,ok,repair in tests:
        if ok(): continue
        evidence={'recover':route(),'fix_vlan':sh('','bridge vlan show' if (run/'linux').exists() else 'ovs-vsctl get port swhr tag'),
                  'dns_up':sh('servers','ip -br link'),'clear_loss':sh('remote','tc qdisc show')}[repair]
        item=dict(problem=problem,hypothesis=hyp,test=test,evidence=evidence,fix=repair)
        if fix:
            if repair=='recover': fail(repair)
            else: fault(repair)
            time.sleep(.4)
            item['verified']=ok()
        failures.append(item)
    return dict(findings=failures,remote=probe(),dns=dns())
def transfer():
    b=os.urandom(1048576)
    (run/'input.bin').write_bytes(b)
    require('netem' not in sh('remote','tc qdisc show'),'Clear loss fault first')
    sh('remote','tc qdisc add dev eth0 root netem delay 8ms loss 0.5%')
    try:
        msg=sh('it','sockets file',timeout=45)
        require((run/'output.bin').read_bytes()==b,'payload mismatch')
        return dict(result=msg,sha256=hashlib.sha256(b).hexdigest(),tc=sh('remote','tc -s qdisc'))
    finally: sh('remote','tc qdisc del dev eth0 root',False)
def sockets():
    resolver=sh('it','sockets dns')
    require(resolver==target,resolver)
    http=sh('it','curl --noproxy * -fsS --max-time 3 http://198.18.0.2:8081/')
    def tls(host,extra=''):
        return sp.run(argv('it',f'openssl s_client -brief -connect {target}:8443 -CAfile /run/cert.pem -verify_return_error -verify_hostname {host} '+extra),input='',text=True,capture_output=True,timeout=5)
    good=tls('app.campus.test')
    wrong=tls('wrong.test')
    expired=tls('app.campus.test','-attime '+str(int(time.time())+40*86400))
    require(http=='NetGuard' and not good.returncode and 'hostname mismatch' in wrong.stderr and 'expired' in expired.stderr,
            [good.stderr,wrong.stderr,expired.stderr])
    return dict(HTTP=http,DNS=resolver,TLS=good.stderr,wrong_name=wrong.stderr,expired=expired.stderr,UDP=sh('it','sockets udp'))
def capture():
    files=[]
    procs=[]
    try:
        for ns,dev in [('it','eth0'),('gw','v20'),('remote','eth0')]:
            f=data/(ns+'.pcap')
            files.append(f)
            procs.append(start(ns,f'tcpdump -Z root -i {dev} -U -w {f} icmp'))
        time.sleep(.6)
        sh('it',f'ping -M do -s 1472 -c 4 -i 0.15 -W 1 {target}')
        time.sleep(1.2)
    finally:
        for p in procs:
            p.send_signal(signal.SIGINT);p.wait(3)
    ans={}
    for f in files:
        ans[f.name]=sh('',f'tshark -r {f} -T fields -e frame.time_epoch -e eth.src -e ip.ttl -e ip.len -e frame.len -e icmp.seq')
        require(ans[f.name],f'Empty capture at {f}')
    return ans
def configure(c):
    old=config()
    def push(d):
        tag(d['vlan']);cost(d['cost']);firewall(d['policy']);shape(d);save(d)
    try: push(c)
    except Exception:
        push(old)
        raise
    return c
def backup():
    (data/'backup.json').write_text(json.dumps(config()))
    return config()
def ansible():
    return sh('','ansible-playbook -i localhost, ansible/playbook.yml',timeout=50)

def traffic():
    c=config()
    processes=[]
    before=ping(count=6)
    def rtts(s): return [float(x) for x in re.findall(r'time[=<]([\d.]+)',s)]
    try:
        for port,args in [(5203,''),(5202,'-u -b 4M -l 1100 -S 136'),(5201,'-u -b 80K -l 200 -S 184')]:
            processes.append(sp.Popen(argv('it',f'iperf3 -i 0 -J -c {target} -p {port} -t 12 '+args),stdout=sp.PIPE,text=True))
        processes.append(sp.Popen(argv('it',f'ping -Q 184 -i 0.1 -W 1 -c 105 {target}'),stdout=sp.PIPE,text=True))
        start_time=time.monotonic()
        while any(p.poll() is None for p in processes):
            if stop.wait(.1): return dict(cancelled=True)
            require(time.monotonic()-start_time<29,'Traffic timeout')
        a=rtts(processes[-1].stdout.read())
        require(a and rtts(before),'No ping response')
        res=dict(config=c,**stats(a),queue_excess_ms=round(statistics.mean(a)-statistics.mean(rtts(before)),3),
                 tc=tc('-s class show dev eth0'))
        for name,p in zip(['bulk','video','voice'],processes):
            raw=json.loads(p.stdout.read())
            require('error' not in raw,raw.get('error'))
            end=raw['end']
            s=end['sum_received'] if name=='bulk' else end.get('sum_received',end.get('sum'))
            res[name]=dict(Mbps=round(s['bits_per_second']/1e6,4),jitter_ms=s.get('jitter_ms'),loss_pct=s.get('lost_percent'),retransmits=end.get('sum_sent',{}).get('retransmits'))
        # Little's Law with a stationary byte stream and excess RTT as a queue proxy.
        total=sum(res[name]['Mbps'] for name in ('voice','video','bulk'))
        res['little_estimated_bytes']=round(total*125*max(0,res['queue_excess_ms']))
        res['time']=int(time.time())
        tmp=data/'trial.tmp'
        tmp.write_text(json.dumps(res))
        tmp.replace(data/('after.json' if c['qos'] else 'before.json'))
        return res
    finally:
        for p in processes:
            if p.poll() is None: p.kill()
            p.wait()
def multicast():
    return sh('it','python3 -m network.group')
def execute(a,params):
    if a in ['fail','recover','disconnect','connect']: return fail(a)
    if a in ['wrong_vlan','fix_vlan','dns_down','dns_up','loss','clear_loss']: return fault(a)
    if a=='configure': return configure(dict(config(),**params))
    if a=='restore': return configure(json.loads((data/'backup.json').read_text()))
    if a=='theory': return theory(**params)
    return dict(baseline=baseline,security=security,transfer=transfer,sockets=sockets,capture=capture,
                diagnose=diagnose,ansible=ansible,backup=backup,traffic=traffic,multicast=multicast,transport=transport)[a]()
