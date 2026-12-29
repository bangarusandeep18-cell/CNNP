set -eu
uname -r
ip netns add probe
ip -n probe link add test0 type veth peer name test1
ip -n probe link add link test0 name vlan10 type vlan id 10
ip netns exec probe sysctl -qw net.ipv4.ip_forward=1
ip netns exec probe nft add table inet probe
ip netns exec probe tc qdisc add dev test0 root netem delay 1ms
ip netns exec probe tc qdisc replace dev test0 root handle 1: htb default 1
ip -n probe link add testbr type bridge vlan_filtering 1
ip netns del probe
echo 'Namespaces, forwarding, veth, VLANs, nftables, netem and HTB available. Check OVS at startup.'
