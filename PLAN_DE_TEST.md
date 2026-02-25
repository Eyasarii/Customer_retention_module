# 🧪 Plan de Test Complet — Module Customer Retention
# Base de données : votre nouvelle base
# Date : 2026-02-25

---

## 🎯 OBJECTIF
Valider les 10 fonctionnalités du module en simulant des scénarios réels.

---

## ═══════════════════════════════════════════
## CAS 1 : SCORE D'UN CLIENT ACTIF (bon payeur)
## ═══════════════════════════════════════════

**Objectif :** Vérifier qu'un client fidèle obtient un score élevé (> 70)

**Étapes :**
1. Choisir un client (ex: "Groupe Durand SA")
2. Aller dans **Ventes → Commandes → Créer**
   - Client : Groupe Durand SA
   - Ajouter un produit (ex: "Pack Maintenance Annuelle" — 2500€)
   - Cliquer **Confirmer**
3. Aller dans **Facturation → Factures Clients → Créer**
   - Client : Groupe Durand SA
   - Ajouter une ligne produit
   - Date d'échéance : **dans 30 jours** (futur)
   - Cliquer **Confirmer**
   - Cliquer **Enregistrer un paiement** → Valider (facture payée ✅)
4. Aller dans la fiche du client → onglet **🌡️ Rétention Client**
5. Cliquer **🔄 Recalculer le Score**

**Résultat attendu :**
- ✅ Score > 70 (client actif + bon payeur)
- ✅ Niveau : **🟢 Ambassadeur** ou **🟡 Stable**
- ✅ "Jours depuis dernière commande" : 0
- ✅ "Factures en retard" : 0
- ✅ "Commandes (12 mois)" : 1

---

## ═══════════════════════════════════════════
## CAS 2 : SCORE D'UN CLIENT AVEC FACTURES EN RETARD
## ═══════════════════════════════════════════

**Objectif :** Vérifier que les factures impayées font baisser le score

**Étapes :**
1. Choisir un autre client (ex: "Société Bernard & Co")
2. Créer **3 factures** dans Comptabilité → Factures Clients :
   - Facture 1 : 500€, date d'échéance **il y a 1 mois** → Confirmer (NE PAS payer)
   - Facture 2 : 800€, date d'échéance **il y a 2 mois** → Confirmer (NE PAS payer)
   - Facture 3 : 300€, date d'échéance **il y a 3 mois** → Confirmer (NE PAS payer)
3. Aller dans la fiche du client → onglet **🌡️ Rétention Client**
4. Cliquer **🔄 Recalculer le Score**

**Résultat attendu :**
- ✅ Score < 30 (pénalité forte pour 3 factures impayées)
- ✅ Niveau : **🔴 Urgence Absolue** ou **🟠 À Surveiller**
- ✅ "Factures en retard" : 3
- ✅ "Montant en retard" : 1600€

---

## ═══════════════════════════════════════════
## CAS 3 : ALERTE AUTOMATIQUE — ACTIVITÉ "APPEL DE COURTOISIE"
## ═══════════════════════════════════════════

**Objectif :** Vérifier qu'une activité est créée quand le score tombe sous 40

**Prérequis :** Faire le CAS 2 d'abord

**Étapes :**
1. Commencer avec un client ayant un score **au-dessus de 40**
   - Choisir "Martin & Fils SARL"
   - Créer 1 commande de vente → Confirmer
   - Créer 1 facture → Confirmer → Payer
   - Recalculer le score → il devrait être > 50
   - **NOTER le score** (ex: 65)
2. Maintenant, faire baisser le score :
   - Créer **3 factures en retard** (dates passées de 2-3 mois)
   - NE PAS les payer
3. Recalculer le score → il devrait tomber **sous 40**

**Résultat attendu :**
- ✅ Le score est passé de >40 à <40
- ✅ Une **activité planifiée** "🔴 Alerte Rétention" apparaît dans le chatter (bas de la fiche)
- ✅ L'activité est de type **"Appel téléphonique"**
- ✅ L'activité est assignée au commercial responsable
- ✅ La date d'échéance est dans **2 jours**

---

## ═══════════════════════════════════════════
## CAS 4 : DASHBOARD KANBAN — COLONNES DE CRISE
## ═══════════════════════════════════════════

**Objectif :** Vérifier que les clients sont triés correctement dans le Kanban

**Prérequis :** Avoir fait les CAS 1, 2 et 3

**Étapes :**
1. Aller dans **🌡️ Rétention Client → Dashboard de Crise**
2. Observer les 4 colonnes du Kanban

