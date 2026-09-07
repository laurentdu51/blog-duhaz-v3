#!/bin/bash
set -e

NAMESPACE="mailserver"

if [ $# -ne 3 ]; then
  echo "Usage: $0 <gmail-user> <duhaz-user> <password>"
  echo "Import a single mailbox from Gmail to the Dovecot server"
  echo ""
  echo "Examples:"
  echo "  $0 john@gmail.com john@duhaz.fr s3cret"
  exit 1
fi

GMAIL_USER="$1"
LOCAL_USER="$2"
PASSWORD="$3"

kubectl -n "$NAMESPACE" run imapsync-manual --restart=Never --image=gilleslamiral/imapsync:latest \
  --command -- imapsync \
    --host1 imap.gmail.com --port1 993 --ssl1 \
    --user1 "$GMAIL_USER" --password1 "$PASSWORD" \
    --host2 dovecot-internal.mailserver.svc.cluster.local --port2 143 --tls2 \
    --user2 "$LOCAL_USER" --password2 "$PASSWORD" \
    --delete2 --expunge2 \
    --exclude "&lk9H4A2x2PA- &2kb4A7v4A- ([Gmail])"

echo "Waiting for imapsync to complete..."
kubectl -n "$NAMESPACE" wait --for=condition=complete pod/imapsync-manual --timeout=300s 2>/dev/null || \
  kubectl -n "$NAMESPACE" wait --for=condition=failed pod/imapsync-manual --timeout=10s 2>/dev/null || true

echo ""
kubectl -n "$NAMESPACE" logs pod/imapsync-manual --tail=20 2>/dev/null || true
echo ""

kubectl -n "$NAMESPACE" delete pod imapsync-manual --grace-period=5 --wait=false 2>/dev/null || true
echo "✓ Import job completed (pod will be cleaned up)"
