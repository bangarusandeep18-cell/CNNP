set -eu
mkdir -p /etc/netns/it
printf 'nameserver 10.44.0.226\noptions timeout:1 attempts:1\n' >/etc/netns/it/resolv.conf
python3 -m network.init
for i in $(seq 1 35); do
  if ip netns exec it ping -c 1 -W 1 198.18.0.2 >/dev/null; then exit 0; fi
  sleep 1
done
echo 'OSPF path did not become reachable' >&2
exit 1
