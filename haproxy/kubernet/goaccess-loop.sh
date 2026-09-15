#!/bin/sh
while true; do
  goaccess /var/log/haproxy/haproxy-*.log \
    --log-format='%h %^ %^ [%d:%t] "%r" %s %b "%R" "%u"' \
    --date-format='%d/%b/%Y' --time-format='%H:%M:%S' \
    --no-global-config -o /usr/share/nginx/html/stats.html
  sleep 60
done
