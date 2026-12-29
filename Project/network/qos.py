from .common import *
def tc(cmd,check=True):
    return sh('it','tc '+cmd,check)
def shape(c):
    r=c['rate']
    tc('qdisc del dev eth0 root',False)
    tc('qdisc del dev eth0 ingress',False)
    tc('qdisc add dev eth0 root handle 1: htb default 30')
    tc(f'class add dev eth0 parent 1: classid 1:1 htb rate {r}mbit burst 16k')
    for k in ([10,20,30] if c['qos'] else [30]):
        prio=[c['priority'],'video' if c['priority']=='voice' else 'voice','bulk'].index({10:'voice',20:'video',30:'bulk'}[k])
        rate=int(r*1000*({10:.15,20:.55,30:.30}[k] if c['qos'] else 1))
        tc(f'class add dev eth0 parent 1:1 classid 1:{k} htb rate {rate}kbit ceil {r}mbit prio {prio}')
        tc(f'qdisc add dev eth0 parent 1:{k} pfifo limit '+('24' if k!=30 else '180'))
    if c['qos']:
        for tos,k in [('0xb8',10),('0x88',20)]:
            tc(f'filter add dev eth0 parent 1: protocol ip prio 1 u32 match ip tos {tos} 0xfc flowid 1:{k}')
        tc('qdisc add dev eth0 ingress')
        tc('filter add dev eth0 parent ffff: protocol ip prio 1 u32 match ip src 198.18.0.2/32 police rate 30mbit burst 64k drop flowid :1')
