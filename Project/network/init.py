from .common import *
from .qos import shape

def pair(a,x,b,y):
    sh('','ip link add ngleft type veth peer name ngright')
    for n,d,tmp in [(a,x,'ngleft'),(b,y,'ngright')]:
        if n: sh('',f'ip link set {tmp} netns {n}')
        sh(n,f'ip link set dev {tmp} name {d}')
        sh(n,f'ip link set {d} up')
def addr(n,d,i):
    sh(n,f'ip addr add {i} dev {d}')
def switches():
    try:
        sh('','mkdir -p /run/openvswitch')
        sh('','ovsdb-tool create /run/ovs.db /usr/share/openvswitch/vswitch.ovsschema')
        sh('','ovsdb-server /run/ovs.db --remote=punix:/run/openvswitch/db.sock --detach --pidfile')
        sh('','ovs-vsctl --no-wait init')
        sh('','ovs-vswitchd --detach --pidfile')
        sh('','ovs-vsctl add-br core')
        sh('','ip link show core')
        ovs=True
    except Exception as e:
        print('OVS unavailable',e)
        sh('','ovs-vsctl --if-exists del-br core',False)
        (run/'linux').write_text(str(e))
        ovs=False
    for s in ['core','access1','access2']:
        if ovs:
            if s!='core': sh('','ovs-vsctl add-br '+s)
            if s=='access2': sh('',f'ovs-vsctl set bridge {s} rstp_enable=true')
        else: sh('',f'ip link add {s} type bridge vlan_filtering 1')
        sh('',f'ip link set {s} up')
    def port(s,d,v=0):
        if ovs:
            sh('',f'ovs-vsctl add-port {s} {d} '+(f'tag={v}' if v else 'trunks=10,20,30,40,99'))
            if v: sh('',f'ovs-vsctl set port {d} other_config:rstp-port-admin-edge=true')
        else:
            sh('',f'ip link set {d} master {s}')
            sh('',f'bridge vlan del dev {d} vid 1')
            for vid in ([v] if v else [10,20,30,40,99]):
                sh('',f'bridge vlan add dev {d} vid {vid} '+('pvid untagged' if v else ''))
    for i in [1,2]:
        pair('',f'c{i}','',f'a{i}')
        if i==1 and ovs:
            pair('','c3','','a3')
            for s,d in [('core','c'),('access1','a')]:
                sh('',f'ovs-vsctl add-bond {s} bond{d} {d}1 {d}3 lacp=active bond_mode=balance-tcp other_config:lacp-time=fast trunks=10,20,30,40,99')
        else:
            port('core',f'c{i}')
            port('access'+str(i),f'a{i}')
    if ovs:
        sh('','ovs-vsctl add-br guard')
        sh('','ovs-vsctl set bridge guard rstp_enable=true')
        sh('','ip link set guard up')
        for i in [4,5]:
            pair('',f'a{i}','',f'g{i}')
            port('access2',f'a{i}')
            port('guard',f'g{i}')
    pair('','trunk','gw','sw')
    port('core','trunk')
    for n,(v,g,m,h) in plan.items():
        pair('','sw'+n,n,'eth0')
        port('access1' if v<=20 else 'access2','sw'+n,v)
        sh('gw',f'ip link add link sw name v{v} type vlan id {v}')
        sh('gw',f'ip link set v{v} up')
        addr('gw',f'v{v}',f'{ip(g)}/{m}')
        addr('gw',f'v{v}',f'fd44:{v}::1/64')
        addr(n,'eth0',f'fd44:{v}::2/64')
        sh(n,f'ip -6 route add default via fd44:{v}::1')
        if n!='hr':
            addr(n,'eth0',f'{ip(h)}/{m}')
            sh(n,'ip route add default via '+ip(g))
