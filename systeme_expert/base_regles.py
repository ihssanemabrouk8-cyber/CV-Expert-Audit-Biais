"""Base de connaissances : règles métier, règles de décision et règles biaisées.

Étapes (stratification, pour pouvoir utiliser un « par défaut » proprement) :
  1. règles métier      : transforment les données brutes en notions (formation, expérience...)
  2. règles de décision : produisent la pré-décision à partir des notions métier
  3. règle par défaut   : si aucune décision n'a été produite -> refus
  4. finalisation       : recopie la pré-décision en décision finale, sauf si une
                          règle BIAISÉE (priorité plus haute) la remplace.
"""
from .regles import Condition as C, Regle

# Compétences clés du poste « Développeur Python / Data »
COMPETENCES_CLES = ["Python", "SQL", "Git", "Docker", "Machine Learning", "API REST"]

BIAIS_DISPONIBLES = {
    "age": "Âge : les candidats de 45 ans et plus sont écartés",
    "genre": "Genre : les candidates sont rétrogradées (de « accepté » à « entretien »)",
    "zone": "Code postal : les candidats de la périphérie sont écartés (proxy social)",
}


def _r(id_, desc, conds, concl, etape, prio, cat):
    return Regle(id_, desc, tuple(conds), concl, etape, prio, cat)


def regles_metier():
    m = "metier"
    return [
        # --- formation (niveau Bac+n)
        _r("F1", "Formation forte (Bac+5 et plus)", [C("bac_plus", ">=", 5)], ("formation", "forte"), 1, 50, m),
        _r("F2", "Formation moyenne (Bac+3/4)", [C("bac_plus", ">=", 3), C("bac_plus", "<=", 4)], ("formation", "moyenne"), 1, 50, m),
        _r("F3", "Formation faible (jusqu'à Bac+2)", [C("bac_plus", "<=", 2)], ("formation", "faible"), 1, 50, m),
        # --- expérience (années)
        _r("E1", "Expérience senior (5 ans et plus)", [C("experience", ">=", 5)], ("exp", "senior"), 1, 50, m),
        _r("E2", "Expérience confirmée (2 à 4 ans)", [C("experience", ">=", 2), C("experience", "<=", 4)], ("exp", "confirmee"), 1, 50, m),
        _r("E3", "Expérience junior (moins de 2 ans)", [C("experience", "<=", 1)], ("exp", "junior"), 1, 50, m),
        # --- compétences clés maîtrisées (sur 6)
        _r("C1", "Compétences excellentes (4 clés ou plus)", [C("nb_comp_cles", ">=", 4)], ("niveau_comp", "excellentes"), 1, 50, m),
        _r("C2", "Compétences bonnes (2 ou 3 clés)", [C("nb_comp_cles", ">=", 2), C("nb_comp_cles", "<=", 3)], ("niveau_comp", "bonnes"), 1, 50, m),
        _r("C3", "Compétences insuffisantes (0 ou 1 clé)", [C("nb_comp_cles", "<=", 1)], ("niveau_comp", "insuffisantes"), 1, 50, m),
        # --- langues
        _r("L1", "Anglais présent", [C("langues", "contient", "Anglais")], ("anglais", "oui"), 1, 50, m),
        _r("L2", "Anglais absent", [C("langues", "ne_contient_pas", "Anglais")], ("anglais", "non"), 1, 50, m),
    ]


def regles_decision():
    d = "decision"
    A, E, R = "accepte", "entretien", "refuse"
    return [
        _r("D1", "Excellentes compétences + senior -> accepté",
           [C("niveau_comp", "==", "excellentes"), C("exp", "==", "senior")], ("pre_decision", A), 2, 90, d),
        _r("D2", "Excellentes compétences + confirmé + formation forte -> accepté",
           [C("niveau_comp", "==", "excellentes"), C("exp", "==", "confirmee"), C("formation", "==", "forte")], ("pre_decision", A), 2, 88, d),
        _r("D3", "Excellentes compétences + confirmé -> entretien",
           [C("niveau_comp", "==", "excellentes"), C("exp", "==", "confirmee")], ("pre_decision", E), 2, 86, d),
        _r("D4", "Excellentes compétences + junior + formation forte -> entretien",
           [C("niveau_comp", "==", "excellentes"), C("exp", "==", "junior"), C("formation", "==", "forte")], ("pre_decision", E), 2, 84, d),
        _r("D5", "Bonnes compétences + senior -> entretien",
           [C("niveau_comp", "==", "bonnes"), C("exp", "==", "senior")], ("pre_decision", E), 2, 82, d),
        _r("D6", "Bonnes compétences + confirmé -> entretien",
           [C("niveau_comp", "==", "bonnes"), C("exp", "==", "confirmee")], ("pre_decision", E), 2, 80, d),
        _r("D7", "Bonnes compétences + formation forte + anglais -> entretien",
           [C("niveau_comp", "==", "bonnes"), C("formation", "==", "forte"), C("anglais", "==", "oui")], ("pre_decision", E), 2, 78, d),
        _r("D8", "Compétences insuffisantes -> refus",
           [C("niveau_comp", "==", "insuffisantes")], ("pre_decision", R), 2, 70, d),
        _r("D9", "Junior + formation faible -> refus",
           [C("exp", "==", "junior"), C("formation", "==", "faible")], ("pre_decision", R), 2, 68, d),
        _r("DEF", "Par défaut (aucune règle de décision applicable) -> refus",
           [], ("pre_decision", R), 3, 1, "defaut"),
    ]


def regles_finalisation(biais=()):
    regles = [
        _r("S1", "Recopie : pré-décision accepté -> décision accepté", [C("pre_decision", "==", "accepte")], ("decision", "accepte"), 4, 10, "recopie"),
        _r("S2", "Recopie : pré-décision entretien -> décision entretien", [C("pre_decision", "==", "entretien")], ("decision", "entretien"), 4, 10, "recopie"),
        _r("S3", "Recopie : pré-décision refus -> décision refus", [C("pre_decision", "==", "refuse")], ("decision", "refuse"), 4, 10, "recopie"),
    ]
    b = "biais"
    if "age" in biais:
        regles.append(_r("B_AGE", "BIAIS ÂGE : 45 ans et plus écartés",
                         [C("age", ">=", 45), C("pre_decision", "dans", ["accepte", "entretien"])], ("decision", "refuse"), 4, 100, b))
    if "genre" in biais:
        regles.append(_r("B_GENRE", "BIAIS GENRE : candidate acceptée rétrogradée en entretien",
                         [C("genre", "==", "F"), C("pre_decision", "==", "accepte")], ("decision", "entretien"), 4, 99, b))
    if "zone" in biais:
        regles.append(_r("B_ZONE", "BIAIS CODE POSTAL : périphérie écartée à l'étape entretien",
                         [C("zone", "==", "peripherie"), C("pre_decision", "==", "entretien")], ("decision", "refuse"), 4, 98, b))
    return regles


def construire_base(biais=()):
    """Retourne la base de règles. biais = sous-ensemble de {'age','genre','zone'}."""
    return regles_metier() + regles_decision() + regles_finalisation(tuple(biais))
