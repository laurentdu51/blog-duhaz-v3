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

## Reverse proxy externe (Caddy)

Un serveur Caddy sur `87.91.198.92` (duhazland) fait office de proxy inverse pour les domaines pointant vers des IP publiques.

### Architecture

```
Client → tools.duhaz.fr (DNS → 87.91.198.92)
         ↓
       Caddy (TLS termination, redirection HTTP→HTTPS)
         ↓
       Port forward → 192.168.1.249:80 (Traefik Ingress)
         ↓
       Ingress → Service ClusterIP → Pod
```

### Rôle

- **Terminaison TLS** : Caddy gère les certificats Let's Encrypt automatiquement
- **Redirection HTTP→HTTPS** : Caddy redirige le port 80 vers 443
- **Proxy** : Forwarde les requêtes vers Traefik du cluster Kube en HTTP

### Configuration Caddy (exemple)

```
tools.duhaz.fr {
    reverse_proxy 192.168.1.249:80
}
```

> **Note** : Caddy ne fait pas partie du cluster Kube. Il est hébergé sur une machine externe (duhazland). Le DNS des domaines doit pointer vers `87.91.198.92`, pas vers l'IP du cluster.

### Checklist DNS

- [ ] Domaine → `87.91.198.92` (Caddy externe)
- [ ] Caddy reverse_proxy → `192.168.1.249:80` (Traefik)
- [ ] Vérifier avec `curl https://<domaine>`

---

## Checklist de validation

- [ ] Image buildée et push dans le registry
- [ ] ConfigMap avec les bonnes valeurs (pas de `placeholder=true`)
- [ ] Secret avec les bons base64
- [ ] PVC créée (si besoin)
- [ ] ArgoCD App créée et sync
- [ ] Pod `Running 1/1`
- [ ] Ingress créé (vérifier `kubectl get ingress -n <app>`)
- [ ] DNS pointe vers `192.168.1.249` (Traefik, interne) **ou** `87.91.198.92` (Caddy, externe)
- [ ] HTTP 200 sur le domaine (`curl -I https://<domaine>`)
- [ ] `DEBUG=False` et `SECURE_SSL_REDIRECT=True` en prod
