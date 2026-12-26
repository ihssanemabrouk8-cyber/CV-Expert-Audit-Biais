# CV Expert : système expert de tri de CV avec audit de biais (tableau de bord v2)

Mini-projet « Fondements de l'IA ». Système symbolique à base de règles SI ... ALORS ...,
deux modes d'inférence (chaînage avant et arrière), explications complètes et audit d'équité
(règle des 80 %, test contrefactuel). Toutes les données sont **fictives**.

## Lancer l'application (aucune installation)
```bash
python app.py
```
Un serveur local démarre (127.0.0.1 uniquement) et le navigateur s'ouvre sur http://127.0.0.1:8765/.
Pour arrêter : `Ctrl+C` dans le terminal. Seule la bibliothèque standard de Python est utilisée.

## Expériences du rapport et tests (nécessitent pandas et matplotlib)
```bash
python -m pip install -r requirements.txt
python main.py            # expériences -> dossier resultats/ (CSV, PNG, JSON)
python -m pytest -q       # 23 tests (moteur, audit, API, serveur)
```

## Nouveautés de la v2 (tableau de bord)
- **Thème clair / sombre** (mémorisé, suit le réglage du système par défaut).
- **Verdict d'audit** en tête de page : conforme ou discrimination détectée, avec un indice d'équité sur 100.
- **KPI avec écart** (points de refus vs système équitable), **donuts** de répartition, **jauges du ratio d'impact** avec zones 0,8 – 1,25.
- **Infobulles** sur les graphiques, **historique** des 6 dernières évaluations (rejouables), **copie du résumé**, **rapport imprimable / PDF**.
- **Base de règles** : synthèse par catégorie cliquable, colonnes triables.
- **Serveur** : en-têtes de sécurité (CSP, X-Frame-Options…), cache LRU des audits, route `/api/sante`, indicateur d'état en haut de page.
- **Accessibilité** : lien d'évitement, rôles ARIA des onglets, focus visible, respect de `prefers-reduced-motion`.

## Les 6 pages
1. **Accueil** : présentation de l'application, aperçu en direct (système équitable contre 3 biais), chiffres clés, fonctionnalités et schéma de fonctionnement.
2. **Évaluer un candidat** : formulaire + 5 profils prêts à l'emploi ; décision en direct, comparaison avec le système
   équitable, arbre de preuve (chaînage arrière), règles déclenchées (chaînage avant), « pourquoi pas mieux ? ».
3. **Audit de biais** : graphiques (taux par groupe, ratio d'impact), répartition, lecture automatique,
   règle des 80 %, test contrefactuel, export CSV.
4. **Base de règles** : toutes les règles, avec celles qui lisent un attribut protégé.
5. **Éthique & AI Act** : classification haut risque (Annexe III), grille de conformité (art. 9 à 15, art. 86, RGPD art. 22)
   avec un statut honnête (couvert / partiel / non couvert) et les limites.
6. **Mode d'emploi** : scénario de démonstration et lecture des indicateurs.

Les interrupteurs en haut à droite (Âge, Genre, Code postal) ajoutent des règles biaisées au « système testé ».

## Structure
```
app.py                     serveur web local + lancement du navigateur
web/                       interface (index.html, style.css, app.js, theme.js) : HTML/CSS/JS natifs
systeme_expert/
  regles.py                Condition, Regle (représentation des connaissances)
  base_regles.py           règles métier, règles de décision, règles biaisées (activables une à une)
  moteur.py                chaînage avant (stratifié), chaînage arrière (arbre de preuve), explications
  donnees.py               générateur de candidats fictifs + prétraitement
  audit_leger.py           audit en Python pur (taux, DI, p-value, contrefactuel, lecture automatique)
  audit.py                 même audit avec pandas (main.py et tests)
  api.py                   validation et sérialisation JSON pour l'interface
main.py                    expériences et figures du rapport
tests/                     tests unitaires et d'intégration
resultats/                 sorties de main.py          captures/  captures d'écran de l'application
extras/                    anciennes interfaces optionnelles (Tkinter, Streamlit)
```

## Principe du moteur
1. Étape 1 : règles métier (Bac+n -> formation, années -> expérience, compétences clés -> niveau).
2. Étape 2 : règles de décision -> `pre_decision` (accepté / entretien / refusé), par priorité.
3. Étape 3 : règle par défaut (refus si aucune règle de décision applicable).
4. Étape 4 : recopie en `decision`, sauf si une règle **biaisée** (âge, genre, code postal),
   de priorité plus haute, la remplace. Le système équitable n'utilise jamais ces attributs.
