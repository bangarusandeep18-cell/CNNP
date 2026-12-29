# Design and Implementation of a Fault-Tolerant Enterprise Network with Automated Configuration and Traffic Optimization

NetGuard Enterprise · 25CS2208E · Computer Networks and Network Programming

## Abstract and problem

A single uplink can interrupt every department. A reachable gateway can conceal a broken name service. Large TCP flows can delay voice even when adjacent ports remain up. This lab makes those problems reproducible using actual Linux forwarding and measures both the application and control plane. Its objectives are to isolate departments, keep traffic moving after one transit failure, compare scheduling policies, and demonstrate repeatable repair with evidence.

An existing small-campus design might use a flat switch, static default route and hand-edited configuration. That baseline offers little isolation or visibility. The proposed design separates access, routing and operations. The experiment compares two scheduling policies on the same virtual path, without claiming results for a physical campus.

## Architecture and implementation

    Windows browser → localhost:8080 → Gunicorn / Flask → SQLite WAL on records volume
                                      │       ↑
                                  REST jobs   SSE snapshots ← Python monitor
                                      ↓                         ↓
                        Ansible / fixed argv handlers → Linux and FRR tools
                                      ↓
    Docker private netns → Open vSwitch, veth pairs, named router and client netns

    HR 10 ─┐
           ├── access1 ══ LACP (2 members) ═╗
    IT 20 ─┘                               ║
                                           core ─ trunk ─ gw ┬─ primary ─┬─ edge/NAT ─ remote
    Finance 30 ─┐                          ║                 └─ backup ──┘
    Services 40 ├── access2 ───────────────╝
    Mgmt 99 ────┘     ║
                guard bridge (two links, RSTP blocks one)

All device labels correspond to namespace or bridge names. The monitoring controller runs in the container's management context. It executes probes from mgmt, HR and IT. The UI does not reside on a client VLAN. FRR uses separate pathspaces, configuration files and Unix control sockets. OVS, databases and files share a container, so this design trades process isolation for lower overhead. No packet on the enterprise path needs an Internet gateway.

network/init.py generates the topology, runs zebra and ospfd, creates an in-lab certificate, launches dnsmasq and C/iperf3 servers and requests an HR lease. network/common.py holds the addressing and policy intent. network/qos.py configures the IT egress. backend/jobs.py drives timed trials and backend/app.py stores samples, authorizes jobs and publishes events. The React source lives in frontend. SQL tables are initialized on first use. A single Gunicorn worker serializes changes. Multiple workers would require a shared job coordinator.

## IPv4 and IPv6 plan

The assumed host counts below are design inputs. Round 1.6 times the current endpoint count up, add one gateway, then select the smallest subnet with sufficient usable addresses. All five subnets fit exactly within the 10.44.0.0/24 campus summary. Additional VLANs would need a new block.

|VLAN|Current → planned endpoints|Prefix|Usable|Gateway|Lab client|
|---|---|---|---:|---|---|
|20 IT|75 → 120|10.44.0.0/25|126|.1|.10|
|10 HR|36 → 58|10.44.0.128/26|62|.129|DHCP .140–.160|
|30 Finance|17 → 28|10.44.0.192/27|30|.193|.200|
|40 Servers|8 → 13|10.44.0.224/28|14|.225|.226|
|99 Management|8 → 13|10.44.0.240/28|14|.241|.242|

The demonstration pool covers 21 leases. Expand it to .130–.190 before onboarding the planned HR population. Client addresses other than HR are fixed. DNS and DHCP share .226. Gateway v10 relays to the server through v40. app.campus.test has an A record of 198.18.0.2. The dnsmasq local zone does not forward unknown names. IPv6 uses fd44:VLAN::/64 with ::1 on gw and ::2 on each endpoint, using the VLAN digits as hexadecimal text. IPv6 is routed within campus. The upstream experiment uses IPv4.

|Link|Prefix|First / second|
|---|---|---|
|gw p ↔ primary lan|10.45.0.0/30|.1 / .2|
|gw alt ↔ backup lan|10.45.0.4/30|.5 / .6|
|primary wan ↔ edge p|10.45.0.8/30|.9 / .10|
|backup wan ↔ edge alt|10.45.0.12/30|.13 / .14|
|edge outside ↔ remote|198.18.0.0/30|.1 / .2|

### Expected routing table and selection

|Node|Destination|Normal next hop|After primary removal|
|---|---|---|---|
|IT|default|10.44.0.1|same|
|gw|campus VLAN prefixes|direct on v10/20/30/40/99|same|
|gw|198.18.0.0/30|10.45.0.2|10.45.0.6|
|primary|remote prefix|10.45.0.10|unavailable|
|backup|remote prefix|10.45.0.14|same|
|edge|campus prefixes|10.45.0.9|10.45.0.13|
|remote|default|198.18.0.1|same|

