---
description: Prépare un commit conventionnel des changements validés
agent: build
---

Prépare un commit pour les changements en cours.

1. Affiche `git status --short` et `git diff`.
2. Vérifie que `kubectl kustomize` passe sur les dossiers Kubernetes modifiés.
3. Propose un message `type(scope): description` en français, court et explicite.
4. Ajoute uniquement les fichiers pertinents et crée le commit.
5. Ne pousse pas sans confirmation explicite.

Contexte éventuel : $ARGUMENTS
