# 📋 RAPPORT TECHNIQUE — Module Customer Retention (Rétention Client)
# Odoo 17 — Projet de Fidélisation Client Proactive

---

## 📌 SOMMAIRE

1. [Introduction et Contexte](#1-introduction-et-contexte)
2. [Architecture du Projet](#2-architecture-du-projet)
3. [Environnement Technique](#3-environnement-technique)
4. [Mécanisme d'Héritage — Comment on étend Odoo](#4-mécanisme-dhéritage--comment-on-étend-odoo)
5. [Intégration avec les Modules Existants](#5-intégration-avec-les-modules-existants)
6. [Algorithme de Calcul du Score](#6-algorithme-de-calcul-du-score)
7. [Architecture des Vues (Frontend)](#7-architecture-des-vues-frontend)
8. [Automatisation — Crons et Alertes](#8-automatisation--crons-et-alertes)
9. [Problèmes Rencontrés et Solutions](#9-problèmes-rencontrés-et-solutions)
10. [Conclusion](#10-conclusion)

---

## 1. Introduction et Contexte

### 1.1 Problématique

Dans la gestion commerciale traditionnelle, les entreprises sont **passives** face au départ des clients. Elles attendent qu'un client arrête de commander pour réagir, alors qu'il est souvent trop tard.

### 1.2 Solution Proposée

Le module **Customer Retention** transforme cette approche en rendant l'entreprise **proactive** grâce à :

- Un **score de rétention en temps réel** (0 à 100) basé sur les données comportementales
- Un **Dashboard de Crise** visuel (Kanban) pour identifier les clients à risque
- Des **alertes automatiques** (emails + activités) quand un client refroidit
- Une **intégration native** avec les modules Ventes, Comptabilité et CRM

### 1.3 Approche Technique

Plutôt que de créer un module isolé, nous avons utilisé le **mécanisme d'héritage d'Odoo** (`_inherit`) pour étendre le modèle existant `res.partner` (Contacts). Notre module agit comme un "espion bienveillant" qui **lit les données** des modules Ventes, Comptabilité et CRM sans jamais les modifier.

---

## 2. Architecture du Projet

### 2.1 Structure des Fichiers

```
addons/customer_retention/
├── __init__.py                     # Point d'entrée Python du module
├── __manifest__.py                 # Métadonnées, dépendances, fichiers de données
├── models/
│   ├── __init__.py                 # Import du modèle res_partner
│   └── res_partner.py              # 549 lignes — Logique métier principale
├── views/
│   └── res_partner_views.xml       # 286 lignes — Toutes les vues (Kanban, Liste, Form, Search)
├── data/
│   ├── cron_data.xml               # 37 lignes — 2 actions planifiées (Crons)
│   └── mail_template_data.xml      # 60 lignes — Template email d'alerte
├── security/
│   └── ir.model.access.csv         # Règles d'accès
└── static/description/             # Icône du module
```

### 2.2 Statistiques du Code

| Fichier | Lignes | Langage | Rôle |
|---------|--------|---------|------|
| `res_partner.py` | 549 | Python | Modèle, logique métier, crons |
| `res_partner_views.xml` | 286 | XML | Vues Kanban, Liste, Formulaire, Recherche |
| `cron_data.xml` | 37 | XML | Actions planifiées |
| `mail_template_data.xml` | 60 | XML | Template email |
| `__manifest__.py` | 50 | Python | Métadonnées du module |
| **Total** | **~982** | | |

### 2.3 Diagramme d'Architecture

```
┌──────────────────────────────────────────────────────────────────┐
│                     ODOO 17 (Serveur Web)                        │
│                                                                  │
│  ┌─────────────────── Modules Natifs ──────────────────────┐     │
│  │                                                         │     │
│  │  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌────────┐  │     │
│  │  │  Ventes  │  │ Factura- │  │   CRM    │  │  Mail  │  │     │
│  │  │  (sale)  │  │ tion     │  │  (crm)   │  │ (mail) │  │     │
│  │  │          │  │(account) │  │          │  │        │  │     │
│  │  │sale.order│  │account.  │  │crm.lead  │  │mail.   │  │     │
│  │  │          │  │move      │  │          │  │activity│  │     │
│  │  └────┬─────┘  └────┬─────┘  └────┬─────┘  └───┬────┘  │     │
│  │       │             │             │             │       │     │
│  └───────┼─────────────┼─────────────┼─────────────┼───────┘     │
│          │   LECTURE    │   LECTURE   │   ÉCRITURE  │             │
│          ▼             ▼             ▼             ▼             │
│  ┌──────────────────────────────────────────────────────────┐    │
│  │            MODULE CUSTOMER_RETENTION                     │    │
│  │                                                          │    │
│  │  ┌──────────────────────────────────────────────────┐    │    │
│  │  │  res_partner.py  (_inherit = 'res.partner')      │    │    │
│  │  │                                                  │    │    │
│  │  │  • retention_score (Integer)                     │    │    │
│  │  │  • retention_level (Selection)                   │    │    │
│  │  │  • retention_trend (Selection)                   │    │    │
│  │  │  • _calculate_retention_score()                  │    │    │
│  │  │  • _cron_compute_all_retention_scores()          │    │    │
│  │  │  • _cron_send_retention_alerts()                 │    │    │
│  │  │  • _create_retention_activity()                  │    │    │
│  │  └──────────────────────────────────────────────────┘    │    │
│  └──────────────────────────────────────────────────────────┘    │
│                                                                  │
│  ┌──────────────────── Base de Données ─────────────────────┐    │
│  │                   PostgreSQL 15                           │    │
│  │  Table: res_partner (étendue avec nos champs)             │    │
│  │  + retention_score, retention_level, retention_trend...   │    │
│  └──────────────────────────────────────────────────────────┘    │
└──────────────────────────────────────────────────────────────────┘
```

---

## 3. Environnement Technique

### 3.1 Stack Technologique

| Composant | Technologie | Version |
|-----------|-------------|---------|
| ERP | Odoo | 17.0 |
| Langage Backend | Python | 3.10+ |
| Base de données | PostgreSQL | 15 |
| Conteneurisation | Docker + Docker Compose | Latest |
| Frontend | XML (QWeb), JavaScript (OWL) | Odoo 17 |
| Système | Windows + Docker Desktop | — |

### 3.2 Infrastructure Docker

Le projet est déployé via **Docker Compose** avec deux services :

```yaml
services:
  web:                                # Serveur Odoo
    image: odoo:17
    ports: ["8069:8069"]
    volumes:
      - ./addons:/mnt/extra-addons    # Nos modules personnalisés
      - ./config:/etc/odoo            # Configuration Odoo

  db:                                 # Base de données
    image: postgres:15
    environment:
      POSTGRES_USER: odoo
      POSTGRES_PASSWORD: odoo
```

**Pourquoi Docker ?**
- Environnement reproductible sur n'importe quelle machine
- Isolation entre le serveur Odoo et la base de données
- Facilité de déploiement (un seul `docker-compose up`)

### 3.3 Configuration Odoo (`odoo.conf`)

```ini
[options]
addons_path = /mnt/extra-addons       # Chemin vers nos modules personnalisés
data_dir = /var/lib/odoo
db_host = db                           # Nom du service Docker PostgreSQL
db_port = 5432
db_user = odoo
db_password = odoo
```

L'image Docker officielle d'Odoo ajoute **automatiquement** les chemins par défaut (`/usr/lib/python3/dist-packages/odoo/addons`), nous n'ajoutons que notre chemin personnalisé.

---

## 4. Mécanisme d'Héritage — Comment on étend Odoo

### 4.1 Le Pattern `_inherit` (Héritage par Extension)

C'est **le concept technique le plus important** de notre module. Au lieu de créer un nouveau modèle depuis zéro, nous **étendons** le modèle existant `res.partner` :

```python
class ResPartner(models.Model):
    _inherit = 'res.partner'      # ← On hérite du modèle Contact existant

    # Nos nouveaux champs sont AJOUTÉS à la table res_partner
    retention_score = fields.Integer(string="Score de Rétention", default=50)
    retention_level = fields.Selection([...])
    retention_trend = fields.Selection([...])
```

### 4.2 Que se passe-t-il en base de données ?

Quand Odoo installe notre module, il **ajoute des colonnes** à la table existante `res_partner` :

```sql
-- AVANT notre module (table res_partner standard)
| id | name            | email              | phone         |
|----|-----------------|--------------------|-----------    |
| 1  | Groupe Durand   | contact@durand.fr  | +33 1 42...   |

-- APRÈS installation de customer_retention
| id | name            | email              | retention_score | retention_level | retention_trend |
|----|-----------------|--------------------|-----------------+-----------------|-----------------|
| 1  | Groupe Durand   | contact@durand.fr  | 75              | stable          | up              |
```

### 4.3 Avantages de cette approche

| Avantage | Explication |
|----------|-------------|
| **Pas de duplication** | On ne recrée pas les données clients |
| **Compatibilité** | Tous les modules existants continuent de fonctionner |
| **Accès aux données** | On accède directement aux champs existants (name, email, etc.) |
| **Vues extensibles** | On peut ajouter des onglets aux formulaires existants |

### 4.4 Héritage de Vue (XPath)

Pour ajouter notre onglet "Rétention" au formulaire contact **sans modifier** le formulaire original :

```xml
<!-- On cible le formulaire existant de res.partner -->
<field name="inherit_id" ref="base.view_partner_form"/>
<field name="arch" type="xml">
    <!-- XPath : on insère APRÈS le dernier onglet existant -->
    <xpath expr="//page[last()]" position="after">
        <page string="🌡️ Rétention Client" name="retention">
            <!-- Nos champs de rétention ici -->
            <field name="retention_score" widget="progressbar"/>
            <field name="retention_level" widget="badge"/>
            ...
        </page>
    </xpath>
</field>
```

**Points clés :**
- `inherit_id` → référence la vue parente à étendre
- `xpath` → sélectionne l'endroit exact où insérer notre contenu
- `position="after"` → insère après l'élément ciblé

---

## 5. Intégration avec les Modules Existants

### 5.1 Vue d'ensemble des Intégrations

Notre module n'a **aucune dépendance directe via des champs relationnels**. Il utilise l'**API ORM d'Odoo** pour **lire** les données des autres modules au moment du calcul du score.

### 5.2 Intégration avec le Module Ventes (`sale`)

**Modèle utilisé :** `sale.order` (Bons de commande)

**Ce qu'on lit :**
- Date de la dernière commande confirmée
- Nombre de commandes sur les 12 derniers mois

**Comment :**
```python
# Rechercher les commandes confirmées du client, triées par date
last_order = self.env['sale.order'].sudo().search([
    ('partner_id', '=', self.id),              # Lien via partner_id
    ('state', 'in', ['sale', 'done']),          # Uniquement confirmées
], order='date_order desc', limit=1)

# Calculer les jours écoulés depuis la dernière commande
if last_order and last_order.date_order:
    days = (today - last_order.date_order.date()).days
```

**Le lien technique :** Le champ `partner_id` de `sale.order` est un `Many2one` vers `res.partner`. On l'utilise en lecture pour filtrer les commandes de chaque client.

**Impact sur le score :**
| Situation | Impact |
|-----------|--------|
| Dernière commande < 30 jours | +20 points |
| Dernière commande 30-60 jours | +10 points |
| Dernière commande 90-180 jours | -10 points |
| Dernière commande > 180 jours | -20 points |
| Aucune commande | -15 points |
| 12+ commandes/an (bonus) | +10 points |

### 5.3 Intégration avec le Module Comptabilité (`account`)

**Modèle utilisé :** `account.move` (Écritures comptables / Factures)

**Ce qu'on lit :**
- Factures en retard (`payment_state = 'not_paid'` et `invoice_date_due < today`)
- Nombre de factures payées (bon payeur)
- Chiffre d'affaires total facturé

**Comment :**
```python
# Trouver les factures en retard (impayées avec date dépassée)
overdue_invoices = self.env['account.move'].sudo().search([
    ('partner_id', '=', self.id),
    ('move_type', '=', 'out_invoice'),          # Facture client uniquement
    ('payment_state', 'in', ['not_paid', 'partial']),
    ('invoice_date_due', '<', today),            # Date d'échéance dépassée
    ('state', '=', 'posted'),                    # Facture validée
])
```

**Le lien technique :** Le champ `partner_id` de `account.move` relie la facture au client. Le champ `payment_state` indique l'état du paiement, et `invoice_date_due` la date d'échéance.

**Impact sur le score :**
| Situation | Impact |
|-----------|--------|
| 3+ factures en retard | -25 points |
| 2 factures en retard | -15 points |
| 1 facture en retard | -10 points |
| Retard > 90 jours (pénalité extra) | -5 points |
| 5+ factures payées (bon payeur) | +15 points |
| 1+ facture payée | +10 points |

### 5.4 Intégration avec le Module CRM (`crm`)

**Modèle utilisé :** `crm.lead` (Pistes / Opportunités)

**Ce qu'on lit :**
- Nombre d'opportunités actives (non gagnées)
- Nombre d'opportunités gagnées (historique)

**Comment :**
```python
# Compter les opportunités actives (non encore gagnées)
active_opps = self.env['crm.lead'].sudo().search_count([
    ('partner_id', '=', self.id),
    ('active', '=', True),
    ('stage_id.is_won', '=', False),    # Pas encore gagnée
])

# Compter les opportunités gagnées (historique de conversion)
won_opps = self.env['crm.lead'].sudo().search_count([
    ('partner_id', '=', self.id),
    ('stage_id.is_won', '=', True),     # Déjà gagnée
])
```

**Le lien technique :** `crm.lead` a un champ `partner_id` (Many2one → res.partner) et un champ `stage_id` (Many2one → crm.stage) qui possède un booléen `is_won`.

**Impact sur le score :**
| Situation | Impact |
|-----------|--------|
| Opportunité(s) active(s) | +10 points |
| 3+ opportunités gagnées | +5 points |

### 5.5 Intégration avec le Module Mail (`mail`)

**Modèle utilisé :** `mail.activity` (Activités planifiées)

**Ce qu'on fait :** On **écrit** (pas seulement lire) pour créer des activités et envoyer des emails.

```python
# Créer une activité "Appel de courtoisie" via l'API mail
self.activity_schedule(
    act_type_xmlid='mail.mail_activity_data_call',   # Type: Appel téléphonique
    date_deadline=fields.Date.today() + timedelta(days=2),
    summary='🔴 Alerte Rétention - Client X',
    note='Le score est tombé à 25/100...',
    user_id=self.user_id.id,                          # Assigné au commercial
)
```

**Pour les emails d'alerte :**
```python
# Créer et envoyer un email via mail.mail
mail = self.env['mail.mail'].sudo().create({
    'subject': '🚨 Alerte Rétention - 5 client(s) en danger',
    'email_to': manager.email,
    'body_html': body_html,        # HTML avec tableau des clients critiques
})
mail.send()
```

### 5.6 Schéma Récapitulatif des Liaisons

```
              ┌─────────────────────┐
              │     res.partner     │
              │  (NOTRE HÉRITAGE)   │
              │                     │
              │ retention_score     │
              │ retention_level     │
              │ retention_trend     │
              └──────────┬──────────┘
                         │
          ┌──────────────┼───────────────┬──────────────┐
          │              │               │              │
          ▼              ▼               ▼              ▼
   ┌─────────────┐ ┌──────────┐  ┌───────────┐  ┌──────────┐
   │ sale.order   │ │account.  │  │ crm.lead  │  │mail.     │
   │              │ │move      │  │           │  │activity  │
   │ partner_id──►│ │partner_id│  │partner_id │  │          │
   │ date_order   │ │move_type │  │stage_id   │  │          │
   │ state        │ │payment_  │  │  └is_won  │  │          │
   │              │ │  state   │  │ active    │  │          │
   │              │ │invoice_  │  │           │  │          │
   │              │ │  date_due│  │           │  │          │
   └──────────────┘ └──────────┘  └───────────┘  └──────────┘
     LECTURE (→)     LECTURE (→)   LECTURE (→)    ÉCRITURE (←)
```

---

## 6. Algorithme de Calcul du Score

### 6.1 Formule

```
Score Final = max(0, min(100,
    50 (base)
    + Composante Commandes    (+/- 30 pts max)
    + Composante Paiement     (+/- 30 pts max)
    + Composante CRM          (+/- 15 pts max)
    + Composante Revenue      (+10 pts max)
))
```

### 6.2 Tableau Complet des Règles

| # | Critère | Condition | Points | Source |
|---|---------|-----------|--------|--------|
| 1 | Base | Tout client | +50 | — |
| 2 | Commande récente | < 30 jours | +20 | sale.order |
| 3 | Commande récente | 30-60 jours | +10 | sale.order |
| 4 | Commande récente | 60-90 jours | +3 | sale.order |
| 5 | Client tiède | 90-180 jours | -10 | sale.order |
| 6 | Client froid | > 180 jours | -20 | sale.order |
| 7 | Aucune commande | Jamais commandé | -15 | sale.order |
| 8 | Acheteur mensuel | 12+ cmd/an | +10 | sale.order |
| 9 | Acheteur régulier | 6-11 cmd/an | +5 | sale.order |
| 10 | Acheteur occasionnel | 2-5 cmd/an | +2 | sale.order |
| 11 | Impayés graves | 3+ factures | -25 | account.move |
| 12 | Impayés | 2 factures | -15 | account.move |
| 13 | Impayé léger | 1 facture | -10 | account.move |
| 14 | Dette ancienne | Retard > 90j | -5 | account.move |
| 15 | Excellent payeur | 5+ factures payées | +15 | account.move |
| 16 | Bon payeur | 1-4 factures payées | +10 | account.move |
| 17 | Engagement CRM | Opportunité active | +10 | crm.lead |
| 18 | Historique CRM | 3+ opp. gagnées | +5 | crm.lead |
| 19 | Client VIP | CA > 50 000€ | +10 | account.move |
| 20 | Gros client | CA > 20 000€ | +7 | account.move |
| 21 | Client moyen | CA > 10 000€ | +5 | account.move |
| 22 | Petit client | CA > 5 000€ | +3 | account.move |

### 6.3 Classification des Niveaux

| Score | Niveau | Couleur | Signification |
|-------|--------|---------|---------------|
| 0-19 | 🔴 Urgence Absolue | Rouge | Client sur le point de partir |
| 20-49 | 🟠 À Surveiller | Orange | Client en refroidissement |
| 50-80 | 🟡 Stable | Jaune | Client normal, relation saine |
| 81-100 | 🟢 Ambassadeur | Vert | Client très fidèle |

### 6.4 Calcul de la Tendance

```python
diff = score_actuel - score_précédent

if diff > 5:    → Tendance "↗ En hausse"
elif diff < -5: → Tendance "↘ En baisse"
else:           → Tendance "→ Stable"
```

---

## 7. Architecture des Vues (Frontend)

### 7.1 Les 4 Types de Vues Implémentées

#### A. Vue Kanban — Dashboard de Crise

C'est la vue principale. Les clients sont **groupés automatiquement** par `retention_level` en 4 colonnes.

**Technique clé : `group_expand`**
```python
retention_level = fields.Selection([...],
    group_expand='_group_expand_retention_level',   # ← Force l'affichage
)

@api.model
def _group_expand_retention_level(self, levels, domain, order):
    """Assure que les 4 colonnes sont toujours visibles, même vides."""
    return [key for key, val in type(self).retention_level.selection]
```

Sans `group_expand`, une colonne vide disparaîtrait du Kanban.

**Technique clé : Badges colorés conditionnels (QWeb)**
```xml
<t t-if="record.retention_score.raw_value &lt; 20">
    <span class="badge rounded-pill text-bg-danger fw-bold">
        🔴 <field name="retention_score"/>/100
    </span>
</t>
<t t-elif="record.retention_score.raw_value &lt; 50">
    <span class="badge rounded-pill text-bg-warning fw-bold">
        🟠 <field name="retention_score"/>/100
    </span>
</t>
```

#### B. Vue Liste — Tableau avec Indicateurs

Utilise les **widgets avancés** d'Odoo 17 :
- `widget="progressbar"` → Barre de progression colorée pour le score
- `widget="badge"` → Badges colorés pour le niveau et la tendance
- `widget="monetary"` → Formatage monétaire pour les montants
- `decoration-danger/warning/success` → Coloration conditionnelle des lignes

#### C. Vue Formulaire — Onglet Rétention

Extension du formulaire `res.partner` existant via **XPath** :
- Ajout d'un onglet "🌡️ Rétention Client" après les onglets existants
- Bouton d'action "🔄 Recalculer le Score" de type `object`

#### D. Vue Recherche — Filtres Avancés

7 filtres prédéfinis + 2 groupements :
- Filtres par niveau (🔴🟠🟡🟢)
- Filtres par tendance (↗↘)
- Filtre "Créances ouvertes" (utilise le champ **stocké** `credit`)
- Groupement par niveau et par tendance

**Point technique important :** Les filtres de recherche ne peuvent utiliser que des **champs stockés** en base de données. Notre champ `overdue_invoice_count` étant un champ calculé non-stocké, nous utilisons le champ natif `credit` de `res.partner` comme alternative.

---

## 8. Automatisation — Crons et Alertes

### 8.1 Cron 1 : Recalcul Quotidien (ir.cron)

| Paramètre | Valeur |
|-----------|--------|
| Fréquence | Tous les jours |
| Modèle ciblé | res.partner |
| Méthode | `_cron_compute_all_retention_scores()` |

**Fonctionnement :**
1. Recherche tous les partenaires avec `customer_rank > 0` OU déjà scorés
2. Pour chaque partenaire : sauvegarde l'ancien score → calcule le nouveau → met à jour
3. Si le score passe **en dessous de 40** : crée automatiquement une activité "Appel de courtoisie"
4. Journalise les résultats via le module `logging`

### 8.2 Cron 2 : Email Hebdomadaire (ir.cron)

| Paramètre | Valeur |
|-----------|--------|
| Fréquence | Tous les 7 jours (lundi) |
| Modèle ciblé | res.partner |
| Méthode | `_cron_send_retention_alerts()` |

**Fonctionnement :**
1. Recherche les clients avec score < 30
2. Identifie les responsables commerciaux (groupe `sales_team.group_sale_manager`)
3. Construit un email HTML avec tableau des clients critiques
4. Envoie via `mail.mail.create()` et `.send()`

### 8.3 Activités Automatiques

Quand le score d'un client **passe en dessous de 40** (depuis un score ≥ 40) :

```
→ Vérification anti-doublon (pas 2 alertes pour le même client)
→ Création d'une activité de type "Appel téléphonique"
→ Assignation au commercial responsable du client
→ Échéance : J+2 (dans 2 jours)
→ Message : "Le score de rétention de X est tombé à Y/100"
```

---

## 9. Problèmes Rencontrés et Solutions

### 9.1 Problème 1 : Module invisible dans les Apps Odoo

**Symptôme :** Le module n'apparaissait pas dans la liste des applications.

**Cause :** Le volume Docker mappait directement le dossier du module comme racine des addons :
```yaml
# MAUVAIS — les fichiers sont directement dans /mnt/extra-addons/
- ./customer_retention:/mnt/extra-addons
```

**Solution :** Mapper un dossier parent contenant le module comme sous-dossier :
```yaml
# CORRECT — le module est un sous-dossier de /mnt/extra-addons/
- ./addons:/mnt/extra-addons
```

**Explication :** Odoo scanne le `addons_path` à la recherche de **sous-dossiers** contenant un `__manifest__.py`. Il ne vérifie pas la racine elle-même.

### 9.2 Problème 2 : Erreur `Unsearchable field` dans la vue Recherche

**Symptôme :** `ParseError: Unsearchable field 'overdue_invoice_count'`

**Cause :** Le champ `overdue_invoice_count` est un champ **calculé non-stocké** (`compute` sans `store=True`). Les domaines de filtres de recherche sont traduits en SQL — ils ne peuvent utiliser que des champs qui existent comme colonnes dans la base de données.

**Solution :** Remplacer le filtre par un champ stocké natif :
```xml
<!-- AVANT (erreur) -->
<filter domain="[('overdue_invoice_count', '>', 0)]"/>

<!-- APRÈS (corrigé) -->
<filter domain="[('credit', '>', 0)]"/>
```

Le champ `credit` est un champ stocké sur `res.partner` fourni par le module `account`, représentant le total des créances.

### 9.3 Problème 3 : Données fantômes dans le Kanban

**Symptôme :** Les cartes Kanban étaient visibles mais non-cliquables.

**Cause :** L'attribut `sample="1"` sur la vue Kanban génère des données d'aperçu fictives quand aucun enregistrement réel ne correspond aux filtres.

**Solution :** Retirer `sample="1"` et ajuster le filtre par défaut.

---

## 10. Conclusion

### 10.1 Ce que le module apporte

| Aspect | Avant | Après |
|--------|-------|-------|
| Détection risque client | Manuelle, tardive | Automatique, proactive |
| Visibilité manager | Aucune vue consolidée | Dashboard Kanban temps réel |
| Réaction aux alertes | Quand le client est déjà parti | Dès que le score baisse |
| Données exploitées | Isolées par module | Croisées (Ventes + Compta + CRM) |
| Charge de travail | Vérifier 500 fiches manuellement | Score automatique + alertes |

### 10.2 Technologies Odoo Utilisées

| Technologie | Utilisation |
|-------------|-------------|
| `_inherit` (héritage par extension) | Étendre res.partner sans le modifier |
| ORM (Object-Relational Mapping) | Accéder aux données sans SQL |
| `@api.depends` + `store=True` | Champs calculés stockés en base |
| `group_expand` | Colonnes Kanban toujours visibles |
| `ir.cron` (Actions planifiées) | Automatisation quotidienne/hebdomadaire |
| `mail.activity` | Création d'activités planifiées |
| `mail.mail` | Envoi d'emails d'alerte |
| QWeb Templates | Rendu conditionnel dans les vues Kanban |
| XPath | Extension de vues existantes |
| Widgets (`progressbar`, `badge`, `monetary`) | Affichage riche des données |

### 10.3 Perspectives d'Évolution

- **Module Événements** (`event`) : Intégrer la participation aux événements
- **Machine Learning** : Prédiction du risque de départ par apprentissage
- **Graphiques** : Ajouter une vue Graph avec l'évolution du score dans le temps
- **Segments clients** : Regroupement automatique par profil comportemental
- **API REST** : Exposer les scores pour des applications tierces
