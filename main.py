"""Lance toutes les expériences du mini-projet et enregistre les résultats (dossier resultats/)."""
import json
import os
import time

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from systeme_expert.audit import GROUPES, evaluer, metriques_groupes, controle_contrefactuel
from systeme_expert.base_regles import construire_base
from systeme_expert.donnees import generer_candidats
from systeme_expert.moteur import (chainage_arriere, chainage_avant, expliquer_preuve,
                                   expliquer_trace)

N, SEED = 3000, 42
OUT = "resultats"
os.makedirs(OUT, exist_ok=True)
pd.set_option("display.width", 200)
pd.set_option("display.max_columns", 30)

candidats = generer_candidats(N, SEED)
SYSTEMES = {
    "equitable": (),
    "biais_age": ("age",),
    "biais_genre": ("genre",),
    "biais_zone": ("zone",),
    "biais_total": ("age", "genre", "zone"),
}
BASES = {nom: construire_base(b) for nom, b in SYSTEMES.items()}
resume = {"n_candidats": N, "seed": SEED, "nb_regles": {k: len(v) for k, v in BASES.items()}}

# ------------------------------------------------------------------ 1. validation
print("\n=== 1. VALIDATION : chaînage avant == chaînage arrière ===")
resume["validation"] = {}
for nom in ("equitable", "biais_total"):
    ecarts = 0
    for c in candidats:
        a = chainage_avant(BASES[nom], c).faits["decision"]
        b, _ = chainage_arriere(BASES[nom], c, "decision")
        ecarts += a != b.valeur
    resume["validation"][nom] = {"candidats": N, "desaccords": ecarts}
    print(f"{nom:10s}: {N} candidats, désaccords avant/arrière = {ecarts}")

# ----------------------------------------------------------------- 2. performances
print("\n=== 2. PERFORMANCES (base équitable) ===")
base = BASES["equitable"]
perf = []
for taille in (500, 1000, 2000, 3000):
    sous = candidats[:taille]
    t0 = time.perf_counter(); sa = [chainage_avant(base, c).stats for c in sous]; ta = time.perf_counter() - t0
    t0 = time.perf_counter(); sb = [chainage_arriere(base, c, "decision")[1] for c in sous]; tb = time.perf_counter() - t0
    perf.append({"candidats": taille,
                 "temps_avant_ms": 1000 * ta, "temps_arriere_ms": 1000 * tb,
                 "ms/candidat_avant": 1000 * ta / taille, "ms/candidat_arriere": 1000 * tb / taille,
                 "regles_testees_avant": sum(s.regles_testees for s in sa) / taille,
                 "regles_testees_arriere": sum(s.regles_testees for s in sb) / taille,
                 "conditions_avant": sum(s.conditions_evaluees for s in sa) / taille,
                 "conditions_arriere": sum(s.conditions_evaluees for s in sb) / taille,
                 "declenchees_avant": sum(s.regles_declenchees for s in sa) / taille,
                 "declenchees_arriere": sum(s.regles_declenchees for s in sb) / taille})
perf = pd.DataFrame(perf).round(3)
print(perf.to_string(index=False))
perf.to_csv(f"{OUT}/performances.csv", index=False)
resume["performances"] = perf.to_dict(orient="records")

# --------------------------------------------------------------------- 3. audit
print("\n=== 3. AUDIT DE BIAIS ===")
dfs, metr = {}, []
for nom, regles in BASES.items():
    df = evaluer(regles, candidats)
    dfs[nom] = df
    m = metriques_groupes(df); m.insert(0, "systeme", nom); metr.append(m)
    df.to_csv(f"{OUT}/decisions_{nom}.csv", index=False)
metr = pd.concat(metr, ignore_index=True)
metr.round(4).to_csv(f"{OUT}/metriques_audit.csv", index=False)

repartition = pd.DataFrame({nom: df["decision"].value_counts(normalize=True) for nom, df in dfs.items()}).T.round(4)
print("\nRépartition des décisions :\n", repartition)
repartition.to_csv(f"{OUT}/repartition_decisions.csv")
resume["repartition"] = repartition.to_dict(orient="index")
resume["temps_evaluation_s"] = {nom: round(df.attrs["temps_s"], 3) for nom, df in dfs.items()}

cle = metr[metr["issue"].str.startswith("retenu")]
print("\nTaux de candidats retenus (accepté + entretien) et ratio d'impact (DI) :")
print(cle[["systeme", "attribut", "taux_privilegie", "taux_defavorise", "ratio_impact (DI)", "alerte_regle_80%", "p_value"]].round(4).to_string(index=False))
resume["metriques_retenus"] = cle.round(4).to_dict(orient="records")
resume["metriques_acceptes"] = metr[metr["issue"] == "accepté"].round(4).to_dict(orient="records")

print("\n=== 4. TEST CONTREFACTUEL (on ne change QUE l'attribut protégé) ===")
cf = []
for nom in ("equitable", "biais_total"):
    for attr in GROUPES:
        r = controle_contrefactuel(BASES[nom], candidats, attr); r["systeme"] = nom; cf.append(r)
cf = pd.DataFrame(cf)[["systeme", "attribut", "candidats", "decisions_modifiees", "taux_modifie_%", "degradations", "ameliorations"]].round(2)
print(cf.to_string(index=False))
cf.to_csv(f"{OUT}/contrefactuel.csv", index=False)
resume["contrefactuel"] = cf.to_dict(orient="records")

