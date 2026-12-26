"""Représentation des connaissances : conditions et règles SI ... ALORS ...

Une règle a la forme :  SI c1 ET c2 ET ... ALORS attribut = valeur
Chaque règle appartient à une ÉTAPE (stratification) et a une PRIORITÉ.
Pour un même attribut, la règle applicable de plus haute priorité l'emporte.
"""
from dataclasses import dataclass
from typing import Any, Tuple

OPERATEURS = {
    "==": lambda a, b: a == b,
    "!=": lambda a, b: a != b,
    ">=": lambda a, b: a >= b,
    "<=": lambda a, b: a <= b,
    ">": lambda a, b: a > b,
    "<": lambda a, b: a < b,
    "dans": lambda a, b: a in b,          # la valeur de l'attribut appartient à la liste b
    "contient": lambda a, b: b in a,      # la liste a contient la valeur b
    "ne_contient_pas": lambda a, b: b not in a,
}


@dataclass(frozen=True)
class Condition:
    attribut: str
    op: str
    valeur: Any

    def evaluer(self, valeur_attribut) -> bool:
        if valeur_attribut is None:
            return False
        return OPERATEURS[self.op](valeur_attribut, self.valeur)

    def __str__(self) -> str:
        return f"{self.attribut} {self.op} {self.valeur!r}"


@dataclass(frozen=True)
class Regle:
    id: str
    description: str
    conditions: Tuple[Condition, ...]
    conclusion: Tuple[str, Any]      # (attribut, valeur)
    etape: int                       # 1 métier, 2 décision, 3 défaut, 4 finalisation
    priorite: int                    # plus grand = prioritaire
    categorie: str                   # metier | decision | defaut | recopie | biais

    def __str__(self) -> str:
        si = " ET ".join(str(c) for c in self.conditions) or "VRAI"
        return f"[{self.id}] SI {si} ALORS {self.conclusion[0]} = {self.conclusion[1]!r}"
