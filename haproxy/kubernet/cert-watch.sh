#!/bin/sh
set -e

if ! command -v openssl >/dev/null 2>&1; then
  apk add --no-cache openssl >/dev/null 2>&1
fi

CERT_DIR=/etc/haproxy/certs
TLS_DIR=/etc/tls
PID_FILE=/var/run/haproxy/haproxy.pid
EXPECTED_DOMAINS="data.duhaz.fr defiscoquins.fr duhaz.fr feeds.duhaz.fr mymusic.duhaz.fr n8n.duhaz.fr remote.duhaz.fr tools.duhaz.fr webmail.duhaz.fr www.duhaz.fr"

generate_default_cert() {
  if [ ! -f "${CERT_DIR}/_default.pem" ]; then
    openssl req -x509 -newkey rsa:2048 -keyout /tmp/default.key \
      -out /tmp/default.crt -days 3650 -nodes \
      -subj "/CN=haproxy-default/O=HAProxy/C=FR" 2>/dev/null
    cat /tmp/default.crt /tmp/default.key > "${CERT_DIR}/_default.pem"
    chmod 600 "${CERT_DIR}/_default.pem"
    echo "cert-watch: generated _default.pem self-signed cert"
  fi
}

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

  if $reload_needed && [ -f "$PID_FILE" ]; then
    pid=$(cat "$PID_FILE")
    if kill -0 "$pid" 2>/dev/null; then
      kill -HUP "$pid"
      echo "cert-watch: sent SIGHUP to HAProxy (pid $pid)"
    fi
  fi
}

wait_for_all_certs() {
  missing=""
  for domain in $EXPECTED_DOMAINS; do
    if [ ! -f "${CERT_DIR}/${domain}.pem" ]; then
      missing="${missing} ${domain}"
    fi
  done
  if [ -n "$missing" ]; then
    echo "cert-watch: waiting for certs:${missing}"
    return 1
  fi
  echo "cert-watch: all expected PEM files are present"
  return 0
}

generate_default_cert

if [ "${CERTWATCH_MODE}" = "init" ]; then
  echo "cert-watch: running in INIT mode (one-shot)"
  generate_pems

  retries=0
  max_retries=30
  while ! wait_for_all_certs; do
    retries=$((retries + 1))
    if [ "$retries" -ge "$max_retries" ]; then
      echo "cert-watch: WARNING - not all certs ready after ${max_retries} retries, proceeding anyway"
      break
    fi
    echo "cert-watch: retry ${retries}/${max_retries} in 10s..."
    sleep 10
  done

  generate_pems
  echo "cert-watch: init complete, exiting"
  exit 0
fi

echo "cert-watch: running in DAEMON mode"
generate_pems

echo "cert-watch: starting poll loop (every 30s)"
while true; do
  sleep 30
  generate_pems
done
