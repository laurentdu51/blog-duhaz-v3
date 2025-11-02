#!/bin/bash
# Script de démarrage rapide du serveur Django

# Couleurs
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

echo -e "${GREEN}🚀 Démarrage du Blog Duhaz${NC}"

# Vérifier l'environnement virtuel
if [ ! -d "venv" ]; then
    echo -e "${YELLOW}⚠️  Environnement virtuel non trouvé${NC}"
    echo "Exécutez d'abord : ./install.sh"
    exit 1
fi

# Activer l'environnement virtuel
source venv/bin/activate

# Vérifier le fichier .env
if [ ! -f ".env" ]; then
    echo -e "${YELLOW}⚠️  Fichier .env manquant${NC}"
    echo "Copiez .env.example vers .env et configurez-le"
    exit 1
fi

# Démarrer le serveur
echo -e "${GREEN}✅ Démarrage du serveur sur http://127.0.0.1:8000${NC}"
echo -e "${YELLOW}Blog disponible sur : http://127.0.0.1:8000/blog/${NC}"
echo ""
python manage.py runserver
