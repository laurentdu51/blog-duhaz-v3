#!/bin/bash
# daily-retro.sh - Lance l'analyse rétrospective quotidienne des sessions opencode
# Usage: ./scripts/daily-retro.sh [--all]
# 
# Prévu pour être exécuté via cron (ex: 0 23 * * *)

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"
LOG_FILE="/tmp/daily-retro.log"

cd "$PROJECT_DIR"

echo "[$(date '+%Y-%m-%d %H:%M:%S')] Démarrage de l'analyse rétrospective..." >> "$LOG_FILE"

# Mode: --all pour rattrapage historique, sinon analyse du jour
MODE="${1:-today}"

if [ "$MODE" = "--all" ]; then
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] Mode: rattrapage historique complet" >> "$LOG_FILE"
    # Lance opencode en mode CLI avec la commande retrospective
    opencode /retrospective --all 2>&1 >> "$LOG_FILE"
else
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] Mode: analyse du jour" >> "$LOG_FILE"
    opencode /retrospective 2>&1 >> "$LOG_FILE"
fi

echo "[$(date '+%Y-%m-%d %H:%M:%S')] Analyse terminée." >> "$LOG_FILE"
