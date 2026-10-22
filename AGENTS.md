# Instructions projet — k8s-manifests

Monorepo de manifests Kubernetes déployés par ArgoCD (GitOps).

## Règles générales

- Réponds en français, de façon concise.
- Privilégie les outils natifs `read`, `grep`, `glob`, `edit` et `write` plutôt que `cat`, `ls` ou `grep` en shell.
- Pour travailler dans un autre dossier, utilise le paramètre `workdir` du shell au lieu de préfixer les commandes par `cd`.
- Ne modifie pas de fichiers en dehors de `/mnt/nas_share/Projets` sans demande explicite.
- Ne copie jamais de secrets (mots de passe, clés, tokens) dans une réponse ou dans les logs.

## Git

- Style de commit : `type(scope): description` (`feat`, `fix`, `chore`, `docs`, `refactor`).
- Avant tout commit touchant des manifests, valide avec `kubectl kustomize <dossier>`.
- Commit et push autorisés pour les changements explicitement demandés, après validation.
- Ne fais pas de `git push --force`, de rebase destructif ni de modification d'historique sans demande.

## Kubernetes / GitOps

- Ne jamais appliquer directement avec `kubectl apply`, `helm upgrade` ou `argocd app sync`.
  Modifie les manifests, commit, push, puis laisse ArgoCD synchroniser.
- L'accès cluster est **read-only** via le ServiceAccount `opencode` : `get`, `list`, `watch`, logs.
  Ne tente pas de créer, modifier ou supprimer des ressources du cluster.
- Pour diagnostiquer : `kubectl get`, `kubectl describe`, `kubectl logs`, `kubectl get events`,
  `kubectl get applications -n argocd`.
- Vérifie l'état ArgoCD avant de conclure qu'un déploiement est terminé.

## Structure du dépôt

- Un dossier par application, contenant généralement `kubernet/` et `argocd-application.yaml`.
- Les manifests sont assemblés avec Kustomize (`kubernet/kustomization.yaml`).
- Les secrets utilisent `stringData` dans un `Secret`, jamais un `ConfigMap`.
- Évite les tags `latest` pour les images : épingle une version ou un digest.

## Commandes utiles

- `/validate-k8s` : valide les manifests modifiés.
- `/deploy-status` : état ArgoCD et rollouts.
- `/commit` : prépare un commit conventionnel.
