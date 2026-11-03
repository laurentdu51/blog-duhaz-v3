#!/bin/bash
# Migrate mail data, certs, and Sieve rules from rpi1 to the new k8s cluster.
#
# Prerequisites:
#   - kubectl context pointing to the cluster
#   - SSH access to rpi1 (user: pi)
#   - Mailserver pods running in namespace 'mailserver'
#   - PVCs: mailserver-mail, mailserver-certs
#
# Usage: ./migrate-from-rpi.sh [rpi1-host]
set -euo pipefail

RPI1="${1:-rpi1}"
NAMESPACE="mailserver"
SSH_USER="pi"

echo "=== Migration from $RPI1 ==="
echo ""

# ── 1. Certs ────────────────────────────────────────
echo "--- Step 1/6: TLS certs ---"
CERT_POD=$(kubectl -n "$NAMESPACE" get pod -l app=postfix -o jsonpath='{.items[0].metadata.name}' 2>/dev/null)
if [ -z "$CERT_POD" ]; then
  echo "ERROR: No postfix pod found"
  exit 1
fi

echo "Copying certs from $RPI1 to certs PVC (via postfix pod)..."
ssh "$SSH_USER@$RPI1" \
  "sudo tar czf /tmp/certs.tgz -C /mnt/nas/Caddy/ssl/mail.duhaz.fr . && sudo chown $USER /tmp/certs.tgz"
scp "$SSH_USER@$RPI1:/tmp/certs.tgz" /tmp/certs.tgz
ssh "$SSH_USER@$RPI1" "rm /tmp/certs.tgz"
kubectl -n "$NAMESPACE" exec "$CERT_POD" -- mkdir -p /etc/letsencrypt/mail.duhaz.fr
kubectl -n "$NAMESPACE" cp /tmp/certs.tgz "$CERT_POD:/etc/letsencrypt/mail.duhaz.fr/"
kubectl -n "$NAMESPACE" exec "$CERT_POD" -- tar xzf /etc/letsencrypt/mail.duhaz.fr/certs.tgz \
  -C /etc/letsencrypt/mail.duhaz.fr/ && \
  kubectl -n "$NAMESPACE" exec "$CERT_POD" -- rm /etc/letsencrypt/mail.duhaz.fr/certs.tgz
rm /tmp/certs.tgz
echo "✓ Certs migrated"

# ── 2. Maildirs ─────────────────────────────────────
echo ""
echo "--- Step 2/6: Maildir data ---"
MAIL_POD=$(kubectl -n "$NAMESPACE" get pod -l app=dovecot -o jsonpath='{.items[0].metadata.name}' 2>/dev/null)
if [ -z "$MAIL_POD" ]; then
  echo "ERROR: No dovecot pod found"
  exit 1
fi

echo "Copying maildirs (this may take a while)..."
ssh "$SSH_USER@$RPI1" \
  "sudo tar czf /tmp/maildata.tgz -C /data/user-data/mail/box/vhosts . && sudo chown $USER /tmp/maildata.tgz"
scp "$SSH_USER@$RPI1:/tmp/maildata.tgz" /tmp/maildata.tgz
ssh "$SSH_USER@$RPI1" "rm /tmp/maildata.tgz"
kubectl -n "$NAMESPACE" exec "$MAIL_POD" -- mkdir -p /var/spool/mail/vhosts
kubectl -n "$NAMESPACE" cp /tmp/maildata.tgz "$MAIL_POD:/var/spool/mail/vhosts/"
kubectl -n "$NAMESPACE" exec "$MAIL_POD" -- tar xzf /var/spool/mail/vhosts/maildata.tgz \
  -C /var/spool/mail/vhosts/ && \
  kubectl -n "$NAMESPACE" exec "$MAIL_POD" -- rm /var/spool/mail/vhosts/maildata.tgz
rm /tmp/maildata.tgz
echo "✓ Maildirs migrated"

# ── 3. Fix ownership ────────────────────────────────
echo ""
echo "--- Step 3/6: Fix ownership ---"
kubectl -n "$NAMESPACE" exec "$MAIL_POD" -- sh -c "
  chown -R 5000:5000 /var/spool/mail/vhosts
  mkdir -p /var/spool/mail/etc /var/spool/mail/sieve
"
echo "✓ Ownership set to 5000:5000"

