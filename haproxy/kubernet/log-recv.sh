#!/bin/sh
apk add --no-cache socat >/dev/null 2>&1
mkdir -p /var/log/haproxy
touch /var/log/haproxy/haproxy.log
while true; do
  socat -u UDP-RECVFROM:1514,reuseaddr,fork - 2>/dev/null |
    while IFS= read -r line; do
      echo "$line" | sed 's/^<[0-9]*>[^]]*]: //' | awk -f /scripts/htlog2combined.awk >> /var/log/haproxy/haproxy.log
    done
  sleep 1
done
