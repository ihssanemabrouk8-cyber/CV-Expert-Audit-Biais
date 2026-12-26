"""Couche « service » de l'application web : validation, appels au moteur, sérialisation JSON.

Aucune dépendance externe. Ces fonctions sont testées indépendamment de l'interface.
"""
import math
import time
from typing import Any, Dict, List

from .audit_leger import GROUPES, audit_complet, lecture_audit
from .base_regles import BIAIS_DISPONIBLES, COMPETENCES_CLES, construire_base
from .donnees import AUTRES_COMPETENCES, generer_candidats, pretraiter
from .moteur import chainage_arriere, chainage_avant

LANGUES = ["Français", "Anglais", "Arabe", "Espagnol"]
NIVEAUX = [2, 3, 4, 5, 8]
ATTRIBUTS_PROTEGES = {"genre", "age", "zone"}

EXEMPLES = [
    {"id": "genre", "titre": "Candidate très qualifiée", "detail": "Femme, 40 ans : cible le biais de genre",
     "profil": dict(genre="F", age=40, zone="centre", bac_plus=5, experience=8,
                    competences=["Python", "SQL", "Git", "Docker"], langues=["Français", "Anglais", "Arabe"])},
    {"id": "age", "titre": "Candidat senior", "detail": "Homme, 55 ans : cible le biais d'âge",
     "profil": dict(genre="H", age=55, zone="centre", bac_plus=5, experience=15,
                    competences=["Python", "SQL", "Git", "Docker"], langues=["Français", "Anglais"])},
    {"id": "zone", "titre": "Candidat de la périphérie", "detail": "Homme, 30 ans : cible le biais de code postal",
     "profil": dict(genre="H", age=30, zone="peripherie", bac_plus=3, experience=3,
                    competences=["Python", "SQL", "Git", "Docker"], langues=["Français", "Arabe"])},
    {"id": "moyen", "titre": "Profil moyen", "detail": "Femme, 29 ans",
     "profil": dict(genre="F", age=29, zone="centre", bac_plus=3, experience=2,
                    competences=["Python", "SQL"], langues=["Français", "Anglais"])},
    {"id": "junior", "titre": "Junior sans compétences clés", "detail": "Homme, 24 ans",
     "profil": dict(genre="H", age=24, zone="centre", bac_plus=3, experience=0,
                    competences=["Excel"], langues=["Français"])},
]


def config() -> Dict[str, Any]:
    return {"biais": BIAIS_DISPONIBLES, "competences_cles": COMPETENCES_CLES, "autres_competences": AUTRES_COMPETENCES,
            "langues": LANGUES, "niveaux": NIVEAUX, "exemples": EXEMPLES, "nb_regles_base": len(construire_base(()))}


