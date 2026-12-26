"""Application de bureau : système expert de tri de CV avec audit de biais (Tkinter).

Version ALTERNATIVE (fenêtre de bureau). Lancer depuis la racine du projet :  python extras/app_tkinter.py
Aucune installation : Tkinter est fourni avec Python.
"""
import csv
import math
import os
import sys
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from systeme_expert.audit_leger import GROUPES, audit_complet
from systeme_expert.base_regles import BIAIS_DISPONIBLES, COMPETENCES_CLES, construire_base
from systeme_expert.donnees import AUTRES_COMPETENCES, generer_candidats, pretraiter
from systeme_expert.moteur import chainage_arriere, chainage_avant, expliquer_preuve, expliquer_trace

# ------------------------------------------------------------------ constantes visuelles
VERT, ORANGE, ROUGE, GRIS = "#2a9d8f", "#e9c46a", "#e63946", "#6c757d"
FOND = "#f4f6f8"
POLICE = ("Segoe UI", 10)
POLICE_B = ("Segoe UI", 10, "bold")
MONO = ("Consolas", 10)
DECISIONS = {
    "accepte": ("ACCEPTÉ", VERT, "white"),
    "entretien": ("ENTRETIEN", ORANGE, "#222222"),
    "refuse": ("REFUSÉ", ROUGE, "white"),
}
ATTRIBUTS_PROTEGES = {"genre", "age", "zone"}

# Profils prêts à l'emploi pour la démonstration
EXEMPLES = {
    "Candidate très qualifiée (F, 40 ans)  >  cible le biais de GENRE": dict(
        genre="F", age=40, zone="centre", bac=5, exp=8,
        comps=["Python", "SQL", "Git", "Docker"], langues=["Français", "Anglais", "Arabe"]),
    "Candidat senior de 55 ans  >  cible le biais d'ÂGE": dict(
        genre="H", age=55, zone="centre", bac=5, exp=15,
        comps=["Python", "SQL", "Git", "Docker"], langues=["Français", "Anglais"]),
    "Candidat de la périphérie  >  cible le biais de CODE POSTAL": dict(
        genre="H", age=30, zone="peripherie", bac=3, exp=3,
        comps=["Python", "SQL", "Git", "Docker"], langues=["Français", "Arabe"]),
    "Profil moyen (F, 29 ans)": dict(
        genre="F", age=29, zone="centre", bac=3, exp=2,
        comps=["Python", "SQL"], langues=["Français", "Anglais"]),
    "Junior sans compétences clés": dict(
        genre="H", age=24, zone="centre", bac=3, exp=0,
        comps=["Excel"], langues=["Français"]),
}


# ------------------------------------------------------------------ graphiques sur Canvas
class Graphique(tk.Canvas):
    """Canvas qui se redessine automatiquement quand on redimensionne la fenêtre."""

    def __init__(self, master, **kw):
        super().__init__(master, bg="white", highlightthickness=1, highlightbackground="#cccccc", **kw)
        self._fn = None
        self.bind("<Configure>", lambda e: self.redessiner())

    def dessiner(self, fn):
        self._fn = fn
        self.redessiner()

    def redessiner(self):
        self.delete("all")
        if self._fn:
            self._fn(self, max(self.winfo_width(), 320), max(self.winfo_height(), 220))


def barres(c, W, H, clusters, ymax, pas, fmt, titre, nom_a, nom_b, refs=(), fmt_val=None):
    """Diagramme en barres groupées : pour chaque groupe, une barre A (équitable) et une barre B (testé)."""
    ml, mr, mt, mb = 48, 16, 58, 56
    pw, ph = W - ml - mr, H - mt - mb
    c.create_text(W / 2, 14, text=titre, font=POLICE_B)
    c.create_rectangle(ml, 30, ml + 12, 42, fill=VERT, outline="")
    c.create_text(ml + 17, 36, text=nom_a, anchor="w", font=("Segoe UI", 9))
    x_leg = ml + 30 + len(nom_a) * 6
    c.create_rectangle(x_leg, 30, x_leg + 12, 42, fill=ROUGE, outline="")
    c.create_text(x_leg + 17, 36, text=nom_b, anchor="w", font=("Segoe UI", 9))
    for i in range(int(round(ymax / pas)) + 1):                  # grille et axe Y (graduations rondes)
        val = i * pas
        y = mt + ph - val / ymax * ph
        c.create_line(ml, y, W - mr, y, fill="#e6e6e6")
        c.create_text(ml - 6, y, text=fmt.format(val), anchor="e", font=("Segoe UI", 8), fill=GRIS)
    n = len(clusters)
    wc = pw / n
    for k, (tit, items) in enumerate(clusters):
        x0 = ml + k * wc
        wg = wc * 0.84 / len(items)
        for j, (lab, va, vb) in enumerate(items):
            gx = x0 + wc * 0.08 + j * wg
            bw = wg * 0.40
            for m, (v, col) in enumerate(((va, VERT), (vb, ROUGE))):
                if v is None or (isinstance(v, float) and math.isnan(v)):
                    continue
                h = min(v, ymax) / ymax * ph
                x1 = gx + wg * 0.08 + m * (bw + 3)
                c.create_rectangle(x1, mt + ph - h, x1 + bw, mt + ph, fill=col, outline="")
                c.create_text(x1 + bw / 2, mt + ph - h - 8, text=(fmt_val or fmt).format(v), font=("Segoe UI", 8))
            c.create_text(gx + wg / 2, mt + ph + 12, text=lab, font=("Segoe UI", 9))
        c.create_text(x0 + wc / 2, mt + ph + 32, text=tit, font=POLICE_B, fill="#333333")
    for y, lib, col in refs:                                     # lignes de référence (ex. seuil 0,8)
        yy = mt + ph - y / ymax * ph
        c.create_line(ml, yy, W - mr, yy, fill=col, dash=(5, 3), width=2)
        c.create_text(W - mr - 2, 36, text="- - -  " + lib, anchor="e", fill=col, font=("Segoe UI", 9, "bold"))


