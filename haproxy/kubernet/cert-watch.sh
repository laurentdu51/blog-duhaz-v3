#!/bin/sh
set -e

CERT_DIR=/etc/haproxy/certs
TLS_DIR=/etc/tls
PID_FILE=/var/run/haproxy/haproxy.pid

generate_pems() {
  reload_needed=false

  for d in "$TLS_DIR"/*/; do
    [ -d "$d" ] || continue
    domain=$(basename "$d")
    cert_file="${d}tls.crt"
    key_file="${d}tls.key"
    pem_file="${CERT_DIR}/${domain}.pem"

    if [ -f "$cert_file" ] && [ -f "$key_file" ]; then
      current_hash=$(cat "$cert_file" "$key_file" | sha256sum | cut -d' ' -f1)
      old_hash=""
      [ -f "$pem_file" ] && old_hash=$(sha256sum "$pem_file" | cut -d' ' -f1)

      if [ "$current_hash" != "$old_hash" ]; then
        cat "$cert_file" "$key_file" > "$pem_file"
        echo "cert-watch: updated $domain.pem"
        reload_needed=true
      fi
    fi
  done

  # Generate self-signed fallback if no certs yet
  if [ -z "$(ls -A "$CERT_DIR" 2>/dev/null)" ]; then
    openssl req -x509 -newkey rsa:2048 -keyout /tmp/fallback.key \
      -out /tmp/fallback.crt -days 365 -nodes \
      -subj "/CN=haproxy-fallback" 2>/dev/null
    cat /tmp/fallback.crt /tmp/fallback.key > "${CERT_DIR}/_fallback.pem"
    echo "cert-watch: generated self-signed fallback cert"
    reload_needed=true
  fi

  if $reload_needed && [ -f "$PID_FILE" ]; then
    pid=$(cat "$PID_FILE")
    if kill -0 "$pid" 2>/dev/null; then
      kill -HUP "$pid"
      echo "cert-watch: sent SIGHUP to HAProxy (pid $pid)"
    fi
  fi
}

generate_pems

echo "cert-watch: starting poll loop (every 300s)"
while true; do
  sleep 300
  generate_pems
done
