#!/bin/bash
set -e

NAMESPACE="mailserver"
PASSWD_FILE="/var/spool/mail/etc/passwd"
VHOSTS="/var/spool/mail/vhosts"

if [ $# -ne 2 ]; then
  echo "Usage: $0 <email> <new-password>"
  echo "Example: $0 john@duhaz.fr newS3cret"
  exit 1
fi

EMAIL="$1"
PASSWORD="$2"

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

  DOMAIN=\"\${EMAIL#*@}\"
  USER=\"\${EMAIL%@*}\"
  MAILDIR=\"$VHOSTS/\$DOMAIN/\$USER\"

  HASH=\$(doveadm pw -s SHA512-CRYPT -p '$PASSWORD')
  sed -i \"s|^$EMAIL:.*|$EMAIL:\$HASH:5000:5000:\$MAILDIR|\" $PASSWD_FILE
  echo '✓ Password changed for $EMAIL'
"
