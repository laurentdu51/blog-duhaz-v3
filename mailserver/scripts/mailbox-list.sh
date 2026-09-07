#!/bin/bash
set -e

NAMESPACE="mailserver"
PASSWD_FILE="/var/spool/mail/etc/passwd"
VHOSTS="/var/spool/mail/vhosts"

POD=$(kubectl -n "$NAMESPACE" get pod -l app=dovecot -o jsonpath='{.items[0].metadata.name}' 2>/dev/null)
if [ -z "$POD" ]; then
  echo "ERROR: No dovecot pod found in namespace $NAMESPACE"
  exit 1
fi

echo "Mailbox users:"
echo "──────────────"
kubectl exec -n "$NAMESPACE" "$POD" -- sh -c "
  if [ ! -f $PASSWD_FILE ]; then
    echo '(no passwd file)'
    exit 0
  fi
  awk -F: '!/^#/ && NF>0 {
    printf \"  %-30s maildir: %s\\n\", \$1, \$5
  }' $PASSWD_FILE
"

echo ""
echo "Disk usage:"
kubectl exec -n "$NAMESPACE" "$POD" -- sh -c "
  if [ -d $VHOSTS ]; then
    du -sh $VHOSTS/*/* 2>/dev/null | while read size path; do
      user=\$(echo \"\$path\" | sed 's|$VHOSTS/||' | tr '/' '@')
      printf \"  %-30s %s\\n\" \"\$user\" \"\$size\"
    done
  fi
" 2>/dev/null || echo "  (no data yet)"