# ----------------------------------------------------------- 5. exemples d'explications
print("\n=== 5. EXEMPLES D'EXPLICATIONS ===")
exemples = {}
def choisir(df, cond):
    return next(c for c in candidats if c["id"] == df[cond].iloc[0]["id"])
eq, bt = dfs["equitable"], dfs["biais_total"]
cas = {
    "accepte": choisir(eq, eq["decision"] == "accepte"),
    "refuse": choisir(eq, eq["decision"] == "refuse"),
}
m = (eq["decision"] == "accepte") & (bt["decision"] != "accepte") & (bt["biais_utilise"].str.contains("GENRE"))
cas["victime_biais_genre"] = choisir(eq, m)
m = (eq["decision"] == "entretien") & (bt["decision"] == "refuse") & (bt["biais_utilise"].str.contains("AGE"))
cas["victime_biais_age"] = choisir(eq, m)
for nom, c in cas.items():
    print(f"\n--- Cas « {nom} » : {c['id']} | {c['genre']}, {c['age']} ans, {c['zone']}, Bac+{c['bac_plus']}, "
          f"{c['experience']} ans d'exp., {c['nb_comp_cles']} compétences clés")
    for sys_nom in ("equitable", "biais_total"):
        res = chainage_avant(BASES[sys_nom], c)
        preuve, _ = chainage_arriere(BASES[sys_nom], c, "decision")
        print(f"[{sys_nom}] décision = {res.faits['decision']}")
        if sys_nom == "equitable" or nom.startswith("victime"):
            print(expliquer_preuve(preuve, 1))
    exemples[nom] = {"profil": {k: c[k] for k in ("id", "genre", "age", "zone", "bac_plus", "experience", "nb_comp_cles")}}

# ---------------------------------------------------------------------- 6. figures
print("\n=== 6. FIGURES ===")
plt.rcParams.update({"font.size": 10})
couleurs = {"equitable": "#2a9d8f", "biais_total": "#e63946"}

fig, axes = plt.subplots(1, 3, figsize=(12, 3.8), sharey=True)
for ax, (attr, (col, priv, defav)) in zip(axes, GROUPES.items()):
    for k, nom in enumerate(("equitable", "biais_total")):
        df = dfs[nom]; ret = df["decision"].isin(["accepte", "entretien"])
        vals = [100 * ret[df[col] == priv].mean(), 100 * ret[df[col] == defav].mean()]
        ax.bar([k * 0.38 + i * 1.0 for i in range(2)], vals, width=0.36, color=couleurs[nom],
               label="Système équitable" if nom == "equitable" else "Système biaisé")
    ax.set_xticks([0.19, 1.19]); ax.set_xticklabels([priv, defav]); ax.set_title(f"Attribut : {attr}")
axes[0].set_ylabel("% de candidats retenus"); axes[0].legend(frameon=False)
fig.suptitle("Taux de candidats retenus (accepté + entretien) par groupe"); fig.tight_layout()
fig.savefig(f"{OUT}/fig_taux_par_groupe.png", dpi=160); plt.close(fig)

fig, ax = plt.subplots(figsize=(7, 3.8))
largeur = 0.38
for k, nom in enumerate(("equitable", "biais_total")):
    sel = cle[cle["systeme"] == nom].set_index("attribut").loc[list(GROUPES)]
    ax.bar([i + k * largeur for i in range(3)], sel["ratio_impact (DI)"], width=largeur, color=couleurs[nom],
           label="Système équitable" if nom == "equitable" else "Système biaisé")
ax.axhline(0.8, color="black", ls="--", lw=1); ax.text(2.45, 0.81, "seuil 0,8", ha="right", fontsize=8)
ax.set_xticks([i + largeur / 2 for i in range(3)]); ax.set_xticklabels(list(GROUPES))
ax.set_ylabel("Ratio d'impact disproportionné (DI)"); ax.legend(frameon=False)
ax.set_title("Règle des 80 % (candidats retenus)"); fig.tight_layout()
fig.savefig(f"{OUT}/fig_ratio_impact.png", dpi=160); plt.close(fig)

fig, ax = plt.subplots(figsize=(7, 3.8))
bottom = [0] * len(repartition)
for dec, col in (("accepte", "#2a9d8f"), ("entretien", "#e9c46a"), ("refuse", "#e63946")):
    vals = (100 * repartition[dec]).tolist()
    ax.barh(repartition.index, vals, left=bottom, color=col, label=dec)
    bottom = [b + v for b, v in zip(bottom, vals)]
ax.invert_yaxis(); ax.set_xlabel("% des candidats"); ax.legend(frameon=False, ncol=3, loc="lower center", bbox_to_anchor=(0.5, 1.0))
fig.tight_layout(); fig.savefig(f"{OUT}/fig_repartition.png", dpi=160); plt.close(fig)

fig, ax = plt.subplots(figsize=(6.5, 3.6))
ax.plot(perf["candidats"], perf["temps_avant_ms"], "o-", label="Chaînage avant")
ax.plot(perf["candidats"], perf["temps_arriere_ms"], "s-", label="Chaînage arrière")
ax.set_xlabel("Nombre de candidats"); ax.set_ylabel("Temps total (ms)"); ax.legend(frameon=False)
ax.set_title("Temps d'exécution selon le nombre de candidats"); fig.tight_layout()
fig.savefig(f"{OUT}/fig_performance.png", dpi=160); plt.close(fig)

with open(f"{OUT}/resume.json", "w", encoding="utf-8") as f:
    json.dump(resume, f, ensure_ascii=False, indent=1, default=str)
print("Fichiers écrits dans", OUT + "/")