The most specific matching prefix wins. For instance, IT reaches its gateway directly via /25 but sends Finance traffic to its default route. Area 0 carries individual campus routes with passive client interfaces. The /24 is an addressing and NAT summary, not an OSPF area aggregate. Edge masquerades outbound campus packets. Hello/dead intervals are 1/4 seconds. Initial primary link costs are 10 and backup costs are 50. The cost control updates the primary-facing interfaces of gw and edge. OSPF changes the forwarding table independently of Flask. The transit failure takes both primary interfaces down, leaving the processes available for recovery. Link failure takes only wan down. No script inserts a static backup route.

## Measurement method and learning outcomes

### CO-1 · Measured systems

Select Network analytics → Capture at 3 points. Match the 1472-byte ICMP payload at IT, the gateway ingress and remote. The payload plus 8 ICMP and 20 IPv4 bytes fills a 1500-byte MTU with DF set. An untagged Ethernet capture normally adds 14 bytes. An 802.1Q tag adds four bytes on trunks. Hardware FCS is typically absent on veth. Compare MAC addresses, TTL, NAT source and timestamps. tshark columns are epoch seconds, source MAC, TTL, IP length, frame length and sequence. The captures share a clock but include scheduler error. They cannot resolve physical propagation.

OSI L1 is virtualized, L2 switches MACs, L3 forwards IP, L4 uses TCP/UDP, and the higher layers include TLS sessions, representation and HTTP/DNS. TCP/IP combines the top three into the application layer and the bottom two into link access. Serialization is frame bits divided by rate. Total delay includes serialization, propagation, processing and queueing on each hop. The narrowest service rate bounds goodput. Offload and batching can affect counters.

Each poll uses five probes, with mean RTT and mean absolute successive RTT change. Nearest-rank p50/p95/p99 on the dashboard summarize recent batch means, while load trials summarize individual EF probes. Availability counts batches with at least one reply in the last 90 samples. IT throughput is TX counter change over monotonic time. Utilization divides this by the configured rate. BDP in bytes is Mbps × RTT in ms × 125. Trial queue delay is loaded mean RTT minus idle mean. Little's Law estimates queued bytes as total delivered Mbps × positive excess ms × 125. This mixes classes and assumes stationary flow and shared delay. It is a rough proxy, not measured queue occupancy. For a better curve repeat at 3, 5, 8, 12 and 20 Mbps with three trials per mode, alternate the order and plot excess RTT against utilization. Bursts and TCP feedback violate simple M/M/1 assumptions.

### CO-2 · Transport and applications

network-programming/lab.c uses Linux TCP with a four-byte big-endian length followed by a body. The epoll server limits each connection to 1 MiB, stops reading while writing and closes idle connections. The file client polls and handles short I/O. UDP uses select. HTTP/1.1 supports a small GET response with close. TLS terminates via OpenSSL. A client trusts the lab certificate, then rejects a mismatched hostname and a validation date beyond expiry. DNS uses the C system resolver with a namespace-specific resolver file. For the 1 MiB test the IT client sends random file bytes to the remote C echo peer and reads back the entire payload. Both peers run unmodified Linux TCP. Remote egress adds 8 ms delay and 0.5% random loss. The harness compares all bytes and reports SHA-256 and tc counters.

backend/models.py separately models out-of-order chunks, sequence advancement, duplicate suppression, smoothed RTT and variation, raw timeout estimate, slow start, additive increase, multiplicative decrease and fast recovery. Its event trace is synthetic. This is partial coverage of the handout's SETU-STACK requirement. No custom wire TCP, real retransmission engine in C, 10,000-connection result, independent DNS wire parser, ALPN benchmark or Mathis validation is claimed. The epoll descriptor table has 256 slots. The HTTP and TLS servers are intentionally small sequential examples.

### CO-3 and CO-4 · Control plane and access layer

Use Network topology to read the actual FRR table and neighbors, ARP entries, learned MACs, VLAN tags, RSTP roles and negotiated LACP members. The dashed path is standby. Node color comes from interface carrier and bridge state. A failed endpoint degrades its incident lines, so use device details for the exact failed interface. LACP distributes flows by hash and cannot double every individual flow. RSTP is exercised on a separate loop at access2 because the bonded trunk uses LACP. For the wrong VLAN fault a carrier remains up but the HR gateway no longer responds.

The analytics calculator compares Shannon B log₂(1 + 10^(SNR/10)) with noiseless Nyquist 2B log₂(M). Received power equals transmit dBm plus combined gains minus losses. The CRC-32 vector uses ASCII 123456789 and a one-bit change. It illustrates GF(2) error detection, without reading a physical FCS. Wireless airtime, roaming, RF propagation and hidden stations are not emulated. For the signal ratio in dB subtract noise dBm from signal dBm. First-hop VRRP, BGP and overlays remain future work. The shared gateway, edge and core remain single points of failure.

