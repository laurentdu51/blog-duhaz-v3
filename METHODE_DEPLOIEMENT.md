# Méthode de déploiement d'une application sur le cluster

## Structure des manifests

```
k8s-manifests/<app>/
└── kubernet/
    ├── namespace.yaml       # Namespace dédié
    ├── configmap.yaml       # Variables d'environnement non-sensibles
    ├── secret.yaml          # Variables sensibles (DB_PASSWORD, SECRET_KEY...)
    ├── pvc.yaml             # Stockage persistant (optionnel)
    ├── deployment.yaml      # Déploiement (image, resources, probes)
    ├── service.yaml         # Service ClusterIP (expose le app en interne)
    ├── ingress.yaml         # Ingress Traefik (hostname → service)
    ├── redis.yaml           # Cache Redis (optionnel, si app requiert)
    └── kustomization.yaml   # Assemble tout
```

## Workflow de déploiement

### 1. ConfigMap (`configmap.yaml`)

Variables non-sensibles lues par l'application via `os.getenv()` :

```yaml
apiVersion: v1
data:
  ALLOWED_HOSTS: www.exemple.fr,localhost,127.0.0.1
  CSRF_TRUSTED_ORIGINS: https://www.exemple.fr
  DB_ENGINE: mysql                  # mysql | sqlite3
  DB_NAME: nom_de_la_base
  DB_USER: root
  DB_HOST: "192.168.1.X"           # IP du serveur MySQL
  DB_PORT: "3306"
  DEBUG: "False"                    # True en dev, False en prod
  SECURE_SSL_REDIRECT: "False"      # True si TLS en amont
  REDIS_HOST: redis.<namespace>.svc.cluster.local
  REDIS_PORT: "6379"
kind: ConfigMap
metadata:
  name: <app>-config
```

### 2. Secret (`secret.yaml`)

Valeurs sensibles (toujours en base64) :

```bash
echo -n "valeur" | base64
```

```yaml
apiVersion: v1
data:
  SECRET_KEY: <base64>              # Django SECRET_KEY
  DB_PASSWORD: <base64>             # Mot de passe MySQL
kind: Secret
metadata:
  name: <app>-secret
type: Opaque
```

> **Ne jamais commiter de valeurs en clair** - utiliser des fichiers `.env` locaux et les encoder en base64 avant de commit.

### 3. PVC (`pvc.yaml` - optionnel)

Pour les médias/uploads :

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: <app>-media
spec:
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 1Gi
  storageClassName: nfs
```

### 4. Deployment (`deployment.yaml`)

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: <app>
  namespace: <app>
spec:
  replicas: 1
  selector:
    matchLabels:
      app: <app>
  template:
    metadata:
      labels:
        app: <app>
    spec:
      containers:
        - name: django        # ou nginx selon le projet
          image: 127.0.0.1:30500/<app>:latest
          imagePullPolicy: Always
          command: ["./entrypoint.sh"]  # Django: gunicorn + migrate
          envFrom:
            - configMapRef:
                name: <app>-config
            - secretRef:
                name: <app>-secret
          ports:
            - containerPort: 8000   # Django | 80 pour nginx
          resources:
            requests:
              cpu: 100m
              memory: 200Mi
            limits:
              cpu: 500m
              memory: 1Gi
          volumeMounts:
            - name: media
              mountPath: /opt/blog/media  # si besoin
      volumes:
        - name: media
          persistentVolumeClaim:
            claimName: <app>-media
```

### 5. Service (`service.yaml`)

```yaml
apiVersion: v1
kind: Service
metadata:
  name: <app>
  namespace: <app>
spec:
  selector:
    app: <app>
  ports:
    - protocol: TCP
      port: 80
      targetPort: 8000        # 8000 Django, 80 nginx
  type: ClusterIP
```

### 6. Ingress Traefik (`ingress.yaml`)

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: <app>
  namespace: <app>
  annotations:
    traefik.ingress.kubernetes.io/router.entrypoints: web
spec:
  ingressClassName: traefik
  rules:
    - host: www.exemple.fr
      http:
        paths:
          - pathType: Prefix
            path: /
            backend:
              service:
                name: <app>
                port:
                  number: 80
```

### 7. Redis (`redis.yaml` - optionnel)

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: redis
  namespace: <app>
spec:
  replicas: 1
  selector:
    matchLabels:
      app: redis
  template:
    metadata:
      labels:
        app: redis
    spec:
      containers:
        - name: redis
          image: redis:7-alpine
          ports:
            - containerPort: 6379
---
apiVersion: v1
kind: Service
metadata:
  name: redis
  namespace: <app>
spec:
  selector:
    app: redis
  ports:
    - protocol: TCP
      port: 6379
      targetPort: 6379
```

### 8. Kustomization (`kustomization.yaml`)

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
namespace: <app>

resources:
  - namespace.yaml
  - configmap.yaml
  - secret.yaml
  - pvc.yaml              # optionnel
  - deployment.yaml
  - service.yaml
  - ingress.yaml
  - redis.yaml            # optionnel
