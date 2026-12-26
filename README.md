# Système expert de tri de CV avec audit de biais

Mini-projet « Fondements de l'IA ». Système symbolique à base de règles SI ... ALORS ...,
deux modes d'inférence (chaînage avant et arrière), explications et audit d'équité
(règle des 80 %, test contrefactuel). Toutes les données sont **fictives**.

## Lancer l'application (aucune installation)
```bash
python app.py
```
Application de bureau (Tkinter, fourni avec Python). Si la fenêtre ne s'ouvre pas, testez `python -m tkinter`.

## Lancer les expériences et les tests (nécessite pandas et matplotlib)
```bash
python -m pip install -r requirements.txt
python main.py            # expériences -> dossier resultats/ (CSV, PNG, JSON)
python -m pytest -q       # 13 tests unitaires
```

## Structure
```
app.py                     application de bureau (Tkinter), 4 onglets
main.py                    expériences et figures du rapport
systeme_expert/
  regles.py                Condition, Regle (représentation des connaissances)
  base_regles.py           règles métier, règles de décision, règles biaisées (activables une à une)
  moteur.py                chaînage avant (stratifié), chaînage arrière (arbre de preuve), explications
  donnees.py               générateur de candidats fictifs + prétraitement
  audit_leger.py           audit en Python pur (utilisé par app.py)
  audit.py                 audit avec pandas (utilisé par main.py et les tests)
tests/                     tests unitaires
resultats/                 sorties de main.py
extras/app_streamlit.py    ancienne interface web, OPTIONNELLE (pip install streamlit)
```

## Principe
1. Étape 1 : règles métier (Bac+n -> formation, années -> expérience, compétences clés -> niveau).
2. Étape 2 : règles de décision -> `pre_decision` (accepté / entretien / refusé), par priorité.
3. Étape 3 : règle par défaut (refus si aucune règle de décision applicable).
4. Étape 4 : recopie en `decision`, sauf si une règle **biaisée** (âge, genre, code postal),
   de priorité plus haute, la remplace. Le système équitable n'utilise jamais ces attributs.
