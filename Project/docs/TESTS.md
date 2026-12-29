# Verification record

Environment used for the recorded run was Docker Desktop Linux containers on Windows, WSL 2 kernel 6.18.58.1, Debian Bookworm amd64. PowerShell started Compose. The initial isolated suite used the base image and copied lab sources with the C executable built inside the container. The full Dockerfile subsequently compiled the UI and C programs and was checked via the Compose HTTP endpoint. See trial.log, unit.log, http.log and recheck.log in this directory. Raw network logs show truncated display excerpts for some successful cases. A printed PASS reflects the assertions in tests/live.py. Measurements vary with scheduling and random loss. No values are preloaded into the dashboard.

|Requirement|Test and success criterion|Observed during initial validation|
|---|---|---|
|1 Connectivity|baseline must receive an IT reply from 198.18.0.2 and management must reach .226|Pass, both True|
|2 Inter-VLAN|security must reach Finance from IT and baseline must reach fd44:40::2|Pass, IPv4 and IPv6 replies|
|3 Isolation|HR gateway reachable while HR to Finance fails with positive IT control|Pass, all three assertions true|
|4 DHCP|HR lease received through relay, .129 gateway present|Pass, .154 with .129 and .226 in trial.log|
|5 DNS|A response for app.campus.test must equal 198.18.0.2|Pass via dig and C resolver|
|6 Adjacencies|Two Full entries at gw|Pass, router IDs .2 and .3|
|7 Primary failure|Begin on primary, take both transit interfaces down, observe backup plus reply within 5 s|Pass, 0.079 s in trial.log, 1 of 2 probes lost during the short transition|
|8 Backup activation|Require backup forwarding and 6 of 6 additional replies|Pass, next hop 10.45.0.6|
|9 Recovery|Restore both interfaces, wait up to 22 s for primary and require 6 of 6 replies|Pass, 10.096 s, 178/178 probes returned during recovery. Recovery exceeded 5 s|
|10 TCP/UDP|HTTP GET response body NetGuard, exact UDP echo, TLS trust and two negative checks|Pass, TLS 1.3, mismatched name and future validation time rejected|
|11 File|Compare 1,048,576 random bytes following full round trip under 8 ms and 0.5% remote egress netem|Pass, byte equality, three drops in initial tc sample|
|12 Firewall|Apply strict profile and require HR → IT denied, then standard policy restored|Pass in rollout|
|13 QoS|All three receiver rates positive in both scheduling modes, EF probe series nonempty|Pass. See measured trade-off below|
|14 Idempotency|Misassign live HR tag, run Ansible twice, require changed=0 on second run and restored HR reachability|Pass, first run changed=1|
|15 Rollback|Require saved intent restored and HR → IT reachable|Pass, default cost 10 and standard policy|
|16 API|Flask unauthenticated and role denials, schema checks, job execution, CSV, live SSE and binary download|Pass, 5 unit/API tests and running HTTP checks|

The failover timer starts before administrative interface shutdown and ends after a matching route lookup and successful probe. This includes process launch and polling overhead. It approximates user-visible convergence and is not an isolated SPF CPU measurement. The percentage from two transition packets is not a long-run loss rate. The secondary verification checks for sustained black-holing over six probes only.

### Congestion trial, initial 8 Mbps cap

|Metric|Shared FIFO|QoS enabled|
|---|---:|---:|
|EF ping p95, ms|251.000|0.211|
|Voice jitter, ms|24.721|0.040|
|Voice receiver Mbps|0.0787|0.0787|
|Video receiver Mbps|2.1318|3.9367|
|TCP receiver Mbps|5.4772|3.6877|
|Reported UDP loss, % (both profiles)|0|0|

The UDP generator can be backpressured. A lower receiver rate with zero reported UDP loss does not imply delivery at the requested source rate. Treat this as one paired observation. Improvement is not hardcoded as a test criterion. Repeat with identical rates and priorities before drawing a statistical conclusion.

### Repetition and remaining checks

Follow README for the exact commands. The live suite must end with Failed: [] and exit zero. Investigate any traceback before presenting. To rerun just the extra fault checks after building the ZIP source, run the following command from PowerShell or Ubuntu.

    docker run --rm --network none --cap-add SYS_ADMIN --cap-add NET_ADMIN --security-opt apparmor=unconfined --security-opt systempaths=unconfined netguard-lab:local bash -ec "mkdir -p /data; bash scripts/init.sh; python3 -m tests.faults"

The extra checks require reconnection after WAN loss, a finding for each injected fault and successful verification after repair. The separate Wireshark inspection, optional Docker status watchers, Ubuntu launcher with enabled WSL integration, Linux bridge fallback and VM installation have no recorded pass. No 10k, custom TCP, physical radio, PTP hardware or multi-host resiliency test was performed.

### Additional observations on the packaged Docker image

The second complete run in recheck.log ended with an empty failure list. A subsequent standalone WAN disconnection reached the backup and delivered a probe in 0.130 s, followed by 6/6 successful probes. Reconnection selected the primary again in 14.767 s, with 262/262 replies during that period. The DNS/server-link, HR tag and netem faults each produced a finding followed by verified=True after repair. These additional actions were called directly through the jobs module. The separate tests/faults.py wrapper is provided to repeat them.

### Edge browser regression

See browser.log and dashboard.png. A local Microsoft Edge run of tests/browser.cjs passed all 10 pages as administrator and viewer. The script counted 34 distinct action and sign-in/out labels, in addition to the navigation controls. It exercised both Deploy forms, all 14 topology nodes, stop during active load, before/after traffic generation, both ACLs with HR → IT enforcement, backup and restore, Ansible, socket programming, model and calculator actions, CSV exports and three packet captures. It checked overflow at 390 and 1366 pixels, disabled viewer actions, input bounds and HTTP 401 after signing out. A separate 390 × 844 emulated touch run reached all ten pages with no document-width overflow. These are browser emulations, not tests on a physical phone.

The first pass revealed that a new login inherited the previous page. The updated UI resets navigation at logout. It displays the actual Docker health check when the optional Compose watcher is absent. Outcome badges now use the latest saved action result across the audit history. The final live state had no alerts, primary forwarding, standard firewall, HR VLAN 10, primary-facing cost 10, QoS off and an 8 Mbps rate.
