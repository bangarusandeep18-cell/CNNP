from .common import *
import sys,re
def apply(kind,c):
    if kind=='switch':
        if (run/'linux').exists():
            same=f" {c['vlan']} PVID" in sh('','bridge vlan show dev swhr')
        else: same=sh('','ovs-vsctl get port swhr tag')==str(c['vlan'])
        if not same: tag(c['vlan'])
    elif kind=='routing':
        same=True
        for n in ['gw','edge']:
            section=vty(n,'show running-config').split('interface p\n')[1].split('exit')[0]
            same &= f"ip ospf cost {c['cost']}\n" in section
        if not same: cost(c['cost'])
    elif kind=='firewall':
        rules=sh('gw','nft list ruleset')
        same='chain forward' in rules and 'oifname "v30"' in rules and ('oifname "v20"' in rules)==(c['policy']=='strict')
        if not same: firewall(c['policy'])
    else: raise ValueError(kind)
    return not same
if __name__=='__main__':
    print('changed' if apply(sys.argv[1],config()) else 'ok')
