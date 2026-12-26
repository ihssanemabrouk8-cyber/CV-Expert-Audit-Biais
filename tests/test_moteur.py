import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest

from systeme_expert.audit import controle_contrefactuel, evaluer, metriques_groupes
from systeme_expert.base_regles import construire_base
from systeme_expert.donnees import generer_candidats, pretraiter
from systeme_expert.moteur import chainage_arriere, chainage_avant

BASE = construire_base()
BASE_BIAIS = construire_base(("age", "genre", "zone"))


def candidat(**kw):
    c = dict(id="T", genre="H", age=35, zone="centre", bac_plus=5, experience=6,
             competences=["Python", "SQL", "Git", "Docker"], langues=["Français", "Anglais"])
    c.update(kw)
    return pretraiter(c)


def test_accepte_senior_excellent():
    assert chainage_avant(BASE, candidat()).faits["decision"] == "accepte"


def test_entretien_confirme_excellent():
    c = candidat(experience=3, bac_plus=3)
    assert chainage_avant(BASE, c).faits["decision"] == "entretien"


def test_refus_competences_insuffisantes():
    c = candidat(competences=["Python"])
    assert chainage_avant(BASE, c).faits["decision"] == "refuse"


def test_refus_par_defaut():
    # compétences bonnes, junior, formation moyenne : aucune règle de décision applicable
    c = candidat(competences=["Python", "SQL"], experience=0, bac_plus=3, langues=["Français"])
    res = chainage_avant(BASE, c)
    assert res.faits["decision"] == "refuse"
    assert any(d.regle.id == "DEF" for d in res.trace)


def test_priorite_accepte_avant_entretien():
    # D1 (accepté) et D3 pourraient s'appliquer à des profils proches : D1 doit gagner pour un senior
    res = chainage_avant(BASE, candidat(experience=10))
    assert res.faits["pre_decision"] == "accepte"


def test_avant_egal_arriere_sur_jeu_complet():
    for regles in (BASE, BASE_BIAIS):
        for c in generer_candidats(500, seed=7):
            a = chainage_avant(regles, c).faits["decision"]
            b, _ = chainage_arriere(regles, c, "decision")
            assert a == b.valeur


def test_preuve_arriere_cite_la_regle_biaisee():
    c = candidat(age=55)
    preuve, _ = chainage_arriere(BASE_BIAIS, c, "decision")
    assert preuve.valeur == "refuse" and preuve.regle.id == "B_AGE"


def test_systeme_equitable_insensible_aux_attributs_proteges():
    cands = generer_candidats(300, seed=3)
    for attr in ("genre", "age", "zone"):
        assert controle_contrefactuel(BASE, cands, attr)["decisions_modifiees"] == 0


def test_systeme_biaise_detecte_par_le_controle_contrefactuel():
    cands = generer_candidats(500, seed=3)
    assert controle_contrefactuel(BASE_BIAIS, cands, "age")["decisions_modifiees"] > 0


def test_audit_detecte_biais_age():
    df = evaluer(construire_base(("age",)), generer_candidats(1000, seed=5))
    m = metriques_groupes(df)
    ligne = m[(m.attribut == "age") & (m.issue.str.startswith("retenu"))].iloc[0]
    assert ligne["alerte_regle_80%"]


def test_condition_sur_attribut_absent_est_fausse():
    res = chainage_avant(BASE, {"id": "X"})
    assert res.faits["decision"] == "refuse"


def test_generateur_reproductible():
    assert generer_candidats(50, seed=1) == generer_candidats(50, seed=1)


def test_audit_leger_identique_a_pandas():
    """L'application (Python pur) et main.py (pandas) doivent donner exactement les mêmes chiffres."""
    from systeme_expert.audit_leger import evaluer_simple, metriques
    cands = generer_candidats(800, seed=11)
    for biais in ((), ("age", "genre", "zone")):
        base = construire_base(biais)
        m_pandas = metriques_groupes(evaluer(base, cands))
        m_pur = metriques(evaluer_simple(base, cands))
        for (_, a), b in zip(m_pandas.iterrows(), m_pur):
            for k in ("taux_privilegie", "taux_defavorise", "ratio_impact (DI)", "p_value"):
                assert a[k] == pytest.approx(b[k], nan_ok=True)
