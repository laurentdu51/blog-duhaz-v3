# Mail — observation de la classification LLM

Workflow **n8n read-only**, **100 % JavaScript**, déclenché **toutes les heures** :
chaque nouveau mail d'`INBOX` est envoyé au classifieur (`/api/classify`) et le
résultat est **journalisé dans l'exécution n8n**.
**Aucun mail n'est déplacé, supprimé, ou marqué lu.** C'est la phase d'observation
qui sert à valider les prototypes et le seuil avant tout mode *move*.

- Cible : `http://192.168.1.240:31434/api/classify` (NodePort `llm`, le même
  cheminement que l'API Ollama déjà utilisée par n8n).
- Test manuel avant import :
  ```bash
  curl -s -H 'Content-Type: application/json' \
    -d '{"text":"Renouvellement de mon serveur dedie, IP de la machine"}' \
    http://192.168.1.240:31434/api/classify
  ```
  Doit renvoyer `"label": "IKOULA"`.

## Import

1. **Vérifier la dépendance** : le node IMAP vient du package communautaire
   `n8n-nodes-imap` (déjà installé dans cette instance, cf. `~/.n8n/nodes`) — sans
   lui, n8n affiche « node type not found ».
2. **Importer** : n8n → *Workflows* → *Import from File* →
   `mail-classify-observe.json`. Le workflow arrive **inactif** (toggle OFF).
3. **Credential IMAP** : *Credentials* → *Add Credential* → chercher
   **« IMAP Credentials »** (le type fourni par le node communautaire, nom
   technique `imapApi`) — **ce n'est pas** le type « IMAP » du node *Email Trigger*
   de base, qui n'est pas compatible :

   | Champ | Valeur |
   |---|---|
   | Host | `192.168.1.252` |
   | Port | `993` |
   | SSL/TLS | activé |
   | User | `laurent@duhaz.fr` |
   | Password | voir ci-dessous |

   ```bash
   kubectl -n mailserver get secret mailserver-secret \
     -o jsonpath='{.data.DOVECOT_PASSWORD}' | base64 -d
   ```
4. **Rattacher la credential** au node `Mail recus (IMAP)` — après import, n8n
   affiche « credential not found » : c'est normal, le JSON n'embarque jamais
   d'identifiants. Ouvrir le node, sélectionner la credential créée à l'étape 3.
5. **Activer** le workflow (toggle *Active* en haut à droite) — un *Schedule
   Trigger* ne se déclenche que sur un workflow **publié/actif**.

## Ce que le workflow fait

```
Toutes les heures  →  Mail recus (IMAP)  →  Filtrer et preparer  →  Classifier  →  Journal
 scheduleTrigger       n8n-nodes-imap         dedoublonnage +         POST          journal
 à :00 (h)             Get Many, INBOX        spam + texte <=1500     /api/classify compact
                       fenetre 24 h
```

- **Récupération** : node communautaire **IMAP → resource Email → operation
  « Get Many » (`getEmailsList`)**, boîte `INBOX`, fenêtre `since = maintenant -
  24 h`, `limit 200` (volume réel 10-50 mails/jour). Corps + en-têtes inclus.
- **Dédoublonnage** : comme le node lit en `BODY.PEEK` (jamais `BODY[]`),
  **aucun mail n'est marqué lu** — donc le flag `\Seen` est inutilisable pour
  savoir ce qui a déjà été traité. On compare le `uid` à la dernière valeur
  enregistrée en `$getWorkflowStaticData` (persisté par n8n).
- **Spam ignoré** si `X-Spam-Flag: YES` ou `X-Spam-Status: ... score = 5 ou plus`
  (le mail est simplement ignoré, pas d'exécution ratée).
- Si le corps est vide en texte brut, le HTML est converti (styles/scripts
  supprimés). Texte tronqué à **1500 caractères**.
- Le node `Classifier` réessaie **2 fois** avec 5 s d'intervalle, timeout **120 s**
  (30 s suffisaient quand le classifieur encodait 59 prototypes à chaque
  changement ; les vecteurs sont maintenant pré-calculés, mais un mail de 1500
  caractères demande quand même ~20 s d'embedding).
- En cas d'échec, l'exécution est marquée en erreur → visible dans *Executions*,
  et comme `lastUid` n'est **écrit qu'en fin d'exécution réussie**, le cycle
  suivant retraite les mêmes mails (aucun mail perdu, doublon possible au
  journal).

## Comment la classification est calculée

Les prototypes (`llm/kubernet/prototypes/prototypes.json`) sont **pré-calculés**,
plus encodés à la volée par le bridge :

```
git (prototypes.json)
  └─► ConfigMap mail-classifier-config-<hash>   (wave -2)
        └─► Job llm-prototypes-embed             (wave -1)
              └─► /classifier/classifier.json    (PVC llm-classifier)
                    └─► bridge.py (pod llm)        (wave 0)
```

- Le Job encode les 59 prototypes avec Qwen3-Embedding-0.6B et écrit
  `classifier.json` (prototypes + vecteurs) sur le PVC `llm-classifier`, ainsi
  que `calibration.json` (rapport de calibration).
- Le bridge ne compare plus qu'**un seul** embedding (le mail) aux 59
  prototypes : la latence passe de 6,6-85 s à **1,6 s** (texte court), 10 s
  (~460 c) et 27 s (~1500 c). Le timeout n8n est à 120 s.
- **Recalibrer ne redémarre rien** : le Job réécrit `classifier.json`, le bridge
  le recharge sur son `mtime`. Le Deployment ne référence pas le ConfigMap des
  prototypes, il n'est donc jamais recréé.
- Pour forcer un recalcul : modifier `prototypes.json` (le hash du ConfigMap
  change → ArgoCD recrée le Job).

## Où regarder

*Workflows* → sélectionner le workflow → **Executions**. Chaque exécution contient
au node `Journal` :

```json
{ "uid", "msgid", "date", "from", "subject",
  "label", "score", "confident", "threshold", "scores" }
```

`score` = similarité du meilleur label ; `scores` = le détail pour les 11 labels.
`confident: false` signifie que le mail est **trop loin de tous les prototypes**
(pas de classement sûr → repli `INBOX`).

## Limites connues

- **> 200 mails en 24 h** → augmenter `limit` sur le node IMAP (la recherche
  remonte les plus anciens en premier, le plafond serait donc silencieux).
- Si n8n est arrêté **plus de 24 h**, les mails sortant de la fenêtre de
  recherche ne sont pas observés (phase d'observation seulement).
- Si le Job `llm-prototypes-embed` n'a pas encore produit de vecteurs (premier
  déploiement, ou PVC `llm-classifier` vidé), `/api/classify` répond **503**
  « classifieur non initialise » : comportement attendu, pas un bug. ArgoCD
  relance le Job dès que son manifeste change (donc au prochain changement de
  `prototypes.json` ou du script).
- Le fuseau horaire du déclenchement est celui de n8n (paramètre *Timezone* de
  l'instance ou du workflow) : le workflow tourne à **:00** de ce fuseau.

## Ce qui est à remonter (après 1 à 2 semaines)

1. Les cas où `label` ne correspond pas au dossier où tu aurais rangé le mail.
2. Les labels qui reviennent systématiquement avec un `score` faible (~0.55-0.60).
3. Un taux de `confident: false` élevé (seuil trop haut) ou, à l'inverse,
   des labels affirmés à ~0.56 sur des mails hétérogènes (seuil trop bas).

Ces retours servent à réécrire les prototypes
(`llm/kubernet/prototypes/prototypes.json`) et à ajuster `CLASSIFY_THRESHOLD`
— c'est l'objet de la phase de calibration.

### Le rapport de calibration

Le Job `llm-prototypes-embed` produit en plus `calibration.json` sur le PVC
`llm-classifier` : il mesure la **séparation inter-labels** des prototypes et
répond aux trois questions ci-dessus sans attendre les observations n8n.

| Champ | Signification |
|---|---|
| `labels.<X>.own_mean` | similarité moyenne entre les prototypes d'un même label (≈ le score qu'un vrai mail de ce label obtient) |
| `labels.<X>.margin_min` | écart minimal entre le label et les autres : petit = label ambigu |
| `labels.<X>.status` | `ok` / `weak` (marge < 0,05) / `ambiguous` (prototype plus proche d'un autre label) |
| `labels.<X>.closest_labels` | les 3 labels les plus proches, avec leur similarité moyenne |
| `ambiguous_pairs` | les 5 paires de labels qui se confondent le plus |
| `global.margin_min` / `margin_mean` | séparation globale |
| `suggested_threshold` | seuil indicatif (percentile 10 des similarités intra-label − 0,05) |

Lecture du rapport :

- `status: ambiguous` → le prototype est plus proche d'une autre famille que
  de la sienne → il faut le réécrire ou le déplacer.
- `margin_min` faible sur un label → ses prototypes se confondent avec un
  autre label → revoir les deux familles.
- `suggested_threshold` très différent de `CLASSIFY_THRESHOLD` (0,55) → le
  seuil actuel est probablement mal calé.

### Premier rapport (22/10/2026)

| Label | Prototypes | `own_mean` | `margin_min` | `status` |
|---|---|---|---|---|
| Ecole | 5 | 0,701 | +0,116 | ok |
| IKOULA | 6 | 0,653 | +0,017 | weak |
| Banque | 5 | 0,635 | −0,017 | ambiguous |
| TEL_NET | 6 | 0,632 | −0,137 | ambiguous |
| Job | 6 | 0,620 | −0,012 | ambiguous |
| Jacky | 3 | 0,567 | −0,056 | ambiguous |
| Facebook | 5 | 0,562 | −0,067 | ambiguous |
| Voiture | 6 | 0,554 | −0,118 | ambiguous |
| Youtube | 5 | 0,546 | −0,071 | ambiguous |
| Maison | 6 | 0,544 | −0,159 | ambiguous |
| Mairie | 6 | 0,528 | −0,102 | ambiguous |

Global : `margin_min` −0,159, `margin_mean` +0,040, `own_p10` 0,494,
`own_p50` 0,598, `suggested_threshold` **0,44**.

Confusions les plus fortes : IKOULA ↔ TEL_NET 0,558, Mairie ↔ Ecole 0,523,
TEL_NET ↔ Maison 0,520, Facebook ↔ Youtube 0,517, Ecole ↔ Job 0,508.

Conclusion : seule la famille **Ecole** est nettement séparée. Pour les autres,
un prototype est presque aussi proche d'une autre famille que de la sienne. Le
seuil 0,55 (au-dessus de l'`own_mean` de Maison, Youtube, Voiture, Mairie) est
donc trop haut : ces labels ne peuvent presque jamais être `confident`. Il faut
retravailler les prototypes (les rendre plus spécifiques/contrastés) avant de
baisser le seuil — descendre à 0,44 accepterait des scores inférieurs au niveau
de confusion (0,51-0,56).

Le rapport est écrit à chaque recalcul sur le PVC `llm-classifier`
(`calibration.json`). Comme ce PVC n'est pas facilement lisible, le Job imprime
aussi le rapport complet dans ses logs :

```bash
kubectl logs -n llm job/llm-prototypes-embed -c embed \
  | sed -n '/calibration.json DEBUT/,/calibration.json FIN/p' | sed '1d;$d' \
  | python3 -m json.tool
```

Pour forcer un nouveau calcul (par exemple après avoir modifié
`prototypes.json`), il suffit de committer : le ConfigMap généré change de nom,
le Job est recréé. Si seul `prototypes.json` a changé et que le Job ne se
rejoue pas, bumper `llm.duhaz.fr/run-at` dans `prototypes-embed-job.yaml`
(ArgoCD ne remplace jamais un Job dont le manifeste est identique).

## Garde-fous

- **Aucun** node Move / Copy / Delete / flag dans ce workflow : le mode *move*
  n'est activé qu'après ta revue, et nécessite la création des dossiers IMAP
  manquants (voir `llm/kubernet/prototypes/prototypes.json` pour les labels).
- Aucune écriture IMAP : `imapflow` n'émet que des commandes `BODY.PEEK` (lecture
  seule, `\Seen` jamais posé), et aucun `store` n'est utilisé.
- Les dossiers de destination actuels de la boîte sont les dossiers legacy
  (Banque, IKOULA, TEL_NET, Maison, Mairie, Voiture, Ecole, Job, Jacky,
  Facebook, Youtube). `Archive`, `Trash`, `Sent`, `Drafts`, `Spam` sont
  systèmes et ne sont jamais prédits ; le repli est `INBOX`.
