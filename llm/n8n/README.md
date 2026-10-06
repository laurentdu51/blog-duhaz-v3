# Mail — observation de la classification LLM

Workflow **n8n read-only** : chaque mail reçu dans `INBOX` est envoyé au classifieur
(`/api/classify`) et le résultat est **journalisé dans l'exécution n8n**.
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

1. **Importer** : n8n → *Workflows* → *Import from File* →
   `mail-classify-observe.json`. Le workflow arrive **inactif** (toggle OFF).
2. **Credential IMAP** : *Credentials* → *Add Credential* → type **IMAP** :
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
3. **Rattacher la credential** au node `Mail recu (IMAP)` — après import, n8n
   affiche « credential not found » : c'est normal, le JSON n'embarque jamais
   d'identifiants. Ouvrir le node, sélectionner la credential créée à l'étape 2.
4. **Vérifier les options du node IMAP** : il ne doit exister aucune option de
   déplacement de message ; si une option *mark as read* est présente, la
   laisser **OFF** (sinon la boîte se vide visuellement sans être triée).
5. **Activer** le workflow (toggle *Active* en haut à droite).

## Ce que le workflow fait

```
Mail recu (IMAP)  →  Preparer le texte  →  Classifier  →  Journal
   INBOX, 993        filtre spam +          POST /api/classify   objet compact
                     texte <= 1500 car.
```

- **Spam ignoré** si `X-Spam-Flag: YES` ou `X-Spam-Status: ... score = 5 ou plus`
  (le node se termine sans rien envoyer — pas d'exécution ratée).
- Si le corps du mail est vide (HTML seul), le HTML est converti en texte brut.
- Le node `Classifier` réessaie **2 fois** avec 5 s d'intervalle, timeout 30 s.
- En cas d'échec, l'exécution est marquée en erreur → visible dans *Executions*.

## Où regarder

*Workflows* → sélectionner le workflow → **Executions**. Chaque exécution contient
au node `Journal` :

```json
{ "msgid", "date", "from", "subject",
  "label", "score", "confident", "threshold", "scores" }
```

`score` = similarité du meilleur label ; `scores` = le détail pour les 11 labels.
`confident: false` signifie que le mail est **trop loin de tous les prototypes**
(pas de classement sûr → repli `INBOX`).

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
- Les dossiers de destination actuels de la boîte sont les dossiers legacy
  (Banque, IKOULA, TEL_NET, Maison, Mairie, Voiture, Ecole, Job, Jacky,
  Facebook, Youtube). `Archive`, `Trash`, `Sent`, `Drafts`, `Spam` sont
  systèmes et ne sont jamais prédits ; le repli est `INBOX`.
