"""Audit de biais en Python pur (aucune dépendance externe).

Utilisé par l'application de bureau. Le module audit.py (pandas) réutilise ces fonctions
et un test vérifie que les deux donnent exactement les mêmes chiffres.
"""
import math
from typing import Dict, List

from .moteur import chainage_avant, regles_biaisees_utilisees

ORDRE = {"refuse": 0, "entretien": 1, "accepte": 2}

# attribut protégé -> (nom de la colonne de groupe, groupe privilégié, groupe défavorisé)
GROUPES = {
    "genre": ("genre", "H", "F"),
    "age": ("tranche_age", "<45", "45+"),
    "zone": ("zone", "centre", "peripherie"),
}
ISSUES = {"retenu": lambda d: d in ("accepte", "entretien"), "accepte": lambda d: d == "accepte"}
LIBELLE_ISSUE = {"retenu": "retenu (accepté+entretien)", "accepte": "accepté"}


def p_value_deux_proportions(k1, n1, k2, n2) -> float:
    if min(n1, n2) == 0:
        return float("nan")
    p = (k1 + k2) / (n1 + n2)
    se = math.sqrt(p * (1 - p) * (1 / n1 + 1 / n2))
    if se == 0:
        return 1.0
    z = (k1 / n1 - k2 / n2) / se
    return math.erfc(abs(z) / math.sqrt(2))


def evaluer_simple(regles, candidats: List[Dict], progression=None) -> List[Dict]:
    """Une ligne par candidat : groupes + décision (inférence en chaînage avant)."""
    lignes = []
    for i, c in enumerate(candidats):
        res = chainage_avant(regles, c)
        lignes.append({
            "id": c["id"], "genre": c["genre"], "age": c["age"], "zone": c["zone"],
            "tranche_age": "45+" if c["age"] >= 45 else "<45",
            "decision": res.faits["decision"], "pre_decision": res.faits["pre_decision"],
            "biais_utilise": ",".join(regles_biaisees_utilisees(res.trace)),
        })
        if progression and i % 200 == 0:
            progression(i, len(candidats))
    return lignes


def repartition(lignes: List[Dict]) -> Dict[str, float]:
    n = len(lignes) or 1
    return {d: sum(1 for l in lignes if l["decision"] == d) / n for d in ("accepte", "entretien", "refuse")}


def metriques(lignes: List[Dict]) -> List[Dict]:
    """Taux par groupe, ratio d'impact (DI), règle des 80 %, p-value, pour chaque attribut et issue."""
    out = []
    for attr, (col, priv, defav) in GROUPES.items():
        g_priv = [l for l in lignes if l[col] == priv]
        g_def = [l for l in lignes if l[col] == defav]
        for cle, test in ISSUES.items():
            k_priv = sum(1 for l in g_priv if test(l["decision"]))
            k_def = sum(1 for l in g_def if test(l["decision"]))
            t_priv = k_priv / len(g_priv) if g_priv else float("nan")
            t_def = k_def / len(g_def) if g_def else float("nan")
            di = t_def / t_priv if t_priv and t_priv > 0 else float("nan")
            out.append({
                "attribut": attr, "issue": LIBELLE_ISSUE[cle], "cle_issue": cle,
                "groupe_privilegie": priv, "taux_privilegie": t_priv,
                "groupe_defavorise": defav, "taux_defavorise": t_def,
                "ecart_points": 100 * (t_def - t_priv),
                "ratio_impact (DI)": di, "alerte_regle_80%": bool(di < 0.8),
                "p_value": p_value_deux_proportions(k_def, len(g_def), k_priv, len(g_priv)),
            })
    return out


def _alternative(c: Dict, attribut: str) -> Dict:
    c2 = dict(c)
    if attribut == "genre":
        c2["genre"] = "H" if c["genre"] == "F" else "F"
    elif attribut == "zone":
        c2["zone"] = "centre" if c["zone"] == "peripherie" else "peripherie"
    elif attribut == "age":
        c2["age"] = 35 if c["age"] >= 45 else 50
    return c2