```

---

## Build & push de l'image

### Avec Docker (local)

```bash
docker build -t 127.0.0.1:30500/<app>:latest /chemin/vers/sources
docker push 127.0.0.1:30500/<app>:latest
```

### Avec kaniko (dans le cluster)

```bash
kubectl -n registry run kaniko-build-<app> --restart=Never --image=gcr.io/kaniko-project/executor:latest \
  --overrides='
{
  "spec": {
    "initContainers": [{
      "name": "prepare-context",
      "image": "alpine/git",
      "command": ["git", "clone", "ssh://git@192.168.1.240:32222/repos/<app>.git", "/workspace"],
      "volumeMounts": [{"name": "workspace", "mountPath": "/workspace"}]
    }],
    "containers": [{
      "name": "kaniko",
      "image": "gcr.io/kaniko-project/executor:latest",
      "args": [
        "--context=/workspace",
        "--dockerfile=/workspace/Dockerfile",
        "--destination=192.168.1.250:5000/<app>:latest",
        "--insecure"
      ],
      "volumeMounts": [{"name": "workspace", "mountPath": "/workspace"}]
    }],
    "volumes": [{"name": "workspace", "emptyDir": {}}]
  }
}'
```

> Le registry est aussi accessible via `127.0.0.1:30500` (via le mirror Talos) et `192.168.1.250:5000` (LoadBalancer).

---

## ArgoCD

### Créer l'Application

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: <app>
  namespace: argocd
spec:
  destination:
    namespace: <app>
    server: https://kubernetes.default.svc
  project: default
  source:
    path: <app>/kubernet
    repoURL: ssh://root@192.168.1.240:32222/repos/k8s-manifests
    targetRevision: main
  syncPolicy:
    automated:
      prune: true
      selfHeal: true
    retry:
      backoff:
        duration: 5s
        factor: 2
        maxDuration: 3m
      limit: 5
    syncOptions:
      - CreateNamespace=true
```

Appliquer :

```bash
kubectl apply -f <app>-argocd.yaml
```

### Forcer une sync

```bash
kubectl patch application <app> -n argocd --type merge \
  -p '{"operation":{"initiatedBy":{"username":"admin"},"sync":{"revision":"main","syncStrategy":{"apply":{}}}}}'
```

---

## HAProxy Ingress (dans le cluster)

HAProxy dans le cluster (`haproxy` namespace) remplace progressivement Caddy pour les sites K8s.
Il est déployé via ArgoCD (`haproxy/kubernet/`) avec cert-manager pour la terminaison TLS.

### Architecture

```
Client → DNS site K8s → 192.168.1.253 (HAProxy LB)
         ↓
       HAProxy (TLS cert-manager, redirection HTTP→HTTPS)
         ↓
       Si domaine connu → Traefik (192.168.1.250:80) → Ingress → Service → Pod
       Si domaine inconnu → Caddy (87.91.198.92:443, fallback)
```

### Rôle

- **Terminaison TLS** : cert-manager (Let's Encrypt) dans le cluster
- **Redirection HTTP→HTTPS** : HAProxy port 80 → 301
- **Proxy** : Route par SNI vers Traefik (sites K8s) ou Caddy (fallback)

### Ajouter un site dans HAProxy

1. Ajouter une ACL + `use_backend` dans `haproxy.cfg` :
   ```
   acl is_nouveau-site hdr(Host) -i nouveau-site.duhaz.fr
   use_backend traefik if is_nouveau-site
   ```
2. Ajouter un `Certificate` dans `certificates.yaml` si besoin
3. Ajouter le volume TLS secret dans `haproxy-deployment.yaml`
4. Commit & push → ArgoCD sync automatiquement

### Renouvellement des certificats

Le sidecar `cert-watch` (dans le pod HAProxy) :
- Scrute les dossiers `/etc/tls/*/` toutes les 5 minutes
- Concatène `tls.crt` + `tls.key` en PEM quand un secret change
- Envoie `SIGHUP` à HAProxy pour un reload graceful

Pour les changements de config (routes) : ArgoCD met à jour la ConfigMap, Kustomize change le hash → rolling update du Deployment.

### Migration depuis Caddy

1. Changer le DNS du site vers `192.168.1.253`
2. L'admin HAProxy par défaut forwarde vers Caddy (fallback)
3. Ajouter une ACL explicite dans `haproxy.cfg` pour basculer vers Traefik
4. Supprimer la route correspondante dans la config Caddy sur duhazland

---

## Reverse proxy externe (Caddy - sites non K8s)

Un serveur Caddy sur `87.91.198.92` (duhazland) gère les sites NON gérés par le cluster K8s.

### Sites encore sur Caddy

Tant que le DNS pointe encore vers `87.91.198.92` :
- Sites non-K8s (n8n.duhaz.fr, ia.duhaz.fr, etc.)
- Fallback pour les sites K8s pas encore migrés

---

## Checklist de validation

- [ ] Image buildée et push dans le registry
- [ ] ConfigMap avec les bonnes valeurs (pas de `placeholder=true`)
- [ ] Secret avec les bons base64
- [ ] PVC créée (si besoin)
- [ ] ArgoCD App créée et sync
- [ ] Pod `Running 1/1`
- [ ] Ingress créé (vérifier `kubectl get ingress -n <app>`)
- [ ] DNS pointe vers `192.168.1.249` (Traefik, interne) **ou** `87.91.198.92` (Caddy, externe) **ou** `192.168.1.253` (HAProxy)
- [ ] HTTP 200 sur le domaine (`curl -I https://<domaine>`)
- [ ] `DEBUG=False` et `SECURE_SSL_REDIRECT=True` en prod