**Résultat attendu :**
- ✅ Colonne **🔴 Urgence Absolue** : contient les clients avec score < 20
- ✅ Colonne **🟠 À Surveiller** : contient les clients avec score 20-49
- ✅ Colonne **🟡 Stable** : contient les clients avec score 50-80
- ✅ Colonne **🟢 Ambassadeur** : contient les clients avec score > 80
- ✅ Les cartes affichent : nom, score (badge coloré), tendance, factures en retard
- ✅ Les **4 colonnes sont toujours visibles** (même si vides)

---

## ═══════════════════════════════════════════
## CAS 5 : VUE LISTE AVEC INDICATEURS
## ═══════════════════════════════════════════

**Objectif :** Vérifier la vue liste et les indicateurs

**Étapes :**
1. Dans le Dashboard de Crise, cliquer sur l'icône **liste** (📋) en haut à droite
2. Observer les colonnes

**Résultat attendu :**
- ✅ Colonne "Score" avec **barre de progression** colorée
- ✅ Colonne "Niveau" avec **badges colorés** (rouge/orange/vert)
- ✅ Colonne "Tendance" avec badges (↗/↘)
- ✅ Colonnes : Dernière Cmd, Fact. en retard, Montant retard, CA Total
- ✅ Les lignes sont **colorées** : rouge (score<20), orange (20-50), vert (>80)
- ✅ Le tri par défaut est par **score croissant** (les plus critiques en haut)

---

## ═══════════════════════════════════════════
## CAS 6 : FILTRES DE RECHERCHE
## ═══════════════════════════════════════════

**Objectif :** Vérifier que les filtres fonctionnent

**Étapes :**
1. Dans le Dashboard, cliquer sur la **barre de recherche**
2. Tester chaque filtre un par un :

| Filtre à tester | Résultat attendu |
|-----------------|-----------------|
| 🔴 Urgence Absolue | N'affiche que les clients score < 20 |
| 🟠 À Surveiller | N'affiche que les clients score 20-49 |
| 🟡 Stable | N'affiche que les clients score 50-80 |
| 🟢 Ambassadeur | N'affiche que les clients score > 80 |
| ↘ En baisse | N'affiche que les clients dont le score baisse |
| ↗ En hausse | N'affiche que les clients dont le score monte |
| Créances ouvertes | N'affiche que les clients avec des factures impayées |

3. Tester **Grouper par → Niveau de Rétention**
4. Tester **Grouper par → Tendance**

**Résultat attendu :**
- ✅ Chaque filtre fonctionne et filtre correctement
- ✅ Les groupements fonctionnent dans la vue liste

---

## ═══════════════════════════════════════════
## CAS 7 : TENDANCE (HAUSSE / BAISSE)
## ═══════════════════════════════════════════

**Objectif :** Vérifier que la tendance se met à jour

**Étapes :**
1. Choisir "Entreprise Dupont SAS"
2. Créer 1 commande + 1 facture payée
3. Recalculer le score → **noter le score** (ex: 65)
4. Créer 2 factures en retard (NE PAS payer)
5. Recalculer le score → le score baisse (ex: 65 → 40)

**Résultat attendu :**
- ✅ Tendance affiche **"↘ En baisse"** (badge rouge)
- ✅ Le "Score Précédent" affiche l'ancien score (65)
- ✅ La différence est > 5 points

6. Maintenant, payer les 2 factures en retard
7. Recalculer le score → le score remonte (ex: 40 → 70)

**Résultat attendu :**
- ✅ Tendance passe à **"↗ En hausse"** (badge vert)

---

## ═══════════════════════════════════════════
## CAS 8 : CRON QUOTIDIEN — RECALCUL AUTOMATIQUE GLOBAL
## ═══════════════════════════════════════════

**Objectif :** Vérifier le recalcul automatique de tous les scores

**Étapes :**
1. Activer le **Mode Développeur** (Settings → Activer mode développeur)
2. Aller dans **Settings → Technique → Automatisation → Actions planifiées**
3. Chercher **"Rétention : Recalcul quotidien des scores"**
4. Cliquer dessus pour l'ouvrir
5. Cliquer **"Exécuter manuellement"**
6. Retourner dans **🌡️ Rétention Client → Dashboard de Crise**

**Résultat attendu :**
- ✅ Tous les clients ont un champ "Dernière Mise à Jour" actualisé
- ✅ Les scores sont recalculés pour tous les clients
- ✅ Les clients ont bougé entre les colonnes du Kanban (si leur situation a changé)

---

