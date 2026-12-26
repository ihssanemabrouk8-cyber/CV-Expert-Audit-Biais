"""Moteur d'inférence : chaînage avant (stratifié) et chaînage arrière (avec preuve)."""
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from .regles import Regle


@dataclass
class Stats:
    regles_testees: int = 0
    conditions_evaluees: int = 0
    regles_declenchees: int = 0


# ---------------------------------------------------------------- chaînage avant
@dataclass
class Declenchement:
    regle: Regle
    attribut: str
    valeur: Any


@dataclass
class ResultatAvant:
    faits: Dict[str, Any]
    trace: List[Declenchement]
    stats: Stats


def _tester(regle: Regle, faits: Dict[str, Any], stats: Stats) -> bool:
    stats.regles_testees += 1
    for c in regle.conditions:
        stats.conditions_evaluees += 1
        if not c.evaluer(faits.get(c.attribut)):
            return False
    return True


def chainage_avant(regles: List[Regle], faits_initiaux: Dict[str, Any]) -> ResultatAvant:
    """Part des faits connus, déclenche les règles étape par étape jusqu'au point fixe.

    Résolution de conflits : pour un attribut déjà établi, les règles concluant sur
    cet attribut sont ignorées ; entre deux règles applicables, la plus prioritaire gagne.
    """
    faits = dict(faits_initiaux)
    trace: List[Declenchement] = []
    stats = Stats()
    for etape in sorted({r.etape for r in regles}):
        regles_etape = sorted((r for r in regles if r.etape == etape), key=lambda r: -r.priorite)
        progres = True
        while progres:
            progres = False
            for r in regles_etape:
                attr, val = r.conclusion
                if attr in faits:
                    continue
                if _tester(r, faits, stats):
                    faits[attr] = val
                    trace.append(Declenchement(r, attr, val))
                    stats.regles_declenchees += 1
                    progres = True
                    break
    return ResultatAvant(faits, trace, stats)


# --------------------------------------------------------------- chaînage arrière
@dataclass
class Noeud:
    """Noeud d'un arbre de preuve : « attribut = valeur » car la règle R est applicable."""
    attribut: str
    valeur: Any
    regle: Optional[Regle]                       # None -> fait observé (donnée du CV)
    enfants: List[Tuple[Any, Any, "Noeud"]] = field(default_factory=list)  # (condition, valeur constatée, preuve)
    rejetees: List[Tuple[Regle, Any]] = field(default_factory=list)        # (règle plus prioritaire, condition qui échoue)


class ChainageArriere:
    """Part d'un but (ex. « decision ») et remonte la chaîne des conditions."""

    def __init__(self, regles: List[Regle], faits: Dict[str, Any]):
        self.faits = dict(faits)
        self.stats = Stats()
        self.index: Dict[str, List[Regle]] = {}
        for r in sorted(regles, key=lambda r: (-r.priorite)):
            self.index.setdefault(r.conclusion[0], []).append(r)
        self.memo: Dict[str, Optional[Noeud]] = {}
        self._en_cours = set()

    def resoudre(self, attribut: str) -> Optional[Noeud]:
        if attribut in self.faits:
            return Noeud(attribut, self.faits[attribut], None)
        if attribut in self.memo:
            return self.memo[attribut]
        if attribut in self._en_cours:
            raise RuntimeError(f"Cycle détecté sur l'attribut {attribut}")
        self._en_cours.add(attribut)
        resultat = None
        rejetees: List[Tuple[Regle, Any]] = []
        for r in self.index.get(attribut, []):
            self.stats.regles_testees += 1
            enfants, echec = [], None
            for c in r.conditions:
                sous = self.resoudre(c.attribut)
                self.stats.conditions_evaluees += 1
                val = sous.valeur if sous else None
                if sous is None or not c.evaluer(val):
                    echec = c
                    break
                enfants.append((c, val, sous))
            if echec is None:
                resultat = Noeud(attribut, r.conclusion[1], r, enfants, rejetees)
                self.stats.regles_declenchees += 1
                break
            rejetees.append((r, echec))
        self._en_cours.discard(attribut)
        self.memo[attribut] = resultat
        return resultat


def chainage_arriere(regles: List[Regle], faits: Dict[str, Any], but: str = "decision"):
    ca = ChainageArriere(regles, faits)
    preuve = ca.resoudre(but)
    return preuve, ca.stats


# ------------------------------------------------------------------ explications
def expliquer_preuve(noeud: Noeud, indent: int = 0, afficher_rejets: bool = False) -> str:
    pad = "  " * indent
    if noeud.regle is None:
        return f"{pad}- {noeud.attribut} = {noeud.valeur!r} (donnée du CV)\n"
    txt = f"{pad}- {noeud.attribut} = {noeud.valeur!r}  grâce à la règle [{noeud.regle.id}] {noeud.regle.description}\n"
    vus = set()
    for c, val, sous in noeud.enfants:
        if c.attribut in vus:          # deux conditions sur le même attribut : une seule ligne
            continue
        vus.add(c.attribut)
        txt += expliquer_preuve(sous, indent + 1, afficher_rejets)
    if afficher_rejets:
        for r, c in noeud.rejetees:
            txt += f"{pad}  (règle [{r.id}] non applicable : {c} faux)\n"
    return txt


def expliquer_trace(trace: List[Declenchement]) -> str:
    return "\n".join(f"{i+1:>2}. [{d.regle.id}] {d.regle.description}  =>  {d.attribut} = {d.valeur!r}"
                     for i, d in enumerate(trace))


def regles_biaisees_utilisees(trace: List[Declenchement]) -> List[str]:
    return [d.regle.id for d in trace if d.regle.categorie == "biais"]