### CO-5 · Automation and security

Standard policy denies HR → Finance and HR/Finance → management for new forwarded traffic. Established and related packets are accepted first. Strict adds HR → IT denial. This is a teaching ACL with permissive remaining traffic. Network automation saves one JSON snapshot of managed cost, HR tag, policy and QoS. Restore reapplies those settings, not a full machine image. Ansible reconciles the HR port tag, primary-facing costs and selected firewall policy indicators. It does not compare every possible nftables rule. The dashboard records requested configuration and resulting values in SQLite. Metrics are pruned after about seven days. Audit export includes the complete local history. Allowlisted operations use fixed argument vectors, role checks, a custom JSON header, same-site cookies and subprocess deadlines. Use only the loopback HTTP interface for the UI.

Fault exercise — first record the symptom, then choose one hypothesis. Test the HR gateway and inspect the port tag, query DNS and check the server link, inspect route selection or read the remote qdisc. Diagnose & repair records evidence and applies the matching repair, followed by a retest. For a server-link fault DHCP and DNS share the blast radius. Run transient faults one at a time. The detector covers known faults only and its hypothesis can be wrong. Verify with baseline before moving on. A persistent wrong VLAN saved through Configure requires redeploying VLAN 10.

### CO-6 · Predictability

The IT bottleneck has a shared HTB parent. Baseline uses one FIFO. With QoS, EF (DSCP 46) and AF41 (34) map to dedicated queues. Voice/video/bulk have 15/55/30 percent guarantees, borrow up to the parent rate and use selectable priority for excess bandwidth. Reverse ingress policing drops excess packets from the remote address above 30 Mbps with a 64 KB burst. Shaping queues packets while policing can discard them. Kernel token buckets are distinct from the traffic generator. The 12-second test overlaps UDP 80 kbps voice, UDP 4 Mbps video and TCP bulk with EF pings. These are generated traffic profiles, not encoded media. Compare receiver rates, UDP jitter, loss and TCP retransmissions. The multicast test joins 239.44.1.1 on IT and receives a real gateway datagram in VLAN 20. It demonstrates local membership, without multicast routing.

The calculator uses an illustrative 3 × jitter playout margin, adds the supplied fixed delay, and estimates a delay-only R factor. The four fixed timestamp PTP example computes ((140−100)−(260−230))/2 ns assuming symmetry. Neither actual clock synchronization nor a complete E-model is implemented.

## Demonstration and conclusion

1. Sign in as admin. Wait for primary, two Full neighbors and no active alerts. Check connectivity and show the ACL test. Open device details for the IT address.
2. Capture at three points. Show a request and reply in Wireshark. Test the C applications, file echo and TCP model. Compare the kernel and educational results.
3. Disable primary. Expand the completed history entry and read elapsed seconds, the small probe sample and six post-convergence replies. Verify the backup route and restore primary. Allow about 20 seconds for re-election. Repeat with WAN only.
4. Save a backup. Misassign HR using Fault tolerance, inspect evidence and run Ansible twice. Show the second recap. Try strict policy and restore the backup. Use a separate DNS failure for Diagnose & repair.
5. At 8 Mbps disable QoS and start a load. Wait for completion. Enable voice priority and QoS and start a second load. Compare both results, including what bulk traffic lost. Test multicast. Download metrics and audit CSVs.
6. Review Course outcomes. These badges show the latest saved operation status, not academic certification. Use the tests document and raw evidence when presenting.

Applications include campus policy rehearsals, change-control practice and predeployment QoS tuning. Advantages are repeatable fault injection and independent control/data plane checks. Limitations include shared CPU scheduling, a single host and no hardware forwarding. Future work could add redundant gateways, a second routing domain, physical time sources and a separate user-space TCP implementation. The evidence supports a bounded claim about redundant transit and queue scheduling under the tested workload.

## Viva

* Why probe beyond the router? An adjacency can be Full while filtering or a missing return route still drops traffic.
* Why can recovery take longer? A carrier-down event can remove a next hop immediately. Recovery must rebuild adjacency and propagate new link state.
* Why can health look green during a fault? Interface carrier alone cannot detect a VLAN error or failed name lookup.
* Why is low jitter insufficient? A consistently late stream has low jitter and may still miss its playout deadline.
* Why repeat the playbook? An unchanged second run tests idempotency of the managed attributes.
* Does TLS encryption establish peer identity? The client must also check trust, validity period and expected hostname.
* Is the model a TCP stack? No. The C endpoints use kernel TCP. The event model has no interoperable wire protocol.
* Why might TCP bulk slow after QoS? Giving delay-sensitive classes service and shorter queues can reduce the bandwidth that bulk borrows.
