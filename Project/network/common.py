import subprocess as sp
import time, json, os
from pathlib import Path

data=Path(os.getenv('NG_DATA','/data'))
run=Path('/run')
target='198.18.0.2'
# vlan, gateway, prefix length, endpoint
plan={'hr':(10,129,26,140),'it':(20,1,25,10),'finance':(30,193,27,200),
      'servers':(40,225,28,226),'mgmt':(99,241,28,242)}
routers=['gw','primary','backup','edge']
links=[('gw','p','primary','lan'),('gw','alt','backup','lan'),
       ('primary','wan','edge','p'),('backup','wan','edge','alt')]
defaults=dict(qos=False,rate=8,priority='voice',policy='standard',cost=10,vlan=10)
def config():
    f=data/'config.json'
    return json.loads(f.read_text()) if f.exists() else defaults.copy()
def save(c):
    f=data/'next.json'
    f.write_text(json.dumps(c))
    f.replace(data/'config.json')
def argv(ns,cmd):
    return (['ip','netns','exec',ns] if ns else [])+(cmd.split() if isinstance(cmd,str) else cmd)
def sh(ns,cmd,check=True,timeout=8,stdin=None):
    p=sp.run(argv(ns,cmd),text=True,input=stdin,capture_output=True,timeout=timeout)
    if check and p.returncode:
        raise RuntimeError(f'{ns} {cmd}: {p.stderr} {p.stdout}'[-1800:])
    return (p.stdout if not p.returncode else p.stderr+p.stdout).strip()
def start(ns,cmd):
    return sp.Popen(argv(ns,cmd),stdout=sp.DEVNULL)
def vty(n,cmd):
    return sh(n,['vtysh','-N',n,'-c',cmd])
def ping(n='it',dest=target,count=1):
    return sh(n,f'ping -n -c {count} -W 1 -i 0.1 {dest}',False,12)
def route():
    return sh('gw','ip route get '+target,False)
def path():
    r=route()
    return 'primary' if 'dev p ' in r else 'backup' if 'dev alt ' in r else 'unreachable'
def ip(x):
    return '10.44.0.'+str(x)
def tag(v):
    if (run/'linux').exists():
        for vid in [10,30]:
            sh('',f'bridge vlan del dev swhr vid {vid}',False)
        sh('',f'bridge vlan add dev swhr vid {v} pvid untagged')
    else: sh('',f'ovs-vsctl set port swhr tag={v}')
def firewall(policy):
    rules=Path('network/firewall.nft').read_text().replace('EXTRA','iifname "v10" oifname "v20" counter drop' if policy=='strict' else '')
    sh('gw','nft -f -',stdin=rules)
def cost(value):
    for n,dev in [('gw','p'),('edge','p')]:
        sh(n,['vtysh','-N',n,'-c','conf t','-c','interface '+dev,'-c','ip ospf cost '+str(value)])
