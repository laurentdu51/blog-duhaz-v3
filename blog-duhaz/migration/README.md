# Migration DB du blog : MariaDB → PostgreSQL (Supabase)

Transfert de la base `duhaz_blog` depuis le MariaDB `192.168.1.247:3306`
vers le PostgreSQL Supabase `postgres.supabase.svc.cluster.local:5432`
(même pattern que defiscoquins).

## Prérequis

- L'image `192.168.1.250:5000/blog-duhaz:latest` reconstruite avec le
  backend PostgreSQL (repo `blog-duhaz-v3` : `settings.py` + `psycopg2-binary`).
- Accès kubectl au cluster.

## 1. Créer la base + le rôle

```bash
kubectl apply -k blog-duhaz/migration/01-db-create.yaml
kubectl wait --for=condition=complete job/blog-mig-create-db -n blog-duhaz --timeout=120s
kubectl logs job/blog-mig-create-db -n blog-duhaz
```

Crée (idempotent) le rôle `duhaz_blog` et la base `duhaz_blog` OWNER `duhaz_blog`.

## 2. Transférer les données (pgloader)

```bash
kubectl apply -f blog-duhaz/migration/02-pgloader.yaml
kubectl wait --for=condition=complete job/blog-mig-pgloader -n blog-duhaz --timeout=900s
kubectl logs job/blog-mig-pgloader -n blog-duhaz
```

pgloader recrée les tables (`include drop`), charge schéma + données, reset les
séquences. `django_session` est exclu (sessions obsolètes). `django_migrations`
est importé → le `migrate` du deployment sera un no-op.

## 3. Vérifier

```bash
# Comptages côté Postgres
kubectl run blog-mig-check -n blog-duhaz --rm -it --restart=Never \
  --image=postgres:16-alpine --env="PGPASSWORD=<PG_PASSWORD>" -- \
  psql -h postgres.supabase.svc.cluster.local -U duhaz_blog -d duhaz_blog -c \
  "SELECT (SELECT count(*) FROM blog_blog) blogs, (SELECT count(*) FROM blog_cat_blog) cats, (SELECT count(*) FROM core_page) pages;"
```

Comparer avec le MariaDB :
`mysql --ssl=0 -h 192.168.1.247 -u root -pv8XZUUHL2t duhaz_blog -e "SELECT count(*) FROM blog_blog;"`

## 4. Basculer la config (ArgoCD)

Modifier `blog-duhaz/kubernet/configmap.yaml` (DB_ENGINE/NAME/USER/HOST/PORT)
et `blog-duhaz/kubernet/secret.yaml` (DB_PASSWORD), puis push main → ArgoCD sync.

## Rollback

MariaDB reste intact. Revert du commit config pour revenir à l'ancien moteur
(`django_migrations` importé → retour immédiat).

## Notes

- pgloader : image `fridus/pgloader:v3.6.10` (multi-arch amd64/arm64).
- `?sslmode=disable` côté MySQL : le serveur MariaDB n'a pas le SSL activé.
- Mots de passe injectés depuis le Secret `blog-migration-secret` (env vars
  `MYSQL_PWD`, `PGPASSWORD`, `SUPABASE_ADMIN_PASSWORD`) — jamais en clair dans
  le repo.
