"""Génération d'un jeu de candidats FICTIFS (synthétiques) et prétraitement.

Le genre est tiré indépendamment des qualifications (aucune différence de mérite
entre hommes et femmes). La zone (centre/périphérie) est corrélée au niveau d'études
pour imiter un proxy social réaliste. L'âge influence l'expérience (naturellement).
"""
import random
from typing import Dict, List

from .base_regles import COMPETENCES_CLES

AUTRES_COMPETENCES = ["Excel", "Linux", "HTML/CSS", "Java", "C++", "PHP", "Power BI", "Scrum"]
NIVEAUX = [2, 3, 4, 5, 8]
POIDS_CENTRE = [0.10, 0.30, 0.05, 0.45, 0.10]
POIDS_PERIPH = [0.22, 0.35, 0.05, 0.34, 0.04]


def pretraiter(c: Dict) -> Dict:
    """Ajoute les faits dérivés des données brutes (nombre de compétences clés)."""
    c = dict(c)
    c["nb_comp_cles"] = len(set(c["competences"]) & set(COMPETENCES_CLES))
    return c


def generer_candidats(n: int = 3000, seed: int = 42) -> List[Dict]:
    rng = random.Random(seed)
    candidats = []
    for i in range(n):
        genre = rng.choice(["H", "F"])
        age = int(min(62, max(22, rng.gauss(37, 9))))
        zone = "peripherie" if rng.random() < 0.40 else "centre"
        bac_plus = rng.choices(NIVEAUX, POIDS_PERIPH if zone == "peripherie" else POIDS_CENTRE)[0]
        debut_travail = 18 + bac_plus
        annees_possibles = max(0, age - debut_travail)
        experience = int(min(25, annees_possibles * rng.uniform(0.15, 0.75)))
        moyenne = 0.45 + 0.55 * (bac_plus >= 5) + 0.14 * min(experience, 8) + 0.25 * (bac_plus >= 3)
        k = int(max(0, min(6, round(rng.gauss(moyenne, 1.1)))))
        competences = rng.sample(COMPETENCES_CLES, k) + rng.sample(AUTRES_COMPETENCES, rng.randint(0, 3))
        langues = ["Français"]
        if rng.random() < (0.80 if bac_plus >= 5 else 0.55):
            langues.append("Anglais")
        if rng.random() < 0.85:
            langues.append("Arabe")
        if rng.random() < 0.20:
            langues.append("Espagnol")
        candidats.append(pretraiter({
            "id": f"C{i+1:04d}", "genre": genre, "age": age, "zone": zone,
            "bac_plus": bac_plus, "experience": experience,
            "competences": competences, "langues": langues,
        }))
    return candidats
