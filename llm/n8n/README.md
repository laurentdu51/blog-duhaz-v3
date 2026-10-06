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
- Le node `Classifier` réessaie **2 fois** avec 5 s d'intervalle, timeout 30 s.
- En cas d'échec, l'exécution est marquée en erreur → visible dans *Executions*,
  et comme `lastUid` n'est **écrit qu'en fin d'exécution réussie**, le cycle
  suivant retraite les mêmes mails (aucun mail perdu, doublon possible au
  journal).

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
- Le fuseau horaire du déclenchement est celui de n8n (paramètre *Timezone* de
  l'instance ou du workflow) : le workflow tourne à **:00** de ce fuseau.

## Ce qui est à remonter (après 1 à 2 semaines)

1. Les cas où `label` ne correspond pas au dossier où tu aurais rangé le mail.
2. Les labels qui reviennent systématiquement avec un `score` faible (~0.55-0.60).
3. Un taux de `confident: false` élevé (seuil trop haut) ou, à l'inverse,
   des labels affirmés à ~0.56 sur des mails hétérogènes (seuil trop bas).

Ces retours servent à réécrire les prototypes (`mail-classifier-configmap.yaml`)
et à ajuster `CLASSIFY_THRESHOLD` — c'est l'objet de la phase de calibration.

## Garde-fous

- **Aucun** node Move / Copy / Delete / flag dans ce workflow : le mode *move*
  n'est activé qu'après ta revue, et nécessite la création des dossiers IMAP
  manquants (voir `llm/kubernet/mail-classifier-configmap.yaml` pour les labels).
- Aucune écriture IMAP : `imapflow` n'émet que des commandes `BODY.PEEK` (lecture
  seule, `\Seen` jamais posé), et aucun `store` n'est utilisé.
- Les dossiers de destination actuels de la boîte sont les dossiers legacy
  (Banque, IKOULA, TEL_NET, Maison, Mairie, Voiture, Ecole, Job, Jacky,
  Facebook, Youtube). `Archive`, `Trash`, `Sent`, `Drafts`, `Spam` sont
  systèmes et ne sont jamais prédits ; le repli est `INBOX`.