def routing():
    stanzas={n:[] for n in routers}
    for j,(a,x,b,y) in enumerate(links):
        pair(a,x+j*'x',b,y+j*'y')
        for n,d,tmp,k in [(a,x,x+j*'x',1),(b,y,y+j*'y',2)]:
            if d!=tmp:
                sh(n,f'ip link set {tmp} down')
                sh(n,f'ip link set {tmp} name {d}')
                sh(n,f'ip link set {d} up')
            addr(n,d,f'10.45.0.{4*j+k}/30')
            weight=config()['cost'] if 'primary' in (a,b) else 50
            stanzas[n].append(f"""interface {d}
 ip ospf network point-to-point
 ip ospf cost {weight}
 ip ospf hello-interval 1
 ip ospf dead-interval 4
 exit""")
    pair('edge','outside','remote','eth0')
    addr('edge','outside','198.18.0.1/30')
    addr('remote','eth0',target+'/30')
    sh('remote','ip route add default via 198.18.0.1')
    sh('edge','nft -f -',stdin='table ip nat { chain post { type nat hook postrouting priority srcnat; oifname "outside" ip saddr 10.44.0.0/24 counter masquerade; }; }\n')
    for idx,n in enumerate(routers,1):
        sh(n,'sysctl -qw net.ipv4.ip_forward=1 net.ipv6.conf.all.forwarding=1')
        for dev in sh(n,'ls /proc/sys/net/ipv4/conf').split():
            sh(n,f'sysctl -qw net.ipv4.conf.{dev}.rp_filter=0')
        for base in ['/etc/frr/','/run/frr/']:
            sh('','install -d -o frr -g frr -m 775 '+base+n)
        cfg=Path('/etc/frr')/n
        (cfg/'zebra.conf').write_text('hostname '+n+'\n')
        (cfg/'vtysh.conf').touch()
        extra=(' network 10.44.0.0/24 area 0\n'+''.join(f' passive-interface v{v}\n' for v,*_ in plan.values())) if n=='gw' else (' network 198.18.0.0/30 area 0\n passive-interface outside\n' if n=='edge' else '')
        (cfg/'ospfd.conf').write_text('\n'.join(stanzas[n])+f'\nrouter ospf\n ospf router-id 10.255.0.{idx}\n network 10.45.0.0/24 area 0\n'+extra+' timers throttle spf 50 100 500\n')
        for daemon in ['zebra','ospfd']:
            sh(n,f'/usr/lib/frr/{daemon} -N {n} -f {cfg}/{daemon}.conf -d -A 127.0.0.1')
def services():
    sh('servers','dnsmasq --no-resolv --no-hosts --local=/campus.test/ --host-record=app.campus.test,198.18.0.2 --pid-file=/run/dns.pid --dhcp-range=10.44.0.140,10.44.0.160,255.255.255.192,12h --dhcp-option=3,10.44.0.129 --dhcp-option=6,10.44.0.226 --dhcp-leasefile=/run/leases --user=root')
    sh('gw','dnsmasq --port=0 --pid-file=/run/relay.pid --dhcp-relay=10.44.0.129,10.44.0.226,v40 --user=root')
    for port in range(5201,5204): sh('remote',f'iperf3 -s -D -p {port}')
    sh('','openssl req -x509 -newkey rsa:2048 -nodes -days 30 -subj /CN=app.campus.test -addext subjectAltName=DNS:app.campus.test -out /run/cert.pem -keyout /run/key.pem')
    for mode in ['serve','udpserve','http','tls']: start('remote','sockets '+mode)
    sh('','chmod +x network/lease.sh')
    sh('hr','busybox udhcpc -n -q -i eth0 -s /lab/network/lease.sh -t 6 -T 2',timeout=30)
if __name__=='__main__':
    for n in routers+list(plan)+['remote']:
        sh('','ip netns add '+n)
        sh(n,'ip link set lo up')
    switches()
    routing()
    firewall(config()['policy'])
    shape(config())
    services()
    tag(config()['vlan'])
    (run/'ready').touch()
