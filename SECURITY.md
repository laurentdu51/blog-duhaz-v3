# Sécurité des secrets

Les secrets ne sont plus versionnés dans ce dépôt. Les manifestes `Secret`
précédemment commités ont été supprimés et leurs valeurs purgées de l'historique Git.

Les secrets déjà présents dans le cluster sont conservés : le `prune` automatique
a été désactivé sur les applications ArgoCD concernées.

## Actions requises

1. **Révoquer et régénérer toutes les valeurs précédemment commitées** (clés API,
   mots de passe, tokens, clés JWT, clés DKIM, etc.) : elles doivent être considérées
   comme compromises.
2. Créer ou mettre à jour les `Secret` directement dans le cluster, hors Git, puis
   mettre à jour les applications avec les nouvelles valeurs.
3. Ne jamais recommiter de secret. Pour une solution GitOps, mettre en place
   External Secrets Operator ou Sealed Secrets, puis réactiver `prune: true`.
