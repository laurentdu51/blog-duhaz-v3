#!/bin/sh
apk add --no-cache socat >/dev/null 2>&1
mkdir -p /var/log/haproxy
LOG="/var/log/haproxy/haproxy-$(hostname).log"
touch "$LOG"

prune() {
  find /var/log/haproxy -name 'haproxy-*.log' -type f -mtime +30 -delete
}

prune
count=0
while true; do
  socat -u UDP-RECVFROM:1514,reuseaddr,fork - 2>/dev/null |
    while IFS= read -r line; do
      echo "$line" | sed 's/^<[0-9]*>[^]]*]: //' | awk -f /scripts/htlog2combined.awk >> "$LOG"
    done
  sleep 1
  count=$((count + 1))
  if [ $count -ge 21600 ]; then
    prune
    count=0
  fi
done