# ── 4. Sieve scripts ────────────────────────────────
echo ""
echo "--- Step 4/6: Sieve scripts ---"
kubectl -n "$NAMESPACE" exec "$MAIL_POD" -- mkdir -p /var/spool/mail/sieve/duhaz.fr/laurent

ssh "$SSH_USER@$RPI1" \
  "sudo tar czf /tmp/sieve.tgz -C /data/user-data/mail/dovecot/sieve . && sudo chown $USER /tmp/sieve.tgz"
scp "$SSH_USER@$RPI1:/tmp/sieve.tgz" /tmp/sieve.tgz
ssh "$SSH_USER@$RPI1" "rm /tmp/sieve.tgz"
kubectl -n "$NAMESPACE" cp /tmp/sieve.tgz "$MAIL_POD:/var/spool/mail/sieve/"
kubectl -n "$NAMESPACE" exec "$MAIL_POD" -- tar xzf /var/spool/mail/sieve/sieve.tgz \
  -C /var/spool/mail/sieve/ && \
  kubectl -n "$NAMESPACE" exec "$MAIL_POD" -- rm /var/spool/mail/sieve/sieve.tgz
rm /tmp/sieve.tgz

kubectl -n "$NAMESPACE" exec "$MAIL_POD" -- sh -c "
  chown -R 5000:5000 /var/spool/mail/sieve
  # Link laurent's sieve script if not already the active one
  if [ -f /var/spool/mail/sieve/duhaz.fr/laurent/rules_laurent.sieve ]; then
    ln -sf /var/spool/mail/sieve/duhaz.fr/laurent/rules_laurent.sieve \
      /var/spool/mail/sieve/duhaz.fr/laurent/.dovecot.sieve
  fi
"
echo "✓ Sieve scripts migrated"

# ── 5. Postfix config (maps) ────────────────────────
echo ""
echo "--- Step 5/6: Postfix config ---"
POSTFIX_POD=$(kubectl -n "$NAMESPACE" get pod -l app=postfix -o jsonpath='{.items[0].metadata.name}' 2>/dev/null)
if [ -z "$POSTFIX_POD" ]; then
  echo "WARNING: No postfix pod found, skipping config copy"
else
  ssh "$SSH_USER@$RPI1" \
    "sudo tar czf /tmp/postfix.tgz -C /data/user-data/mail/conf .
     sudo chown $USER /tmp/postfix.tgz"
  scp "$SSH_USER@$RPI1:/tmp/postfix.tgz" /tmp/postfix.tgz
  ssh "$SSH_USER@$RPI1" "rm /tmp/postfix.tgz"
  kubectl -n "$NAMESPACE" exec "$POSTFIX_POD" -- mkdir -p /tmp/postfix-migrate
  kubectl -n "$NAMESPACE" cp /tmp/postfix.tgz "$POSTFIX_POD:/tmp/postfix-migrate/"
  kubectl -n "$NAMESPACE" exec "$POSTFIX_POD" -- tar xzf /tmp/postfix-migrate/postfix.tgz \
    -C /tmp/postfix-migrate/ || true
  rm /tmp/postfix.tgz
  echo "✓ Postfix configs copied to /tmp/postfix-migrate (review before merging)"
fi

# ── 6. Verify ───────────────────────────────────────
echo ""
echo "--- Step 6/6: Verification ---"
kubectl -n "$NAMESPACE" exec "$MAIL_POD" -- sh -c "
  echo 'Maildirs:'
  ls -la /var/spool/mail/vhosts/
  echo ''
  echo 'Disk usage:'
  du -sh /var/spool/mail/vhosts/*/* 2>/dev/null || echo '(no subdirs)'
  echo ''
  echo 'Sieve scripts:'
  find /var/spool/mail/sieve -name '*.sieve' -o -name '.dovecot.sieve' 2>/dev/null
  echo ''
  echo 'Certs:'
  ls -la /etc/letsencrypt/mail.duhaz.fr/ 2>/dev/null || echo '(not mounted on dovecot)'
"

echo ""
echo "=== Migration complete ==="
echo ""
echo "Next steps:"
echo "  1. Check IMAP: kubectl port-forward -n $NAMESPACE service/imap 1143:143"
echo "  2. Check SMTP: kubectl port-forward -n $NAMESPACE service/smtp 1025:25"
echo "  3. Update DNS: mail.duhaz.fr → MetalLB IPs"
echo "  4. Configure SnappyMail web UI"
