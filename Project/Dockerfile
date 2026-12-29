FROM node:22.16.0-bookworm-slim AS ui
WORKDIR /ui
COPY frontend/package*.json ./
RUN npm ci --no-audit --no-fund
COPY frontend .
RUN npm run build

FROM debian:bookworm-slim AS base
ENV DEBIAN_FRONTEND=noninteractive PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
RUN apt-get update && apt-get install -y --no-install-recommends \
 gcc libc6-dev libssl-dev openssl ca-certificates python3 python3-flask gunicorn ansible-core \
 iproute2 iputils-ping dnsmasq-base dnsutils busybox nftables openvswitch-switch frr \
 iperf3 tcpdump tshark procps curl ethtool && rm -rf /var/lib/apt/lists/*
WORKDIR /lab

FROM base
COPY packages.lock .
ARG CHECK_PINS=1
RUN if [ "$CHECK_PINS" = 1 ]; then while IFS='=' read -r name version; do test "$(dpkg-query -W -f='${Version}' "$name")" = "$version" || { echo "Version mismatch: $name. See README."; exit 1; }; done < packages.lock; fi
COPY . .
RUN gcc -O2 -Wall -Wextra -Werror network-programming/lab.c -o /usr/local/bin/sockets -lssl -lcrypto
COPY --from=ui /ui/dist public
CMD ["bash","scripts/boot.sh"]
