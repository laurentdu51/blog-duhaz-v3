#!/bin/bash
set -e

NAMESPACE="mailserver"
PASSWD_FILE="/var/spool/mail/etc/passwd"
VHOSTS="/var/spool/mail/vhosts"

if [ $# -ne 1 ]; then
  echo "Usage: $0 <email>"
  echo "Example: $0 john@duhaz.fr"
  exit 1
fi

EMAIL="$1"
DOMAIN="${EMAIL#*@}"
USER="${EMAIL%@*}"

POD=$(kubectl -n "$NAMESPACE" get pod -l app=dovecot -o jsonpath='{.items[0].metadata.name}' 2>/dev/null)
if [ -z "$POD" ]; then
  echo "ERROR: No dovecot pod found in namespace $NAMESPACE"
  exit 1
fi

kubectl exec -n "$NAMESPACE" "$POD" -- sh -c "
  if [ ! -f $PASSWD_FILE ]; then
    echo 'ERROR: Passwd file not found'
    exit 1
  fi
  if ! grep -q '^$EMAIL:' $PASSWD_FILE 2>/dev/null; then
    echo 'ERROR: User $EMAIL not found'
    exit 1
  fi
  sed -i '/^$EMAIL:/d' $PASSWD_FILE
  echo '✓ User $EMAIL removed from passwd file'
"

echo ""
echo "To also delete the maildir (emails):"
echo "  kubectl exec -n $NAMESPACE $POD -- rm -rf $VHOSTS/$DOMAIN/$USER"
echo ""
echo "WARNING: Maildir deletion is permanent!"
