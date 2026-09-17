#!/bin/bash
set -e

NAMESPACE="mailserver"

if [ $# -lt 3 ]; then
  echo "Usage: $0 <gmail-user> <duhaz-user> <password> [--mirror]"
  echo "Import a single mailbox from Gmail to the Dovecot server"
  echo ""
  echo "The destination is NEVER modified by default (safe one-way import)."
  echo ""
  echo "Examples:"
  echo "  $0 john@gmail.com john@duhaz.fr s3cret"
  echo ""
  echo "DANGER: '--mirror' adds  --delete2 --expunge2  (deletes local mail not present"
  echo "        in Gmail). Only use it deliberately, after a verified backup."
  exit 1
fi

GMAIL_USER="$1"
LOCAL_USER="$2"
PASSWORD="$3"
MIRROR="${4:-}"

EXTRA_FLAGS=""
if [ -n "$MIRROR" ]; then
  if [ "$MIRROR" != "--mirror" ]; then
    echo "Unknown 4th argument: $MIRROR (expected --mirror)" >&2
    exit 1
  fi
  echo "WARNING: --mirror enabled: local mails absent from Gmail will be DELETED." >&2
  read -r -p "Type 'destroy' to continue with the mirror/delete mode: " CONFIRM
  if [ "$CONFIRM" != "destroy" ]; then
    echo "Aborted." >&2
    exit 1
  fi
  EXTRA_FLAGS="--delete2 --expunge2"
fi

kubectl -n "$NAMESPACE" run imapsync-manual --restart=Never --image=gilleslamiral/imapsync:latest \
  --command -- imapsync \
    --host1 imap.gmail.com --port1 993 --ssl1 \
    --user1 "$GMAIL_USER" --password1 "$PASSWORD" \
    --host2 dovecot-internal.mailserver.svc.cluster.local --port2 143 --tls2 \
    --user2 "$LOCAL_USER" --password2 "$PASSWORD" \
    $EXTRA_FLAGS \
    --exclude "&lk9H4A2x2PA- &2kb4A7v4A- ([Gmail])"

echo "Waiting for imapsync to complete..."
kubectl -n "$NAMESPACE" wait --for=condition=complete pod/imapsync-manual --timeout=300s 2>/dev/null || \
  kubectl -n "$NAMESPACE" wait --for=condition=failed pod/imapsync-manual --timeout=10s 2>/dev/null || true

echo ""
kubectl -n "$NAMESPACE" logs pod/imapsync-manual --tail=20 2>/dev/null || true
echo ""

kubectl -n "$NAMESPACE" delete pod imapsync-manual --grace-period=5 --wait=false 2>/dev/null || true
echo "✓ Import job completed (pod will be cleaned up)"
