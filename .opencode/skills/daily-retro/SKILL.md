---
name: daily-retro
description: >
  Analyse les sessions de codage du jour (commits, fichiers modifiés, décisions)
  et stocke les apprentissages dans le knowledge graph. Rattrape aussi
  l'historique complet des commits passés.
license: MIT
compatibility: opencode
metadata:
  audience: developer
  workflow: retrospective
---

## Objectif

Analyser les sessions de codage opencode pour en tirer des apprentissages : erreurs
évitées, patterns découverts, décisions architecturales, bugs rencontrés et résolus.

## Fonctionnement

Le skill distingue deux modes :

1. **Analyse quotidienne** (par défaut) : examine les commits et fichiers du jour
2. **Rattrapage historique** (`--all`) : parcourt tous les jours avec commits depuis
   le début du repo

Pour chaque jour analysé, le skill doit :

1. Consulter le knowledge graph existant (entité `daily-retro` de type `retrospective`)
   pour savoir quels jours ont déjà été analysés.
2. Si le jour est déjà dans le KG et qu'on n'est pas en mode `--all`, ignorer.
3. Analyser les données de la journée via git :
   - `git log --all --format="%H %s" --since=<date> --until=<date>`
   - `git diff --stat <prev-commit> HEAD` pour voir les fichiers modifiés
   - Analyser les messages de commit et les fichiers pour détecter le thème
     (bugfix, feature, infra, refactor, SEO, CI/CD, docs, etc.)
4. Extraire et structurer :
   - **Commits** : liste des messages
   - **Thème principal** : catégorie dominante
   - **Décisions** : choix techniques faits
   - **Erreurs corrigées** : bugs résolus
   - **Apprentissages** : leçons à retenir
   - **Fichiers clés** : fichiers les plus modifiés
5. Stocker dans le knowledge graph :
   - Créer une entité `session-YYYY-MM-DD` de type `coding-session`
   - Ajouter les observations structurées
   - Créer une relation `belongs_to` entre `session-YYYY-MM-DD` et `daily-retro`
6. Rendre un résumé en français dans le chat.

## Format de sortie (résumé dans le chat)

Pour chaque jour analysé, produire un bloc comme :

```
## 📅 Session du YYYY-MM-DD

### Commits (N)
- ...

### Thème principal
- ...

### Décisions
- ...

### Erreurs corrigées
- ...

### Apprentissages
- ...

### Fichiers clés
- ...
```

## Règles importantes

- NE PAS ré-analyser un jour déjà présent dans le KG (sauf si `--all` est passé)
- Le skill doit être idempotent
- Toujours vérifier le KG avant d'écrire
- Les entités dans le KG ont le format `session-YYYY-MM-DD`
- Toujours lire le KG au début pour connaître l'état existant
