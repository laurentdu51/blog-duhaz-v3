#!/bin/bash
set -e

NAMESPACE="mailserver"
PASSWD_FILE="/var/spool/mail/etc/passwd"
VHOSTS="/var/spool/mail/vhosts"

if [ $# -ne 2 ]; then
  echo "Usage: $0 <email> <password>"
  echo "Example: $0 john@duhaz.fr s3cret"
  exit 1
fi

EMAIL="$1"
PASSWORD="$2"
DOMAIN="${EMAIL#*@}"
USER="${EMAIL%@*}"

POD=$(kubectl -n "$NAMESPACE" get pod -l app=dovecot -o jsonpath='{.items[0].metadata.name}' 2>/dev/null)
if [ -z "$POD" ]; then
  echo "ERROR: No dovecot pod found in namespace $NAMESPACE"
  exit 1
fi

kubectl exec -n "$NAMESPACE" "$POD" -- sh -c "
  if grep -q '^$EMAIL:' $PASSWD_FILE 2>/dev/null; then
    echo 'ERROR: User $EMAIL already exists'
    exit 1
  fi
  mkdir -p $VHOSTS/$DOMAIN/$USER
  HASH=\$(doveadm pw -s SHA512-CRYPT -p '$PASSWORD')
  echo '$EMAIL:\$HASH:5000:5000:$VHOSTS/$DOMAIN/$USER' >> $PASSWD_FILE
  chown -R 5000:5000 $VHOSTS/$DOMAIN/$USER
  echo '✓ User $EMAIL added successfully'
"

echo "Domain:     $DOMAIN"
echo "Maildir:    $VHOSTS/$DOMAIN/$USER"
echo "Passwd:     $PASSWD_FILE"
echo ""
echo "User can now connect via IMAP (143/993) and SMTP (587)."
