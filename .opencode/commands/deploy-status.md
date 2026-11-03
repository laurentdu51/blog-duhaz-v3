---
description: État ArgoCD et rollouts Kubernetes
agent: build
---

Fais un point de déploiement pour $ARGUMENTS (ou pour toutes les applications si vide).

- Affiche les applications ArgoCD : `kubectl get applications -n argocd`.
- Pour l'application concernée : statut de sync, santé, révision et derniers événements.
- Affiche les pods et deployments du namespace concerné.
- Signale les pods non `Ready`, `CrashLoopBackOff`, `ImagePullBackOff`, les rollouts bloqués
  et les applications `OutOfSync`.

Accès read-only uniquement : ne modifie rien et ne lance aucun sync.
