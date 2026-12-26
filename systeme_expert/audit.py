"""Audit de biais avec pandas (utilisé par main.py et les tests).

Les fonctions de calcul pur (groupes, contrefactuel, p-value) sont dans audit_leger.py.
"""
import time
from typing import Dict, List

import pandas as pd

from .audit_leger import (GROUPES, ORDRE, _alternative, controle_contrefactuel,  # noqa: F401  (ré-exports)
                          p_value_deux_proportions as _p_value_deux_proportions)
from .moteur import chainage_avant, regles_biaisees_utilisees


def evaluer(regles, candidats: List[Dict]) -> pd.DataFrame:
    lignes = []
    t0 = time.perf_counter()
    for c in candidats:
        res = chainage_avant(regles, c)
        ligne = {k: c[k] for k in ("id", "genre", "age", "zone", "bac_plus", "experience", "nb_comp_cles")}
        ligne["tranche_age"] = "45+" if c["age"] >= 45 else "<45"
        ligne["decision"] = res.faits["decision"]
        ligne["pre_decision"] = res.faits["pre_decision"]
        ligne["regles_declenchees"] = res.stats.regles_declenchees
        ligne["biais_utilise"] = ",".join(regles_biaisees_utilisees(res.trace))
        lignes.append(ligne)
    df = pd.DataFrame(lignes)
    df.attrs["temps_s"] = time.perf_counter() - t0
    return df


def metriques_groupes(df: pd.DataFrame) -> pd.DataFrame:
    """Taux de candidats retenus (accepté ou entretien) et acceptés, par groupe protégé."""
    lignes = []
    retenu = df["decision"].isin(["accepte", "entretien"])
    accepte = df["decision"] == "accepte"
    for attr, (col, priv, defav) in GROUPES.items():
        g_priv, g_def = df[col] == priv, df[col] == defav
        for nom, issue in (("retenu (accepté+entretien)", retenu), ("accepté", accepte)):
            t_priv, t_def = issue[g_priv].mean(), issue[g_def].mean()
            di = t_def / t_priv if t_priv > 0 else float("nan")
            lignes.append({
                "attribut": attr, "issue": nom,
                "groupe_privilegie": priv, "taux_privilegie": t_priv,
                "groupe_defavorise": defav, "taux_defavorise": t_def,
                "ecart_points": 100 * (t_def - t_priv),
                "ratio_impact (DI)": di,
                "alerte_regle_80%": bool(di < 0.8),
                "p_value": _p_value_deux_proportions(int(issue[g_def].sum()), int(g_def.sum()),
                                                     int(issue[g_priv].sum()), int(g_priv.sum())),
            })
    return pd.DataFrame(lignes)
