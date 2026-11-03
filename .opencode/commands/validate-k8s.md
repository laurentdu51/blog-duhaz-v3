---
description: Valide les manifests Kubernetes modifiés
agent: build
---

Valide les changements Kubernetes en cours dans ce dépôt.

1. Liste les fichiers modifiés avec `git status --short`.
2. Pour chaque dossier contenant un `kustomization.yaml` modifié, exécute
   `kubectl kustomize <dossier>` et rapporte les erreurs.
3. Vérifie `git diff --check`.
4. Ne corrige rien sans demande : résume les problèmes et propose les corrections.

Cible éventuelle : $ARGUMENTS