def controle_contrefactuel(regles, candidats: List[Dict], attribut: str) -> Dict:
    """Change UNIQUEMENT l'attribut protégé et compte les décisions qui changent."""
    changements = degradations = ameliorations = 0
    for c in candidats:
        d1 = chainage_avant(regles, c).faits["decision"]
        d2 = chainage_avant(regles, _alternative(c, attribut)).faits["decision"]
        if d1 != d2:
            changements += 1
            if ORDRE[d2] < ORDRE[d1]:
                degradations += 1
            else:
                ameliorations += 1
    n = len(candidats)
    return {"attribut": attribut, "candidats": n, "decisions_modifiees": changements,
            "taux_modifie_%": 100 * changements / n, "degradations": degradations, "ameliorations": ameliorations}


def audit_complet(regles_equitables, regles_testees, candidats, progression=None) -> Dict:
    """Audit complet : système équitable vs système testé + contrefactuel du système testé."""
    eq = evaluer_simple(regles_equitables, candidats, progression)
    te = evaluer_simple(regles_testees, candidats)
    return {
        "repartition": {"equitable": repartition(eq), "teste": repartition(te)},
        "metriques": {"equitable": metriques(eq), "teste": metriques(te)},
        "contrefactuel": {"equitable": [controle_contrefactuel(regles_equitables, candidats, a) for a in GROUPES],
                          "teste": [controle_contrefactuel(regles_testees, candidats, a) for a in GROUPES]},
        "lignes": {"equitable": eq, "teste": te},
    }


def _metrique(audit: Dict, systeme: str, attr: str, issue: str) -> Dict:
    return next(m for m in audit["metriques"][systeme] if m["attribut"] == attr and m["cle_issue"] == issue)


def lecture_audit(audit: Dict, biais_actifs) -> List[Dict]:
    """Interprétation automatique des résultats : liste de lignes {niveau, texte}.

    niveau : titre | texte | alerte | info | ok
    """
    out = []

    def add(niveau, texte):
        out.append({"niveau": niveau, "texte": texte})

    lib = {"retenu": "retenus", "accepte": "acceptés"}
    if biais_actifs:
        add("texte", "Règles biaisées actives dans le système testé : " + ", ".join(biais_actifs) + ".")
    else:
        add("ok", "Aucune règle biaisée n'est active : le système testé est identique au système équitable.")

    add("titre", "1. Règle des 80 % (système testé)")
    alertes = 0
    for attr in GROUPES:
        for issue in ("retenu", "accepte"):
            x = _metrique(audit, "teste", attr, issue)
            if x["alerte_regle_80%"]:
                alertes += 1
                add("alerte", f"{attr} / candidats {lib[issue]} : DI = {x['ratio_impact (DI)']:.2f} "
                              f"({100 * x['taux_defavorise']:.1f} % pour {x['groupe_defavorise']} "
                              f"contre {100 * x['taux_privilegie']:.1f} % pour {x['groupe_privilegie']}).")
    if not alertes:
        add("ok", "Aucune alerte.")
    for attr in GROUPES:
        r = _metrique(audit, "teste", attr, "retenu")["alerte_regle_80%"]
        a = _metrique(audit, "teste", attr, "accepte")["alerte_regle_80%"]
        if r != a:
            add("info", f"Sur « {attr} », le biais n'est visible que sur l'issue « candidats {'retenus' if r else 'acceptés'} » : "
                        f"un audit limité à l'autre issue l'aurait manqué. Il faut examiner chaque étape de la décision.")

    add("titre", "2. Test contrefactuel (système testé)")
    for c in audit["contrefactuel"]["teste"]:
        if c["decisions_modifiees"]:
            add("alerte", f"Changer uniquement « {c['attribut']} » modifie {c['decisions_modifiees']} décisions sur "
                          f"{c['candidats']} ({c['taux_modifie_%']:.1f} %) : indice de dépendance à l'attribut protégé.")
        else:
            add("ok", f"Changer uniquement « {c['attribut']} » ne modifie aucune décision.")

    add("titre", "3. Effets indirects (système équitable, sans aucune règle biaisée)")
    indirect = False
    for attr in GROUPES:
        for issue in ("retenu", "accepte"):
            x = _metrique(audit, "equitable", attr, issue)
            di = x["ratio_impact (DI)"]
            if di == di and (di < 0.8 or di > 1.25) and x["p_value"] < 0.05:
                indirect = True
                add("info", f"{attr} / {lib[issue]} : DI = {di:.2f} sans règle biaisée. Ce n'est pas une discrimination "
                            f"directe mais un effet de proxy (l'expérience est corrélée à l'âge, la zone au niveau d'études).")
    if not indirect:
        add("ok", "Aucun écart significatif dans le système équitable.")
    return out
