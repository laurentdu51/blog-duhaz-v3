# Instructions — agent-tim (OpenCode)

Déploiement de l'agent OpenCode en Kubernetes.

## Faits importants

- Application ArgoCD : `agent-tim`, namespace `agent-tim`, chemin `agent-tim/kubernet`.
- Image : `vinnyahh/opencode-box` (OpenCode V2). L'UI web est protégée par HTTP Basic :
  utilisateur `opencode`, mot de passe dans le Secret `opencode-auth` (clé `password`,
  injecté via `OPENCODE_PASSWORD`).
- L'UI web écoute sur le port 3000 (NodePort 30310).
- Le pod utilise le ServiceAccount `opencode`, avec un ClusterRole **read-only**
  (`opencode-readonly`). Le kubeconfig in-cluster est généré par l'init container
  `init-kubeconfig`.
- Les MCP locaux (`filesystem`, `memory`, `sqlite`) ont été retirés : les outils natifs
  d'OpenCode couvrent ces besoins. Seuls `context7` et `gh_grep` (distants) sont conservés.
- Les modèles servis dans le namespace `llm` sont déclarés comme providers OpenAI-compatibles
  dans `opencode-configmap.yaml` : `llm/qwen2.5-1.5b-instruct` (Service ClusterIP
  `llm-openai:8080`) et `llm-coder/qwen2.5-coder-1.5b-instruct` (Service `llm-coder:8080`),
  tous deux en `tools: false` (llama-server n'est pas lancé avec `--jinja`).
- Le ConfigMap `opencode-config` n'est pas monté : `init-dirs` le copie dans `/config`.
  Toute modification de la config impose de bumper `agent-tim.duhaz.fr/config-rev`.
- Le PVC `opencode-data` contient les données OpenCode ; le PVC `nas-projets` monte le NAS.

## Règles spécifiques

- Ne jamais modifier le mot de passe en clair dans une réponse ; passe par le Secret.
- Ne pas réintroduire de MCP local sans justification (coût au démarrage, outils en doublon).
- Après modification d'un manifest, valider avec `kubectl kustomize agent-tim/kubernet`.
- Ne pas passer l'image en `latest` + `Always` sans demande : cela a déjà provoqué une
  mise à jour surprise vers OpenCode V2.