## ═══════════════════════════════════════════
## CAS 9 : CRON HEBDOMADAIRE — EMAIL D'ALERTE
## ═══════════════════════════════════════════

**Objectif :** Vérifier l'envoi de l'email hebdomadaire aux managers

**Prérequis :** Avoir au moins 1 client avec un score < 30 (CAS 2)

**Étapes :**
1. Aller dans **Settings → Technique → Automatisation → Actions planifiées**
2. Chercher **"Rétention : Alerte hebdomadaire par email"**
3. Cliquer dessus, puis **"Exécuter manuellement"**
4. Aller dans **Settings → Technique → Email → Messages** (ou Emails)
5. Chercher un email avec le sujet **"🚨 Alerte Rétention"**

**Résultat attendu :**
- ✅ Un email a été créé/envoyé
- ✅ Le sujet contient : "🚨 Alerte Rétention - X client(s) en danger"
- ✅ Le corps de l'email contient un **tableau HTML** avec :
  - Nom du client
  - Score (badge coloré)
  - Tendance
  - Factures en retard
  - Dernière commande
- ✅ L'email est envoyé aux **responsables des ventes**

---

## ═══════════════════════════════════════════
## CAS 10 : SCÉNARIO COMPLET "CLIENT DURAND"
## ═══════════════════════════════════════════

**Objectif :** Simuler le scénario de vie complet décrit dans les spécifications

**Personnage :** Utiliser "Garage Thomas Auto"

### LUNDI — Le client est normal
1. Créer 2 commandes de vente pour Garage Thomas Auto → Confirmer
2. Créer 1 facture payée (pour un bon historique)
3. Recalculer le score
4. **Score attendu : ~65-75** (Stable 🟡)

### MARDI — Une facture devient en retard
5. Créer 1 facture avec date d'échéance **il y a 2 mois** → Confirmer (NE PAS payer)
6. Recalculer le score
7. **Score attendu : ~50 ↘** (chute de ~15-20 points)

### MERCREDI — Situation qui empire
8. Créer **2 autres factures en retard** (dates passées) → NE PAS payer
9. Recalculer le score
10. **Score attendu : < 40** ↘
11. ✅ **Vérifier qu'une ACTIVITÉ "Appel de courtoisie" a été créée automatiquement !**
12. ✅ **Vérifier que le client est dans la colonne 🔴 ou 🟠 du Kanban**

### JEUDI — Le commercial règle le problème
13. Aller dans les factures en retard du Garage Thomas Auto
14. **Enregistrer le paiement** sur les 3 factures
15. Recalculer le score
16. **Score attendu : > 60 ↗** (le score remonte, bonne tendance)
17. ✅ **Vérifier que la tendance est "↗ En hausse"**
18. ✅ **Vérifier que le client est revenu dans la colonne 🟡 ou 🟢**

---

## ═══════════════════════════════════════════
## CAS BONUS : INTÉGRATION CRM
## ═══════════════════════════════════════════

**Objectif :** Vérifier que les opportunités CRM influencent le score

**Étapes :**
1. Choisir un client avec un score moyen (ex: "Café Simon")
2. Recalculer son score → **noter le score**
3. Créer une **opportunité CRM** :
   - CRM → Créer
   - Client : Café Simon
   - Nom : "Contrat annuel 2026"
   - Revenue attendu : 5000€
4. Recalculer le score

**Résultat attendu :**
- ✅ Le score a augmenté de **~10 points** (bonus opportunité active)
- ✅ "Opportunités actives" affiche 1

---

## 📊 TABLEAU RÉCAPITULATIF DES TESTS

| # | Cas de Test | Fonctionnalité testée | Statut |
|---|------------|----------------------|--------|
| 1 | Client actif bon payeur | Score élevé | ⬜ |
| 2 | Client avec factures en retard | Score bas + indicateurs | ⬜ |
| 3 | Alerte automatique | Activité créée si score < 40 | ⬜ |
| 4 | Dashboard Kanban | 4 colonnes + cartes colorées | ⬜ |
| 5 | Vue Liste | Barres progression + badges | ⬜ |
| 6 | Filtres de recherche | 7 filtres + 2 groupements | ⬜ |
| 7 | Tendance hausse/baisse | Indicateur ↗/↘ | ⬜ |
| 8 | Cron quotidien | Recalcul global des scores | ⬜ |
| 9 | Cron hebdomadaire | Email d'alerte aux managers | ⬜ |
| 10 | Scénario complet "Durand" | Cycle de vie client L-M-M-J | ⬜ |
| 11 | Intégration CRM | Opportunités = bonus score | ⬜ |
