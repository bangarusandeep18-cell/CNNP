# Local API

Use the same origin as the web application. All POST requests require Content-Type application/json, X-NetGuard equal to 1 and a JSON object. The signed session cookie is set by POST /api/login with role admin or viewer and password. POST /api/logout clears it. Session secrets are generated at worker startup.

|Method|Path|Access and result|
|---|---|---|
|GET|/health|Public 200 when monitored route is available, 503 during startup or route loss|
|GET|/api/state|Both roles. Devices, interface addresses, FRR neighbors and routes, switch state, firewall, tc, service probes, metrics, job, latest trials and 60 recent logs|
|GET|/api/events|Both roles. EventSource JSON snapshots every two seconds. Automatic reconnect after 25 events|
|GET|/api/export/metrics|Authenticated CSV, epoch seconds, latency and jitter in ms, loss %, Mbps, utilization %, active path|
|GET|/api/export/logs|Authenticated full audit CSV, including operation results|
|GET|/api/export/it.pcap, /api/export/gw.pcap, /api/export/remote.pcap|Authenticated latest capture for the named point|
|POST|/api/action/NAME|Administrator. 202 accepted, poll state until job is empty and inspect the corresponding log. 409 for concurrent operations|

Empty-object actions include baseline, security, transfer, sockets, capture, diagnose, ansible, backup, restore, traffic, stop (during traffic), multicast, transport, fail, recover, disconnect, connect, wrong_vlan, fix_vlan, dns_down, dns_up, loss and clear_loss. The diagnose operation attempts repairs. The stop response acknowledges cancellation and can take a poll to clear. Completed cancelled trials have a cancelled field and do not replace prior results.

Configure accepts any nonempty subset of the following fields in POST /api/action/configure.

    {"cost":10,"rate":8,"vlan":10,"policy":"standard","priority":"voice","qos":false}

Integer cost 2–45, Mbps 3–30, VLAN 10 or 30, policy standard or strict, priority voice or video, boolean qos. Theory takes numeric inputs as shown below.

    {"bw":20000000,"snr":20,"levels":4,"power":16,"gain":4,"loss":85,"delay":40,"jitter":7}

An invalid action or payload yields 400, missing session 401 and insufficient role 403. No command, path, target address or interface may be supplied by the caller. The network tools run with substantial privileges, so keep the console on localhost. For a worked API client see tests/http_check.py.
