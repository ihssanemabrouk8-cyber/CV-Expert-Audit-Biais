"""Interface Streamlit : système expert de tri de CV avec audit de biais.
Version OPTIONNELLE (nécessite : pip install streamlit). Lancer depuis la racine du projet :  python -m streamlit run extras/app_streamlit.py
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pandas as pd
import streamlit as st

from systeme_expert.audit import GROUPES, controle_contrefactuel, evaluer, metriques_groupes
from systeme_expert.base_regles import BIAIS_DISPONIBLES, COMPETENCES_CLES, construire_base
from systeme_expert.donnees import AUTRES_COMPETENCES, generer_candidats, pretraiter
from systeme_expert.moteur import chainage_arriere, chainage_avant, expliquer_preuve, expliquer_trace

st.set_page_config(page_title="Tri de CV : système expert", page_icon="📄", layout="wide")
st.title("📄 Système expert de tri de CV avec audit de biais")
st.caption("Mini-projet « Fondements de l'IA » : règles SI... ALORS..., chaînage avant/arrière, audit d'équité. "
           "Toutes les données sont fictives.")

# ----------------------------------------------------------- barre latérale
st.sidebar.header("Base de règles à utiliser")
st.sidebar.write("Cochez des **biais** pour simuler un système discriminatoire :")
biais = tuple(k for k, lib in BIAIS_DISPONIBLES.items() if st.sidebar.checkbox(lib, value=False))
regles = construire_base(biais)
equitable = construire_base(())
st.sidebar.info(f"{len(regles)} règles actives" + (" (système ÉQUITABLE)" if not biais else f" dont {len(biais)} règle(s) biaisée(s)"))

onglets = st.tabs(["🧑 Évaluer un candidat", "📊 Audit de biais", "📚 Base de règles"])

# ------------------------------------------------------------ onglet 1
with onglets[0]:
    col1, col2 = st.columns(2)
    with col1:
        genre = st.selectbox("Genre", ["H", "F"])
        age = st.slider("Âge", 20, 65, 35)
        zone = st.selectbox("Zone d'habitation (code postal)", ["centre", "peripherie"])
        bac_plus = st.selectbox("Niveau d'études (Bac+)", [2, 3, 4, 5, 8], index=3)
    with col2:
        experience = st.slider("Années d'expérience", 0, 30, 4)
        competences = st.multiselect("Compétences", COMPETENCES_CLES + AUTRES_COMPETENCES, default=["Python", "SQL", "Git"])
        langues = st.multiselect("Langues", ["Français", "Anglais", "Arabe", "Espagnol"], default=["Français", "Anglais"])
    cand = pretraiter(dict(id="SAISIE", genre=genre, age=age, zone=zone, bac_plus=bac_plus,
                           experience=experience, competences=competences, langues=langues))
    icone = {"accepte": "✅ ACCEPTÉ", "entretien": "🟡 ENTRETIEN", "refuse": "❌ REFUSÉ"}
    res = chainage_avant(regles, cand)
    ref = chainage_avant(equitable, cand)
    st.subheader(f"Décision : {icone[res.faits['decision']]}")
    if res.faits["decision"] != ref.faits["decision"]:
        st.error(f"⚠️ Le système équitable aurait décidé : **{icone[ref.faits['decision']]}**. "
                 f"Cette différence est due uniquement aux règles biaisées : "
                 f"{', '.join(d.regle.id for d in res.trace if d.regle.categorie == 'biais')}")
    a, b = st.columns(2)
    with a:
        st.markdown("**Chaînage avant** : règles déclenchées, dans l'ordre")
        st.code(expliquer_trace(res.trace), language="text")
        st.caption(f"{res.stats.regles_testees} règles testées, {res.stats.conditions_evaluees} conditions évaluées")
    with b:
        st.markdown("**Chaînage arrière** : « pourquoi cette décision ? »")
        preuve, st_ar = chainage_arriere(regles, cand, "decision")
        st.code(expliquer_preuve(preuve, 0, afficher_rejets=False), language="text")
        st.caption(f"{st_ar.regles_testees} règles testées, {st_ar.conditions_evaluees} conditions évaluées")
    with st.expander("Pourquoi pas une meilleure décision ? (règles plus prioritaires non applicables)"):
        pre, _ = chainage_arriere(regles, cand, "pre_decision")
        for r, c in pre.rejetees:
            st.write(f"- [{r.id}] {r.description} : non applicable car **{c}** est faux")

# ------------------------------------------------------------ onglet 2
with onglets[1]:
    c1, c2 = st.columns(2)
    n = c1.slider("Nombre de candidats fictifs", 500, 5000, 2000, step=500)
    seed = c2.number_input("Graine aléatoire", value=42, step=1)
    if "audit_lance" not in st.session_state:
        st.session_state.audit_lance = False
    if st.button("Lancer l'audit", type="primary"):
        st.session_state.audit_lance = True
    if st.session_state.audit_lance:
        cands = generer_candidats(int(n), int(seed))
        df_eq, df_bi = evaluer(equitable, cands), evaluer(regles, cands)
        st.write("**Répartition des décisions**")
        rep = pd.DataFrame({"Équitable": df_eq["decision"].value_counts(normalize=True),
                            "Système sélectionné": df_bi["decision"].value_counts(normalize=True)}).fillna(0) * 100
        st.dataframe(rep.round(1).rename_axis("décision").style.format("{:.1f} %"))
        for titre, issue in (("Candidats retenus (accepté + entretien)", "retenu"), ("Candidats acceptés", "accepté")):
            st.subheader(titre)
            lignes = []
            for nom, df in (("Équitable", df_eq), ("Sélectionné", df_bi)):
                m = metriques_groupes(df)
                m = m[m["issue"].str.startswith(issue)].copy(); m.insert(0, "système", nom); lignes.append(m)
            tab = pd.concat(lignes)[["système", "attribut", "groupe_privilegie", "taux_privilegie", "groupe_defavorise",
                                     "taux_defavorise", "ratio_impact (DI)", "alerte_regle_80%", "p_value"]]
            st.dataframe(tab.round(4), hide_index=True)
            graph = tab.pivot(index="attribut", columns="système", values="ratio_impact (DI)")
            st.bar_chart(graph)
            st.caption("Règle des 80 % : un ratio d'impact (DI) inférieur à 0,8 signale une discrimination potentielle.")
        st.subheader("Test contrefactuel : même CV, seul l'attribut protégé change")
        cf = pd.DataFrame([controle_contrefactuel(regles, cands, a) for a in GROUPES])
        st.dataframe(cf.round(2), hide_index=True)
        st.caption("Dans un système équitable, 0 décision ne doit changer. Toute décision modifiée est une discrimination directe.")

# ------------------------------------------------------------ onglet 3
with onglets[2]:
    st.write("Règles actives (priorité décroissante dans chaque étape) :")
    st.dataframe(pd.DataFrame([{"id": r.id, "étape": r.etape, "priorité": r.priorite, "catégorie": r.categorie,
                                "règle": str(r).split("] ", 1)[1]} for r in sorted(regles, key=lambda r: (r.etape, -r.priorite))]),
                 hide_index=True, height=600)