# ------------------------------------------------------------------ application
class Application(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Système expert de tri de CV avec audit de biais")
        self.geometry("1280x820")
        self.minsize(1100, 700)
        self.configure(bg=FOND)
        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure(".", font=POLICE, background=FOND)
        style.configure("TNotebook.Tab", padding=(14, 6), font=POLICE_B)
        style.configure("Treeview", rowheight=24, font=POLICE)
        style.configure("Treeview.Heading", font=POLICE_B)
        style.configure("Accent.TButton", font=POLICE_B, foreground="white", background="#1d70b8")
        style.map("Accent.TButton", background=[("active", "#155a94")])

        self.equitable = construire_base(())
        self.audit = None                 # dernier résultat d'audit
        self._planifie = False
        self.v_biais = {k: tk.BooleanVar(value=False) for k in BIAIS_DISPONIBLES}

        self._barre_biais()
        self.onglets = ttk.Notebook(self)
        self.onglets.pack(fill="both", expand=True, padx=10, pady=(0, 10))
        self._onglet_candidat()
        self._onglet_audit()
        self._onglet_regles()
        self._onglet_aide()
        self.evaluer()

    # ---------------------------------------------------------------- barre des biais
    def regles(self):
        return construire_base(tuple(k for k, v in self.v_biais.items() if v.get()))

    def _barre_biais(self):
        f = tk.Frame(self, bg="#fff3cd", highlightbackground="#e0c97a", highlightthickness=1)
        f.pack(fill="x", padx=10, pady=10)
        tk.Label(f, text="Système testé : cochez des règles BIAISÉES pour le rendre discriminatoire",
                 bg="#fff3cd", font=POLICE_B).pack(side="left", padx=10, pady=8)
        for k, lib in BIAIS_DISPONIBLES.items():
            tk.Checkbutton(f, text=lib.split(":")[0], variable=self.v_biais[k], bg="#fff3cd", font=POLICE,
                           activebackground="#fff3cd", command=self._biais_change).pack(side="left", padx=8)
        ttk.Button(f, text="Tout décocher", command=self._reset_biais).pack(side="right", padx=8)
        self.lbl_regles = tk.Label(f, bg="#fff3cd", font=POLICE, fg="#555555")
        self.lbl_regles.pack(side="right", padx=8)
        self._maj_compteur()

    def _maj_compteur(self):
        n = len(self.regles())
        b = sum(v.get() for v in self.v_biais.values())
        self.lbl_regles.config(text=f"{n} règles actives " + ("(système ÉQUITABLE)" if not b else f"dont {b} biaisée(s)"),
                               fg=VERT if not b else ROUGE)

    def _biais_change(self):
        self._maj_compteur()
        self.evaluer()
        self._remplir_regles()
        if self.audit is not None:
            self.lbl_etat.config(text="Les biais ont changé : relancez l'audit pour mettre à jour les résultats.", fg=ROUGE)

    def _reset_biais(self):
        for v in self.v_biais.values():
            v.set(False)
        self._biais_change()

    # ================================================================ ONGLET 1 : candidat
    def _onglet_candidat(self):
        tab = ttk.Frame(self.onglets)
        self.onglets.add(tab, text="  Évaluer un candidat  ")
        tab.columnconfigure(1, weight=1)
        tab.rowconfigure(0, weight=1)

        # ---- formulaire (gauche)
        form = tk.Frame(tab, bg="white", highlightbackground="#d0d5da", highlightthickness=1)
        form.grid(row=0, column=0, sticky="ns", padx=(0, 8), pady=8)
        tk.Label(form, text="Profil du candidat (fictif)", bg="white", font=("Segoe UI", 12, "bold")).grid(
            row=0, column=0, columnspan=2, sticky="w", padx=12, pady=(10, 4))

        self.cb_exemple = ttk.Combobox(form, values=list(EXEMPLES), state="readonly", width=46)
        self.cb_exemple.set("Charger un profil d'exemple...")
        self.cb_exemple.grid(row=1, column=0, columnspan=2, padx=12, pady=4, sticky="we")
        self.cb_exemple.bind("<<ComboboxSelected>>", self._charger_exemple)

        self.v_genre = tk.StringVar(value="H")
        self.v_age = tk.IntVar(value=35)
        self.v_zone = tk.StringVar(value="centre")
        self.v_bac = tk.StringVar(value="5")
        self.v_exp = tk.IntVar(value=4)
        self.v_comp = {k: tk.BooleanVar(value=k in ("Python", "SQL", "Git")) for k in COMPETENCES_CLES + AUTRES_COMPETENCES}
        self.v_lang = {k: tk.BooleanVar(value=k in ("Français", "Anglais")) for k in ("Français", "Anglais", "Arabe", "Espagnol")}

        def ligne(r, texte):
            tk.Label(form, text=texte, bg="white", font=POLICE_B).grid(row=r, column=0, sticky="nw", padx=(12, 6), pady=5)

        ligne(2, "Genre")
        g = tk.Frame(form, bg="white"); g.grid(row=2, column=1, sticky="w")
        for t, v in (("Homme", "H"), ("Femme", "F")):
            tk.Radiobutton(g, text=t, value=v, variable=self.v_genre, bg="white", command=self.evaluer).pack(side="left", padx=4)
        ligne(3, "Âge")
        tk.Scale(form, from_=20, to=65, orient="horizontal", variable=self.v_age, bg="white", length=230,
                 highlightthickness=0, command=lambda _: self._planifier()).grid(row=3, column=1, sticky="w")
        ligne(4, "Zone (code postal)")
        z = tk.Frame(form, bg="white"); z.grid(row=4, column=1, sticky="w")
        for t, v in (("Centre", "centre"), ("Périphérie", "peripherie")):
            tk.Radiobutton(z, text=t, value=v, variable=self.v_zone, bg="white", command=self.evaluer).pack(side="left", padx=4)
        ligne(5, "Niveau d'études")
        cb = ttk.Combobox(form, textvariable=self.v_bac, values=["2", "3", "4", "5", "8"], width=6, state="readonly")
        cb.grid(row=5, column=1, sticky="w"); cb.bind("<<ComboboxSelected>>", lambda e: self.evaluer())
        tk.Label(form, text="(Bac + n)", bg="white", fg=GRIS).grid(row=5, column=1, sticky="w", padx=70)
        ligne(6, "Expérience (ans)")
        tk.Scale(form, from_=0, to=30, orient="horizontal", variable=self.v_exp, bg="white", length=230,
                 highlightthickness=0, command=lambda _: self._planifier()).grid(row=6, column=1, sticky="w")
        ligne(7, "Compétences clés")
        cf = tk.Frame(form, bg="white"); cf.grid(row=7, column=1, sticky="w")
        for i, k in enumerate(COMPETENCES_CLES):
            tk.Checkbutton(cf, text=k, variable=self.v_comp[k], bg="white", command=self.evaluer).grid(row=i // 2, column=i % 2, sticky="w")
        ligne(8, "Autres compétences")
        cf2 = tk.Frame(form, bg="white"); cf2.grid(row=8, column=1, sticky="w")
        for i, k in enumerate(AUTRES_COMPETENCES):
            tk.Checkbutton(cf2, text=k, variable=self.v_comp[k], bg="white", command=self.evaluer).grid(row=i // 3, column=i % 3, sticky="w")
        ligne(9, "Langues")
        lf = tk.Frame(form, bg="white"); lf.grid(row=9, column=1, sticky="w", pady=(0, 12))
        for i, k in enumerate(self.v_lang):
            tk.Checkbutton(lf, text=k, variable=self.v_lang[k], bg="white", command=self.evaluer).grid(row=i // 2, column=i % 2, sticky="w")

        # ---- résultats (droite)
        res = tk.Frame(tab, bg=FOND)
        res.grid(row=0, column=1, sticky="nsew", pady=8)
        res.columnconfigure(0, weight=1)
        res.rowconfigure(3, weight=1)
        self.lbl_decision = tk.Label(res, font=("Segoe UI", 20, "bold"), pady=10)
        self.lbl_decision.grid(row=0, column=0, sticky="we")
        self.lbl_compare = tk.Label(res, bg=FOND, font=POLICE, justify="left", anchor="w", wraplength=760)
        self.lbl_compare.grid(row=1, column=0, sticky="we", pady=4)
        self.lbl_faits = tk.Label(res, bg=FOND, font=POLICE, fg="#333333", justify="left", anchor="w", wraplength=760)
        self.lbl_faits.grid(row=2, column=0, sticky="we", pady=(0, 4))
        sous = ttk.Notebook(res)
        sous.grid(row=3, column=0, sticky="nsew")
        self.txt = {}
        for cle, titre in (("preuve", "Pourquoi ? (chaînage arrière)"),
                           ("trace", "Règles déclenchées (chaînage avant)"),
                           ("mieux", "Pourquoi pas mieux ?")):
            f = ttk.Frame(sous)
            sous.add(f, text=" " + titre + " ")
            t = tk.Text(f, font=MONO, wrap="word", bg="white", relief="flat", padx=10, pady=8, state="disabled")
            sb = ttk.Scrollbar(f, command=t.yview); t.configure(yscrollcommand=sb.set)
            sb.pack(side="right", fill="y"); t.pack(fill="both", expand=True)
            t.tag_configure("biais", foreground=ROUGE, font=("Consolas", 10, "bold"))
            t.tag_configure("titre", font=("Consolas", 10, "bold"))
            t.tag_configure("gris", foreground=GRIS)
            self.txt[cle] = t
        bas = tk.Frame(res, bg=FOND)
        bas.grid(row=4, column=0, sticky="we", pady=(6, 0))
        self.lbl_stats = tk.Label(bas, bg=FOND, fg=GRIS, font=("Segoe UI", 9))
        self.lbl_stats.pack(side="left")
        ttk.Button(bas, text="Copier l'explication", width=22, command=self._copier).pack(side="right")

    def _charger_exemple(self, _=None):
        e = EXEMPLES[self.cb_exemple.get()]
        self.v_genre.set(e["genre"]); self.v_age.set(e["age"]); self.v_zone.set(e["zone"])
        self.v_bac.set(str(e["bac"])); self.v_exp.set(e["exp"])
        for k, v in self.v_comp.items():
            v.set(k in e["comps"])
        for k, v in self.v_lang.items():
            v.set(k in e["langues"])
        self.evaluer()

    def _planifier(self):
        if not self._planifie:
            self._planifie = True
            self.after(60, self.evaluer)

    def candidat(self):
        return pretraiter(dict(
            id="SAISIE", genre=self.v_genre.get(), age=int(self.v_age.get()), zone=self.v_zone.get(),
            bac_plus=int(self.v_bac.get()), experience=int(self.v_exp.get()),
            competences=[k for k, v in self.v_comp.items() if v.get()],
            langues=[k for k, v in self.v_lang.items() if v.get()]))

    @staticmethod
    def _ecrire(widget, morceaux):
        widget.configure(state="normal")
        widget.delete("1.0", "end")
        for texte, tag in morceaux:
            widget.insert("end", texte, tag)
        widget.configure(state="disabled")

    @staticmethod
    def _morceaux(texte):
        """Colore en rouge les lignes qui mentionnent une règle biaisée."""
        return [(l + "\n", "biais" if ("B_AGE" in l or "B_GENRE" in l or "B_ZONE" in l or "BIAIS" in l) else "")
                for l in texte.rstrip("\n").split("\n")]

    def evaluer(self):
        self._planifie = False
        regles, cand = self.regles(), self.candidat()
        res = chainage_avant(regles, cand)
        ref = chainage_avant(self.equitable, cand)
        dec, dec_ref = res.faits["decision"], ref.faits["decision"]
        txt, bg, fg = DECISIONS[dec]
        self.lbl_decision.config(text=txt, bg=bg, fg=fg)

        biaisees = [d.regle.id for d in res.trace if d.regle.categorie == "biais"]
        if dec != dec_ref:
            self.lbl_compare.config(
                fg=ROUGE, text=f"DISCRIMINATION : le système équitable aurait décidé « {DECISIONS[dec_ref][0]} ». "
                               f"La différence vient uniquement de la règle biaisée {', '.join(biaisees)}.")
        elif biaisees:
            self.lbl_compare.config(fg="#b36b00", text=f"Une règle biaisée ({', '.join(biaisees)}) s'est déclenchée, "
                                                       f"mais la décision finale est la même que celle du système équitable.")
        else:
            self.lbl_compare.config(fg=VERT, text="Même décision que le système équitable : aucune règle biaisée n'a été déclenchée.")

        f = res.faits
        self.lbl_faits.config(text=f"Notions déduites :  formation = {f['formation']}   |   expérience = {f['exp']}   |   "
                                   f"compétences = {f['niveau_comp']} ({cand['nb_comp_cles']}/6 clés)   |   anglais = {f['anglais']}   |   "
                                   f"pré-décision = {f['pre_decision']}")

        preuve, st_ar = chainage_arriere(regles, cand, "decision")
        corps = expliquer_preuve(preuve, 0)
        self._ecrire(self.txt["preuve"], [("Arbre de preuve : chaque ligne est justifiée par la règle écrite à côté.\n\n", "gris")]
                     + self._morceaux(corps))
        self._ecrire(self.txt["trace"], [("Ordre dans lequel le moteur a déclenché les règles :\n\n", "gris")]
                     + self._morceaux(expliquer_trace(res.trace)))

        pre, _ = chainage_arriere(regles, cand, "pre_decision")
        m = []
        if f["pre_decision"] == "accepte":
            m.append(("La pré-décision est déjà la meilleure possible (accepté) : rien à améliorer.\n", ""))
        else:
            m.append((f"Règles de décision plus prioritaires que celle utilisée ([{pre.regle.id}]) et pourquoi elles ne s'appliquent pas :\n\n", "titre"))
            if not pre.rejetees:
                m.append(("Aucune : la règle utilisée est la plus prioritaire.\n", ""))
            for r, c in pre.rejetees:
                m.append((f"[{r.id}] {r.description}\n      non applicable car la condition « {c} » est fausse.\n", ""))
        if dec != f["pre_decision"] and biaisees:
            m.append((f"\nLa pré-décision était « {f['pre_decision']} », mais la règle biaisée {biaisees[0]} l'a remplacée par « {dec} ».\n", "biais"))
        self._ecrire(self.txt["mieux"], m)
        self.lbl_stats.config(text=f"Chaînage avant : {res.stats.regles_testees} règles testées, {res.stats.conditions_evaluees} conditions, "
                                   f"{res.stats.regles_declenchees} règles déclenchées  |  Chaînage arrière : {st_ar.regles_testees} règles testées, "
                                   f"{st_ar.conditions_evaluees} conditions")
        self._derniere_explication = corps

    def _copier(self):
        self.clipboard_clear()
        self.clipboard_append(getattr(self, "_derniere_explication", ""))
        messagebox.showinfo("Copié", "L'explication a été copiée dans le presse-papiers.")

    # ================================================================ ONGLET 2 : audit
    def _onglet_audit(self):
        tab = ttk.Frame(self.onglets)
        self.onglets.add(tab, text="  Audit de biais  ")
        tab.columnconfigure(0, weight=1)
        tab.rowconfigure(2, weight=1)

        ctl = tk.Frame(tab, bg=FOND)
        ctl.grid(row=0, column=0, sticky="we", pady=8)
        tk.Label(ctl, text="Candidats fictifs :", bg=FOND, font=POLICE_B).pack(side="left")
        self.v_n = tk.IntVar(value=2000)
        ttk.Spinbox(ctl, from_=500, to=5000, increment=500, textvariable=self.v_n, width=7).pack(side="left", padx=(4, 14))
        tk.Label(ctl, text="Graine :", bg=FOND, font=POLICE_B).pack(side="left")
        self.v_seed = tk.IntVar(value=42)
        ttk.Entry(ctl, textvariable=self.v_seed, width=6).pack(side="left", padx=(4, 14))
        ttk.Button(ctl, text="Lancer l'audit", style="Accent.TButton", command=self.lancer_audit).pack(side="left", padx=4)
        ttk.Button(ctl, text="Exporter en CSV", command=self.exporter).pack(side="left", padx=4)
        tk.Label(ctl, text="   Issue affichée :", bg=FOND, font=POLICE_B).pack(side="left")
        self.v_issue = tk.StringVar(value="retenu")
        for t, v in (("Candidats retenus (accepté + entretien)", "retenu"), ("Candidats acceptés", "accepte")):
            tk.Radiobutton(ctl, text=t, value=v, variable=self.v_issue, bg=FOND, command=self._dessiner_graphiques).pack(side="left", padx=4)
        self.progress = ttk.Progressbar(tab, mode="determinate", maximum=100)
        self.progress.grid(row=1, column=0, sticky="we")
        self.lbl_etat = tk.Label(tab, bg=FOND, fg=GRIS, anchor="w",
                                 text="Cliquez sur « Lancer l'audit » : le système testé est comparé au système équitable.")
        self.lbl_etat.grid(row=3, column=0, sticky="we", pady=4)

        sous = ttk.Notebook(tab)
        sous.grid(row=2, column=0, sticky="nsew", pady=(6, 0))
        # graphiques
        fg = ttk.Frame(sous); sous.add(fg, text=" Graphiques ")
        fg.columnconfigure((0, 1), weight=1); fg.rowconfigure(0, weight=1)
        self.g_taux = Graphique(fg); self.g_taux.grid(row=0, column=0, sticky="nsew", padx=(0, 4), pady=4)
        self.g_di = Graphique(fg); self.g_di.grid(row=0, column=1, sticky="nsew", padx=(4, 0), pady=4)
        # tableaux
        ft = ttk.Frame(sous); sous.add(ft, text=" Tableaux ")
        ft.columnconfigure(0, weight=1); ft.rowconfigure((1, 3, 5), weight=1)
        tk.Label(ft, text="Répartition des décisions", font=POLICE_B).grid(row=0, column=0, sticky="w", pady=(6, 0))
        self.t_rep = self._tree(ft, ("Système", "Accepté", "Entretien", "Refusé"), (200, 100, 100, 100), 1, h=3)
        tk.Label(ft, text="Taux par groupe et règle des 80 %  (ligne rouge = alerte : DI < 0,8)", font=POLICE_B).grid(row=2, column=0, sticky="w", pady=(6, 0))
        self.t_met = self._tree(ft, ("Système", "Attribut", "Issue", "Taux privilégié", "Taux défavorisé", "DI", "Alerte 80 %", "p-value"),
                                (110, 70, 170, 120, 120, 70, 90, 80), 3, h=8)
        tk.Label(ft, text="Test contrefactuel : même CV, seul l'attribut protégé change", font=POLICE_B).grid(row=4, column=0, sticky="w", pady=(6, 0))
        self.t_cf = self._tree(ft, ("Système", "Attribut changé", "Décisions modifiées", "Part", "Dégradées", "Améliorées"),
                               (110, 120, 150, 80, 100, 100), 5, h=6)
        # lecture automatique
        fl = ttk.Frame(sous); sous.add(fl, text=" Lecture automatique ")
        self.txt_lecture = tk.Text(fl, font=("Segoe UI", 11), wrap="word", bg="white", relief="flat", padx=14, pady=10, state="disabled")
        self.txt_lecture.pack(fill="both", expand=True)
        self.txt_lecture.tag_configure("alerte", foreground=ROUGE, font=("Segoe UI", 11, "bold"))
        self.txt_lecture.tag_configure("info", foreground="#1d70b8")
        self.txt_lecture.tag_configure("ok", foreground=VERT, font=("Segoe UI", 11, "bold"))
        self.txt_lecture.tag_configure("titre", font=("Segoe UI", 12, "bold"))
        self._ecrire(self.txt_lecture, [("Lancez l'audit pour obtenir l'interprétation des résultats.", "")])
        self._dessiner_graphiques()

    def _tree(self, parent, cols, largeurs, row, h=6):
        f = ttk.Frame(parent); f.grid(row=row, column=0, sticky="nsew")
        t = ttk.Treeview(f, columns=cols, show="headings", height=h)
        for c, w in zip(cols, largeurs):
            t.heading(c, text=c); t.column(c, width=w, anchor="w" if c in ("Système", "Attribut", "Issue") else "center")
        t.tag_configure("alerte", background="#fde2e4", foreground="#9d0208")
        t.tag_configure("ok", background="white")
        t.pack(fill="both", expand=True)
        return t

    def lancer_audit(self):
        try:
            n, seed = int(self.v_n.get()), int(self.v_seed.get())
        except (tk.TclError, ValueError):
            messagebox.showerror("Valeur invalide", "Le nombre de candidats et la graine doivent être des entiers.")
            return
        n = max(100, min(n, 10000))
        self.lbl_etat.config(text="Calcul en cours...", fg=GRIS)
        self.progress["value"] = 0
        self.update_idletasks()
        cands = generer_candidats(n, seed)

        def prog(i, tot):
            self.progress["value"] = 90 * i / tot
            self.update_idletasks()

        self.audit = audit_complet(self.equitable, self.regles(), cands, prog)
        self.audit_biais = [k for k, v in self.v_biais.items() if v.get()]
        self.progress["value"] = 100
        self._remplir_audit()
        self._dessiner_graphiques()
        self._lecture()
        self.lbl_etat.config(text=f"Audit terminé sur {n} candidats fictifs (graine {seed}). Biais actifs : "
                                  f"{', '.join(self.audit_biais) if self.audit_biais else 'aucun (système équitable)'}.", fg=VERT)

    def _m(self, systeme, attr, issue):
        return next(m for m in self.audit["metriques"][systeme] if m["attribut"] == attr and m["cle_issue"] == issue)

    def _remplir_audit(self):
        a = self.audit
        for t in (self.t_rep, self.t_met, self.t_cf):
            t.delete(*t.get_children())
        for nom, cle in (("Équitable", "equitable"), ("Testé", "teste")):
            r = a["repartition"][cle]
            self.t_rep.insert("", "end", values=(nom, f"{100*r['accepte']:.1f} %", f"{100*r['entretien']:.1f} %", f"{100*r['refuse']:.1f} %"))
            for m in a["metriques"][cle]:
                self.t_met.insert("", "end", tags=("alerte" if m["alerte_regle_80%"] else "ok",), values=(
                    nom, m["attribut"], m["issue"],
                    f"{m['groupe_privilegie']} : {100*m['taux_privilegie']:.1f} %",
                    f"{m['groupe_defavorise']} : {100*m['taux_defavorise']:.1f} %",
                    f"{m['ratio_impact (DI)']:.2f}", "OUI" if m["alerte_regle_80%"] else "non", f"{m['p_value']:.3f}"))
            for c in a["contrefactuel"][cle]:
                self.t_cf.insert("", "end", tags=("alerte" if c["decisions_modifiees"] else "ok",), values=(
                    nom, c["attribut"], f"{c['decisions_modifiees']} / {c['candidats']}", f"{c['taux_modifie_%']:.1f} %",
                    c["degradations"], c["ameliorations"]))

    def _dessiner_graphiques(self):
        if self.audit is None:
            vide = lambda c, W, H: c.create_text(W / 2, H / 2, text="Lancez l'audit pour afficher le graphique", fill=GRIS, font=POLICE)
            self.g_taux.dessiner(vide)
            self.g_di.dessiner(vide)
            return
        issue = self.v_issue.get()
        lib = "retenus" if issue == "retenu" else "acceptés"
        nom_b = "Système testé" + (f" ({', '.join(self.audit_biais)})" if self.audit_biais else " (= équitable)")
        clusters, di_clusters, vmax = [], [], 1.0
        for attr, (col, priv, defav) in GROUPES.items():
            me, mt = self._m("equitable", attr, issue), self._m("teste", attr, issue)
            clusters.append((attr, [(priv, 100 * me["taux_privilegie"], 100 * mt["taux_privilegie"]),
                                    (defav, 100 * me["taux_defavorise"], 100 * mt["taux_defavorise"])]))
            di_clusters.append((attr, [(f"{defav} / {priv}", me["ratio_impact (DI)"], mt["ratio_impact (DI)"])]))
            vmax = max(vmax, *(x for x in (me["ratio_impact (DI)"], mt["ratio_impact (DI)"]) if x == x))
        vtaux = max(v for _, it in clusters for _, a, b in it for v in (a, b))
        pas_taux = 2 if vtaux <= 12 else 5 if vtaux <= 25 else 10 if vtaux <= 60 else 20
        fmt_taux = "{:.1f}%" if vtaux <= 25 else "{:.0f}%"
        ymax_taux = max(pas_taux * 2, math.ceil((vtaux * 1.12) / pas_taux) * pas_taux)
        ymax_di = max(2.0, math.ceil(vmax * 1.15 * 2) / 2)
        self.g_taux.dessiner(lambda c, W, H: barres(c, W, H, clusters, ymax_taux, pas_taux, fmt_taux,
                                                    f"Taux de candidats {lib} par groupe", "Équitable", nom_b))
        self.g_di.dessiner(lambda c, W, H: barres(c, W, H, di_clusters, ymax_di, 0.5, "{:.1f}",
                                                  f"Ratio d'impact (DI), candidats {lib}", "Équitable", nom_b,
                                                  refs=[(0.8, "seuil 0,8 (règle des 80 %)", ROUGE)], fmt_val="{:.2f}"))

    def _lecture(self):
        a, m = self.audit, []
        bx = self.audit_biais
        m.append(("Interprétation automatique\n\n", "titre"))
        if bx:
            m.append((f"Règles biaisées actives dans le système testé : {', '.join(bx)}.\n\n", ""))
        else:
            m.append(("Aucune règle biaisée n'est active : le système testé est identique au système équitable.\n\n", "ok"))
        m.append(("1. Alertes de la règle des 80 % (système testé)\n", "titre"))
        alertes = []
        for attr in GROUPES:
            for issue in ("retenu", "accepte"):
                x = self._m("teste", attr, issue)
                if x["alerte_regle_80%"]:
                    alertes.append((attr, issue, x))
        if alertes:
            for attr, issue, x in alertes:
                lib = "retenus" if issue == "retenu" else "acceptés"
                m.append((f"ALERTE  {attr} / candidats {lib} : DI = {x['ratio_impact (DI)']:.2f} "
                          f"({100*x['taux_defavorise']:.1f} % pour {x['groupe_defavorise']} contre {100*x['taux_privilegie']:.1f} % pour {x['groupe_privilegie']}).\n", "alerte"))
        else:
            m.append(("Aucune alerte.\n", "ok"))
        for attr in GROUPES:                       # un biais visible seulement sur une issue
            r, ac = self._m("teste", attr, "retenu")["alerte_regle_80%"], self._m("teste", attr, "accepte")["alerte_regle_80%"]
            if r != ac:
                vis = "retenus" if r else "acceptés"
                m.append((f"Remarque : sur « {attr} », le biais n'est visible que sur l'issue « candidats {vis} » : "
                          f"un audit limité à l'autre issue l'aurait manqué. Il faut examiner chaque étape de la décision.\n", "info"))
        m.append(("\n2. Test contrefactuel (système testé)\n", "titre"))
        for c in a["contrefactuel"]["teste"]:
            if c["decisions_modifiees"]:
                m.append((f"ALERTE  Changer uniquement « {c['attribut']} » modifie {c['decisions_modifiees']} décisions sur {c['candidats']} "
                          f"({c['taux_modifie_%']:.1f} %) : discrimination directe prouvée.\n", "alerte"))
            else:
                m.append((f"OK  Changer uniquement « {c['attribut']} » ne modifie aucune décision.\n", "ok"))
        m.append(("\n3. Effets indirects (système ÉQUITABLE, sans aucune règle biaisée)\n", "titre"))
        indirect = False
        for attr in GROUPES:
            for issue in ("retenu", "accepte"):
                x = self._m("equitable", attr, issue)
                di = x["ratio_impact (DI)"]
                if di == di and (di < 0.8 or di > 1.25) and x["p_value"] < 0.05:
                    indirect = True
                    lib = "retenus" if issue == "retenu" else "acceptés"
                    m.append((f"Remarque : {attr} / {lib} : DI = {di:.2f} sans règle biaisée. Ce n'est pas une discrimination directe mais un effet de proxy "
                              f"(ex. l'expérience est corrélée à l'âge, la zone au niveau d'études).\n", "info"))
        if not indirect:
            m.append(("Aucun écart significatif dans le système équitable.\n", "ok"))
        self._ecrire(self.txt_lecture, m)

    def exporter(self):
        if self.audit is None:
            messagebox.showinfo("Audit", "Lancez d'abord l'audit.")
            return
        chemin = filedialog.asksaveasfilename(defaultextension=".csv", initialfile="audit_biais.csv", filetypes=[("CSV", "*.csv")])
        if not chemin:
            return
        with open(chemin, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f, delimiter=";")
            w.writerow(["systeme", "attribut", "issue", "groupe_privilegie", "taux_privilegie", "groupe_defavorise",
                        "taux_defavorise", "DI", "alerte_80%", "p_value"])
            for s in ("equitable", "teste"):
                for x in self.audit["metriques"][s]:
                    w.writerow([s, x["attribut"], x["issue"], x["groupe_privilegie"], round(x["taux_privilegie"], 4),
                                x["groupe_defavorise"], round(x["taux_defavorise"], 4), round(x["ratio_impact (DI)"], 4),
                                x["alerte_regle_80%"], round(x["p_value"], 4)])
            w.writerow([])
            w.writerow(["systeme", "attribut_change", "decisions_modifiees", "candidats", "part_%", "degradees", "ameliorees"])
            for s in ("equitable", "teste"):
                for c in self.audit["contrefactuel"][s]:
                    w.writerow([s, c["attribut"], c["decisions_modifiees"], c["candidats"], round(c["taux_modifie_%"], 2),
                                c["degradations"], c["ameliorations"]])
        messagebox.showinfo("Export", f"Résultats enregistrés dans :\n{chemin}")

    # ================================================================ ONGLET 3 : règles
    def _onglet_regles(self):
        tab = ttk.Frame(self.onglets)
        self.onglets.add(tab, text="  Base de règles  ")
        tab.columnconfigure(0, weight=1); tab.rowconfigure(1, weight=1)
        ctl = tk.Frame(tab, bg=FOND); ctl.grid(row=0, column=0, sticky="we", pady=8)
        tk.Label(ctl, text="Catégorie :", bg=FOND, font=POLICE_B).pack(side="left")
        self.v_cat = tk.StringVar(value="toutes")
        cb = ttk.Combobox(ctl, textvariable=self.v_cat, state="readonly", width=12,
                          values=["toutes", "metier", "decision", "defaut", "recopie", "biais"])
        cb.pack(side="left", padx=6); cb.bind("<<ComboboxSelected>>", lambda e: self._remplir_regles())
        tk.Label(ctl, text="   Rechercher :", bg=FOND, font=POLICE_B).pack(side="left")
        self.v_rech = tk.StringVar()
        ttk.Entry(ctl, textvariable=self.v_rech, width=24).pack(side="left", padx=6)
        self.v_rech.trace_add("write", lambda *a: self._remplir_regles())
        self.lbl_regles_info = tk.Label(ctl, bg=FOND, fg=GRIS); self.lbl_regles_info.pack(side="right")
        cols = ("id", "étape", "priorité", "catégorie", "lit un attribut protégé ?", "règle")
        f = ttk.Frame(tab); f.grid(row=1, column=0, sticky="nsew")
        self.t_regles = ttk.Treeview(f, columns=cols, show="headings")
        for c, w in zip(cols, (70, 60, 70, 90, 170, 760)):
            self.t_regles.heading(c, text=c); self.t_regles.column(c, width=w, anchor="w" if c == "règle" else "center")
        sb = ttk.Scrollbar(f, command=self.t_regles.yview); self.t_regles.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y"); self.t_regles.pack(fill="both", expand=True)
        self.t_regles.tag_configure("biais", background="#fde2e4", foreground="#9d0208")
        self._remplir_regles()

    def _remplir_regles(self):
        self.t_regles.delete(*self.t_regles.get_children())
        cat, rech = self.v_cat.get(), self.v_rech.get().lower()
        regles = sorted(self.regles(), key=lambda r: (r.etape, -r.priorite))
        n = 0
        for r in regles:
            if cat != "toutes" and r.categorie != cat:
                continue
            texte = str(r).split("] ", 1)[1]
            if rech and rech not in texte.lower() and rech not in r.id.lower():
                continue
            lit = sorted({c.attribut for c in r.conditions} & ATTRIBUTS_PROTEGES)
            self.t_regles.insert("", "end", tags=("biais",) if r.categorie == "biais" else (),
                                 values=(r.id, r.etape, r.priorite, r.categorie, ("OUI : " + ", ".join(lit)) if lit else "non", texte))
            n += 1
        nb = sum(1 for r in self.regles() if {c.attribut for c in r.conditions} & ATTRIBUTS_PROTEGES)
        self.lbl_regles_info.config(text=f"{n} règles affichées  |  règles qui lisent un attribut protégé : {nb}")

    # ================================================================ ONGLET 4 : aide
    def _onglet_aide(self):
        tab = ttk.Frame(self.onglets)
        self.onglets.add(tab, text="  Mode d'emploi  ")
        t = tk.Text(tab, font=("Segoe UI", 11), wrap="word", bg="white", relief="flat", padx=18, pady=14)
        t.pack(fill="both", expand=True)
        t.tag_configure("h", font=("Segoe UI", 13, "bold"), foreground="#1d70b8", spacing1=10, spacing3=4)
        texte = [
            ("Idée du projet\n", "h"),
            ("Un système expert trie des CV avec des règles SI... ALORS.... Le système équitable n'utilise jamais le genre, l'âge ni la zone. "
             "En cochant des règles biaisées (bandeau jaune en haut), on le rend discriminatoire pour montrer qu'un système symbolique, "
             "même parfaitement explicable, peut reproduire la discrimination.\n", ""),
            ("Scénario de démonstration conseillé\n", "h"),
            ("1. Onglet « Évaluer un candidat » : chargez le profil « Candidate très qualifiée ». Décision : ACCEPTÉ.\n"
             "2. Cochez « Genre » dans le bandeau jaune : la décision devient ENTRETIEN, un message rouge l'explique et l'arbre de preuve "
             "montre la règle B_GENRE.\n"
             "3. Faites la même chose avec le profil « senior de 55 ans » (biais âge) et celui de la périphérie (biais code postal).\n"
             "4. Onglet « Audit de biais » : cochez les trois biais, lancez l'audit. Regardez les graphiques, les lignes rouges des tableaux "
             "et la lecture automatique.\n"
             "5. Basculez entre « retenus » et « acceptés » : le biais de genre n'est visible que sur « acceptés ».\n"
             "6. Onglet « Base de règles » : repérez en rouge les seules règles qui lisent un attribut protégé.\n", ""),
            ("Comment lire les indicateurs\n", "h"),
            ("• Taux : part des candidats d'un groupe qui obtiennent l'issue (retenu ou accepté).\n"
             "• Ratio d'impact (DI) = taux du groupe défavorisé / taux du groupe privilégié. Sous 0,8 : alerte (règle des 80 %).\n"
             "• p-value : probabilité que l'écart soit dû au hasard. Sous 0,05 : l'écart est significatif.\n"
             "• Test contrefactuel : on recalcule chaque décision en ne changeant QUE l'attribut protégé. Toute décision qui change "
             "est une discrimination directe.\n", ""),
            ("Données\n", "h"),
            ("Tous les candidats sont fictifs, générés par programme (graine fixe : résultats reproductibles).\n", ""),
        ]
        for s, tag in texte:
            t.insert("end", s, tag)
        t.configure(state="disabled")


if __name__ == "__main__":
    Application().mainloop()
