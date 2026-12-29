from backend.jobs import *
import traceback
bad=[]
def check(label,fn):
    try:
        result=fn()
        print('PASS',label,str(result)[:550])
    except Exception:
        traceback.print_exc()
        bad.append(label)
def compare():
    orig=config()
    try:
        for enabled in (False,True):
            configure(dict(orig,qos=enabled))
            r=traffic()
            print('qos',enabled,r['voice'],r['video'],r['bulk'],r['p95'])
            require(all(r[k]['Mbps']>0 for k in ('voice','video','bulk')),r)
    finally: configure(orig)
def rollout():
    orig=backup()
    try:
        configure(dict(orig,policy='strict',cost=15))
        require(not probe('hr',ip(10)),'strict ACL failed')
        tag(30)
        print(ansible())
        result=ansible()
        require('changed=0' in result and probe('hr',ip(129)),result)
    finally: execute('restore',{})
    return require(config()==orig and probe('hr',ip(10)),config())
def failover():
    try:
        r=fail('fail')
        print(r)
        require(r['before']=='primary' and r['under_5s'],r)
    finally: print(fail('recover'))
if __name__=='__main__':
    for fn in [baseline,security,sockets,transfer,capture,multicast,failover,rollout,compare]:
        check(fn.__name__,fn)
    print('Failed:',bad)
    exit(bool(bad))
