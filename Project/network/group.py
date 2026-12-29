import socket as s,subprocess,time
group='239.44.1.1'
if __name__=='__main__':
    r=s.socket(s.AF_INET,s.SOCK_DGRAM)
    r.bind(('',6001))
    r.setsockopt(s.IPPROTO_IP,s.IP_ADD_MEMBERSHIP,s.inet_aton(group)+s.inet_aton('10.44.0.10'))
    r.settimeout(3)
    print(subprocess.check_output(['ip','maddr','show','dev','eth0'],text=True))
    subprocess.run(['ip','netns','exec','gw','python3','-c',
        """import socket as s
u=s.socket(s.AF_INET,s.SOCK_DGRAM)
u.setsockopt(s.IPPROTO_IP,s.IP_MULTICAST_IF,s.inet_aton('10.44.0.1'))
u.sendto(b'campus stream',('239.44.1.1',6001))"""],check=True)
    print(r.recvfrom(1024))
