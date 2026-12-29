# NetGuard Enterprise

**Design and Implementation of a Fault-Tolerant Enterprise Network with Automated Configuration and Traffic Optimization**

25CS2208E · Windows 11, Docker Desktop Linux containers, optional Ubuntu WSL 2. The browser, API, namespaces, FRR and switches run in one local lab service. No physical NIC, cloud account or host routing change is required. Use this only on a trusted development computer. The container has NET_ADMIN, NET_RAW and SYS_ADMIN with relaxed system path and AppArmor constraints for namespaces and forwarding. It has no host networking, Docker socket or host filesystem mount. Never expose its HTTP management port to a LAN. The separate TLS exercise runs inside the lab.

## Quick start from Windows PowerShell

Save the ZIP to Downloads. Start Docker Desktop, select Linux containers and wait for the engine. Use a fresh extraction directory.

    Set-Location "$HOME\Downloads"
    Expand-Archive -LiteralPath .\NetGuard-Enterprise.zip -DestinationPath .\NetGuardLab
    Set-Location .\NetGuardLab\NetGuard-Enterprise
    docker version
    powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\start.ps1
    Get-Content .env
    Start-Process http://127.0.0.1:8080

Choose Administrator with ADMIN_PASSWORD or Viewer with VIEW_PASSWORD. Keep .env private. The launchers generate random passwords on first use. Do not copy the example unchanged. To rotate, edit .env and run docker compose up -d --force-recreate. One build starts both the compiled Vite interface and Flask via Gunicorn. To open the source in VS Code run `code .` here.

## Ubuntu WSL alternative

Pick one copy to run. In PowerShell check `wsl --list --verbose`. For a missing distro use `wsl --install -d Ubuntu` in an elevated PowerShell, restart when requested and create the Ubuntu account. For version 1 use `wsl --set-version Ubuntu 2`. In Docker Desktop enable the WSL 2 engine and Settings → Resources → WSL integration → Ubuntu. Apply and restart. After the Windows extraction above run `wsl -d Ubuntu`. In Ubuntu use the following commands, substituting your Windows account if different.

    cd /mnt/c/Users/sandeep/Downloads/NetGuardLab/NetGuard-Enterprise
    docker version
    docker compose version
    bash scripts/start.sh
    cat .env
    code .

Open http://127.0.0.1:8080 in Windows. To work in the Linux filesystem instead, copy the project before first launch with `cp -r . ~/NetGuard-Enterprise && cd ~/NetGuard-Enterprise`. If openssl is missing, use `sudo apt update && sudo apt install -y openssl`. There is no need to install FRR, C libraries or Python packages on the host. The first image build needs internet. The launchers run scripts/check.sh inside Docker to test the kernel actually used by the service.

## Verification and operations

Run tests from the project directory. Leave the dashboard at its clean baseline with no traffic job while testing the live API. The disruptive network suite uses a separate temporary container with no external network or persistent volume.

    docker compose ps
    docker compose exec -T lab python3 -m tests.http_check
    docker compose exec -T lab python3 -m unittest -v tests.test_app
    docker run --rm --network none --cap-add SYS_ADMIN --cap-add NET_ADMIN --security-opt apparmor=unconfined --security-opt systempaths=unconfined netguard-lab:local bash -ec "mkdir -p /data; bash scripts/init.sh; python3 -m tests.live"

Ubuntu shortcut for unit and isolated network suites with saved text reports is `bash scripts/test.sh`. For the optional Docker state feed, leave `bash scripts/status.sh` running in another WSL terminal. It forwards only the Compose state and health text every 10 seconds. Without it, the dashboard reports the latest actual Docker health-check result. Use docker compose ps for the full service state. Telemetry and API operation are independent of the feed.

    docker compose logs --tail 60 lab
    docker compose exec lab cat /run/setup
    docker compose exec lab ip netns exec gw vtysh -N gw -c "show ip route"
    docker compose exec lab ovs-appctl bond/show
    docker compose exec lab ovs-appctl rstp/show
    docker compose exec lab ip netns exec it tc -s class show dev eth0
    docker compose down
    docker compose up -d --wait --wait-timeout 120