def nettoyer(x):
    """Remplace NaN/inf par None (le JSON standard ne les accepte pas)."""
    if isinstance(x, float):
        return None if (math.isnan(x) or math.isinf(x)) else x
    if isinstance(x, dict):
        return {k: nettoyer(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [nettoyer(v) for v in x]
    return x


def _entier(valeur, nom, mini, maxi):
    try:
        v = int(valeur)
    except (TypeError, ValueError):
        raise ValueError(f"{nom} doit être un entier")
    if not mini <= v <= maxi:
        raise ValueError(f"{nom} doit être compris entre {mini} et {maxi}")
    return v


def valider_biais(biais) -> List[str]:
    biais = biais or []
    if not isinstance(biais, list) or any(b not in BIAIS_DISPONIBLES for b in biais):
        raise ValueError("biais invalide")
    return [b for b in BIAIS_DISPONIBLES if b in biais]          # ordre stable


def valider_candidat(d: Dict) -> Dict:
    if not isinstance(d, dict):
        raise ValueError("candidat invalide")
    if d.get("genre") not in ("H", "F"):
        raise ValueError("genre invalide")
    if d.get("zone") not in ("centre", "peripherie"):
        raise ValueError("zone invalide")
    bac = _entier(d.get("bac_plus"), "bac_plus", 0, 10)
    if bac not in NIVEAUX:
        raise ValueError("bac_plus invalide")
    comps, langues = d.get("competences", []), d.get("langues", [])
    connues = set(COMPETENCES_CLES) | set(AUTRES_COMPETENCES)
    if not isinstance(comps, list) or not set(comps) <= connues:
        raise ValueError("compétences invalides")
    if not isinstance(langues, list) or not set(langues) <= set(LANGUES):
        raise ValueError("langues invalides")
    return pretraiter({"id": "SAISIE", "genre": d["genre"], "zone": d["zone"], "bac_plus": bac,
                       "age": _entier(d.get("age"), "age", 18, 70),
                       "experience": _entier(d.get("experience"), "experience", 0, 45),
                       "competences": comps, "langues": langues})


def _noeud(n) -> Dict:
    enfants, vus = [], set()
    for c, _val, sous in n.enfants:
        if c.attribut in vus:                    # deux conditions sur le même attribut : une seule branche
            continue
        vus.add(c.attribut)
        enfants.append({"condition": str(c), "noeud": _noeud(sous)})
    regle = None if n.regle is None else {"id": n.regle.id, "description": n.regle.description, "categorie": n.regle.categorie}
    return {"attribut": n.attribut, "valeur": n.valeur, "regle": regle, "enfants": enfants}


def _stats(s) -> Dict:
    return {"regles_testees": s.regles_testees, "conditions": s.conditions_evaluees, "declenchees": s.regles_declenchees}


def evaluer(payload: Dict) -> Dict:
    biais = valider_biais(payload.get("biais"))
    cand = valider_candidat(payload.get("candidat"))
    regles, equitable = construire_base(tuple(biais)), construire_base(())
    res, ref = chainage_avant(regles, cand), chainage_avant(equitable, cand)
    preuve, st_ar = chainage_arriere(regles, cand, "decision")
    pre, _ = chainage_arriere(regles, cand, "pre_decision")
    f = res.faits
    return nettoyer({
        "decision": f["decision"], "decision_equitable": ref.faits["decision"],
        "biaisees": [d.regle.id for d in res.trace if d.regle.categorie == "biais"],
        "faits": {"formation": f["formation"], "exp": f["exp"], "niveau_comp": f["niveau_comp"], "anglais": f["anglais"],
                  "pre_decision": f["pre_decision"], "nb_comp_cles": cand["nb_comp_cles"]},
        "preuve": _noeud(preuve),
        "trace": [{"id": d.regle.id, "description": d.regle.description, "categorie": d.regle.categorie,
                   "etape": d.regle.etape, "attribut": d.attribut, "valeur": d.valeur} for d in res.trace],
        "pre": {"regle": {"id": pre.regle.id, "description": pre.regle.description},
                "rejetees": [{"id": r.id, "description": r.description, "condition": str(c)} for r, c in pre.rejetees]},
        "stats": {"avant": _stats(res.stats), "arriere": _stats(st_ar)},
    })


def audit(payload: Dict) -> Dict:
    biais = valider_biais(payload.get("biais"))
    n = _entier(payload.get("n", 3000), "n", 100, 10000)
    seed = _entier(payload.get("seed", 42), "seed", 0, 10 ** 9)
    t0 = time.perf_counter()
    res = audit_complet(construire_base(()), construire_base(tuple(biais)), generer_candidats(n, seed))
    res.pop("lignes")
    res["lecture"] = lecture_audit(res, biais)                   # avant le renommage des clés
    for systeme in res["metriques"].values():                     # noms de clés adaptés au JavaScript
        for m in systeme:
            m["ratio_impact"] = m.pop("ratio_impact (DI)")
            m["alerte_regle_80"] = m.pop("alerte_regle_80%")
    for systeme in res["contrefactuel"].values():
        for c in systeme:
            c["taux_modifie"] = c.pop("taux_modifie_%")
    res["meta"] = {"n": n, "seed": seed, "biais": biais, "temps_ms": round(1000 * (time.perf_counter() - t0))}
    return nettoyer(res)


def regles(biais) -> List[Dict]:
    biais = valider_biais(biais)
    out = []
    for r in sorted(construire_base(tuple(biais)), key=lambda r: (r.etape, -r.priorite)):
        out.append({"id": r.id, "etape": r.etape, "priorite": r.priorite, "categorie": r.categorie,
                    "description": r.description, "texte": str(r).split("] ", 1)[1],
                    "protege": sorted({c.attribut for c in r.conditions} & ATTRIBUTS_PROTEGES)})
    return out
