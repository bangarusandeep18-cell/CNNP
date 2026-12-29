#!/bin/bash
result=0
curl -fsS --max-time 3 http://127.0.0.1:8080/health >/dev/null || result=$?
if [ "$result" -eq 0 ]; then echo 'health check passed'; else echo 'health check failed'; fi >/run/check.tmp
mv /run/check.tmp /run/check
exit "$result"