Down removes the private network and namespaces. The records volume retains config, logs, latest trials and captures. For a deliberate full reset export evidence first, then use `docker compose down -v`. This deletes lab records. Run the launcher again. Avoid launching two project copies concurrently because the Compose project name and port are shared.

## Troubleshooting

* Engine pipe missing or Ubuntu says docker could not be found — wait for Desktop, check integration or use PowerShell. Avoid running a competing daemon in WSL. If Desktop stops under memory pressure close unused applications. A useful initial VM budget is 2–4 vCPUs and 4 GB RAM.
* Port occupied — edit the left 8080 in docker-compose.yml to 8088 and open that port. Keep 127.0.0.1. If setup fails inspect /run/setup and docker compose logs. A cold start can take tens of seconds after image build. Sign in again after restarts.
* Build version mismatch — frontend versions are in package-lock.json. The Dockerfile checks direct Debian package versions against packages.lock for the tested amd64 Bookworm installation. Debian replaces packages. For a consciously updated build run `docker compose build --build-arg CHECK_PINS=0`, then `docker compose run --rm lab bash scripts/check.sh`, `docker compose up -d --wait --wait-timeout 120` and rerun all tests. This bypass affects version comparison only. Review and update the lock before reusing the launchers. Base distribution and transitive packages can change.
* Missing kernel modules — if OVS cannot create a bridge, the lab tries VLAN-aware Linux bridges. LACP and RSTP exercises then require another kernel. If netem, HTB, veth, namespaces, nftables or forwarding fail, use the VM below. A failure in a partially initialized OVS can also require the VM.
* Empty graphs — check the live feed, allow two polls and inspect System logs. An em dash means no sample. Restore primary before disconnecting just the WAN. After intentionally configuring HR on VLAN 30, redeploy VLAN 10 before running baseline. Use Diagnose & repair for transient faults. A saved backup holds one set of managed settings. Before restoring confirm the desired copy in System logs.
* Capture analysis — download the three files under Network analytics, open in Wireshark, filter icmp and match sequence numbers. Simultaneous health probes also appear. Filter `ip.len == 1500` for MTU probes. Never run host captures for this exercise.

### Linux VM fallback

Use an Ubuntu 24.04 amd64 VM with NAT, 2–4 CPUs, 4 GB RAM and 25 GB disk. Copy the extracted project into the guest. Run the following inside the VM.

    sudo apt update
    sudo apt install -y docker.io docker-compose-v2 openssl linux-modules-extra-$(uname -r)
    sudo systemctl enable --now docker
    sudo modprobe openvswitch
    sudo modprobe sch_netem
    sudo modprobe sch_htb
    cd ~/NetGuard-Enterprise
    sudo bash scripts/start.sh
    sudo cat .env
    sudo bash scripts/test.sh

Use the guest browser on localhost. If using SSH forward 8080 over an existing connection with `ssh -L 8080:127.0.0.1:8080 user@guest`. VM installation was not exercised here.

See [project report](docs/REPORT.md), [tests](docs/TESTS.md) and [live evidence](docs/trial.log).

For the optional container health feed in a separate PowerShell window, use the project directory and run powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\status.ps1. Stop the watcher with Ctrl+C. See [API reference](docs/API.md) for authentication, operation names and settings.

## Browser regression check

The optional tests/browser.cjs uses Microsoft Edge and Node.js. Run it on a clean lab instance with no other operator. It takes down virtual links, changes ACLs and QoS, overwrites the single backup slot and trial results, and replaces the latest captures. Keep a separate copy of any results you need. Use the default settings for the test. It does not affect Windows adapters. To repeat the check with PowerShell after startup, use the project directory.

    npm.cmd install --prefix ..\browser-test --no-audit --no-fund playwright-core@1.56.1
    $env:NODE_PATH = (Resolve-Path ..\browser-test\node_modules).Path
    node tests/browser.cjs

The test reads credentials from the local .env. It uses an isolated Edge session. It checks both roles, real operation results, navigation, horizontal overflow at 390 and 1366 px, topology nodes, trial cancellation, the download links and logout. Allow several minutes. If interrupted, restore primary, restore server link, clear loss, restore HR, restore the backup and check connectivity before running it again. For extra evidence, set SHOTS to an existing directory before running the test.
