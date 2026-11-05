# 🧠 Context Global du Projet Blog duhaz v3

## 📝 Objectif
Implémenter la capacité pour une IA de publier des articles sur le blog, incluant l'upload d'images.

## 📚 Architecture & Modèles
- **Blog**: Modèle principal (b_titre, b_contenu, b_description, b_right, b_publier, b_publdate, b_cat).
- **Core**: Gère les pages statiques (`Page`), les données dynamiques (`Data`), et le stockage de fichiers (`Fichier`).
- **Stockage**: Utilise `core/storage/backends.py` (`UploadStorage`) pour le stockage local dans `MEDIA_ROOT/uploads/`, avec des validations (extensions autorisées, max 25MB).
- **Visibilité**: Filtrée par `b_publier=True` dans les vues publiques.

## ⚙️ Infrastructure de Déploiement
- **Plateforme** : Kubernetes, géré par ArgoCD.
- **Manifests** : `k8s-manifests/blog-duhaz/kubernet/` (contient `deployment.yaml`, `service.yaml`, etc.).
- **Déploiement** : L'image est référencée dans `deployment.yaml` (actuellement `192.168.1.250:5000/blog-duhaz:latest`).
- **ArgoCD Config** : Surveille le dépôt Git `ssh://root@192.168.1.240:32222/repos/k8s-manifests/blog-duhaz/ci/` (branche `main`).
- **Déclenchement** : **Nécessite un commit/push** dans le dossier `ci/` après avoir mis à jour le tag de l'image dans `deployment.yaml`.

## 🎯 Implémentation Terminée
1. **Endpoint d'Upload** : Créer une vue POST pour accepter le `multipart/form-data` et utiliser `UploadStorage` pour sauvegarder le fichier dans `MEDIA_ROOT`.
2. **Endpoint de Publication** : Créer une vue POST (sécurisée/authentifiée) pour créer l'article (`Blog.objects.create(b_publier=False, b_description_img=...)`).
3. **Routes** : Mettre à jour `blog/urls.py` (`/api/create_article/`).
4. **Sécurité** : Implémenter token/staff check, CSRF (`@csrf_exempt`), JSON support, JWT Bearer.
5. **Endpoints CRUD** : Ajouter `/api/articles/`, `/api/article/<int:pk>/`, `/api/article/<int:pk>/update/` (token/staff).
6. **Catégories** : Ajouter `GET /api/categories/` et filtre `GET /api/articles/?cat=<slug>`.
7. **Champ b_right** : Gérer le « Contenu à droite » (menu) dans create/get/update.

## 🔐 Authentification & Sécurité (à jour)
- JWT Bearer via `jwt.decode` + `settings.SECRET_KEY`.
- Staff user lookup via `get_user_model().objects.get(pk=..., is_staff=True)`.
- `@csrf_exempt` sur `blog_create_article` **et** `blog_update_article`.
- Support JSON (`application/json`) et form-urlencoded.
- `b_description_img` default = `''` (NOT NULL).
- `b_right` default = `''` (NOT NULL).

## ⚠️ Points en attente de décision
1. **Tag d'image** : Quel est le nouveau tag généré par le pipeline CI ? (Nécessaire pour éditer `deployment.yaml`).
2. **Workflow d'upload** : L'IA fournit-elle un fichier binaire (multipart) ou une URL externe pour les images ?
3. **Injection** : L'IA construit-elle les balises HTML (`<img src>`) ou le backend ?

## 📌 État actuel
- Derniers commits : `6c83315`, `02149ba`, `fb1c5f9`, `b60ba1a`, `f752c1b`, etc.
- Push effectué vers `origin/main`.
- Dernière action : test API → **201 Created**.
- Derniers tests : token régénéré (expiré avant) → **200 OK** ; `GET /api/articles/` allégé (id, titre, publier) ; `GET /api/categories/` ; filtre `?cat=<slug>`.
