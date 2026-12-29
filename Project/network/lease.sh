#!/bin/sh
case "$1" in bound|renew)
ip addr replace "$ip/26" dev "$interface"
ip route replace default via "$router"
echo "$ip $router $dns" > /run/lease
;; esac
