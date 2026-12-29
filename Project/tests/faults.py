"""Only run in a disposable lab after scripts/init.sh."""
from backend.jobs import fail, fault, diagnose, baseline, require
if __name__=='__main__':
    print(fail('disconnect'))
    print(fail('connect'))
    for name in ['dns_down','wrong_vlan','loss']:
        print(fault(name))
        report=diagnose()
        print(report)
        require(report['findings'] and all(i['verified'] for i in report['findings']),report)
    print(baseline())
