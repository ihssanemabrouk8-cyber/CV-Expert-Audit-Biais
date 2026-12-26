'use strict';
/* CV Expert : interface du système expert de tri de CV avec audit de biais.
   Aucune bibliothèque externe : tout est écrit en JavaScript natif. */

// ---------------------------------------------------------------- utilitaires
const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const esc = s => String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const fr = (x, d = 2) => x == null ? '–' : x.toLocaleString('fr-FR', { minimumFractionDigits: d, maximumFractionDigits: d });
const pct = (x, d = 1) => x == null ? '–' : fr(100 * x, d) + ' %';
const virgule = t => String(t).replace(/(\d)\.(\d)/g, '$1,$2');
const debounce = (fn, ms) => { let t; return (...a) => { clearTimeout(t); t = setTimeout(() => fn(...a), ms); }; };

const ICONS = {
  user: '<path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"/><circle cx="12" cy="7" r="4"/>',
  chart: '<line x1="12" y1="20" x2="12" y2="10"/><line x1="18" y1="20" x2="18" y2="4"/><line x1="6" y1="20" x2="6" y2="16"/>',
  list: '<line x1="8" y1="6" x2="21" y2="6"/><line x1="8" y1="12" x2="21" y2="12"/><line x1="8" y1="18" x2="21" y2="18"/><line x1="3" y1="6" x2="3.01" y2="6"/><line x1="3" y1="12" x2="3.01" y2="12"/><line x1="3" y1="18" x2="3.01" y2="18"/>',
  help: '<circle cx="12" cy="12" r="10"/><path d="M9.09 9a3 3 0 0 1 5.83 1c0 2-3 3-3 3"/><line x1="12" y1="17" x2="12.01" y2="17"/>',
  check: '<path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"/><polyline points="22 4 12 14.01 9 11.01"/>',
  x: '<circle cx="12" cy="12" r="10"/><line x1="15" y1="9" x2="9" y2="15"/><line x1="9" y1="9" x2="15" y2="15"/>',
  clock: '<circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/>',
  alert: '<path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/>',
  info: '<circle cx="12" cy="12" r="10"/><line x1="12" y1="16" x2="12" y2="12"/><line x1="12" y1="8" x2="12.01" y2="8"/>',
  download: '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" y1="15" x2="12" y2="3"/>',
  home: '<path d="M3 9l9-7 9 7v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/><polyline points="9 22 9 12 15 12 15 22"/>',
  scale: '<path d="M12 3v18M5 21h14M3 7h18"/><path d="M6 7l-3 7a3 3 0 0 0 6 0zM18 7l-3 7a3 3 0 0 0 6 0z"/>',
  play: '<polygon points="5 3 19 12 5 21 5 3"/>',
  sun: '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M6.34 17.66l-1.41 1.41M19.07 4.93l-1.41 1.41"/>',
  moon: '<path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"/>',
  print: '<polyline points="6 9 6 2 18 2 18 9"/><path d="M6 18H4a2 2 0 0 1-2-2v-5a2 2 0 0 1 2-2h16a2 2 0 0 1 2 2v5a2 2 0 0 1-2 2h-2"/><rect x="6" y="14" width="12" height="8"/>',
  copy: '<rect x="9" y="9" width="13" height="13" rx="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/>',
  users: '<path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M23 21v-2a4 4 0 0 0-3-3.87M16 3.13a4 4 0 0 1 0 7.75"/>',
  swap: '<polyline points="17 1 21 5 17 9"/><path d="M3 11V9a4 4 0 0 1 4-4h14"/><polyline points="7 23 3 19 7 15"/><path d="M21 13v2a4 4 0 0 1-4 4H3"/>',
  shield: '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/>',
};
const ico = n => `<svg class="ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">${ICONS[n]}</svg>`;

async function api(chemin, corps) {
  let r;
  try {
    r = await fetch(chemin, corps === undefined ? {} : { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(corps) });
  } catch (e) { throw new Error("Serveur injoignable : relancez « python app.py »."); }
  const j = await r.json();
  if (!r.ok) throw new Error(j.erreur || 'Erreur');
  return j;
}
let toastTimer;
function toast(msg, erreur = false) {
  const t = $('#toast'); t.textContent = msg; t.className = 'toast on' + (erreur ? ' err' : '');
  clearTimeout(toastTimer); toastTimer = setTimeout(() => t.classList.remove('on'), 3500);
}

// ---------------------------------------------------------------- thème, infobulles, statut serveur
function appliquerTheme(t) {
  document.documentElement.dataset.theme = t;
  try { localStorage.setItem('cvx-theme', t); } catch (e) { /* ignoré */ }
  $('#btn-theme').innerHTML = ico(t === 'dark' ? 'sun' : 'moon');
}
function initTheme() {
  appliquerTheme(document.documentElement.dataset.theme || 'light');
  $('#btn-theme').onclick = () => { appliquerTheme(document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark'); if (S.audit) rendreAudit(); };
}
function initTips() {
  const tip = $('#tip');
  document.addEventListener('mousemove', e => {
    const t = e.target.closest && e.target.closest('[data-tip]');
    if (!t) return tip.classList.remove('on');
    tip.textContent = t.dataset.tip; tip.classList.add('on');
    tip.style.left = Math.min(e.clientX + 14, innerWidth - 270) + 'px'; tip.style.top = (e.clientY + 16) + 'px';
  });
  document.addEventListener('mouseleave', () => tip.classList.remove('on'));
}
async function verifierServeur() {
  const st = $('#status');
  try { await fetch('/api/sante', { cache: 'no-store' }); st.classList.remove('off'); st.lastElementChild.textContent = 'Serveur actif'; }
  catch (e) { st.classList.add('off'); st.lastElementChild.textContent = 'Serveur arrêté'; }
}

// ---------------------------------------------------------------- état
const DEC = { accepte: { l: 'Accepté', i: 'check' }, entretien: { l: 'Entretien', i: 'clock' }, refuse: { l: 'Refusé', i: 'x' } };
const ETAPES = { 1: 'Règles métier', 2: 'Décision', 3: 'Par défaut', 4: 'Finalisation' };
const CATS = { metier: 'Métier', decision: 'Décision', defaut: 'Par défaut', recopie: 'Recopie', biais: 'Biais' };
const LIBELLE_BIAIS = { age: 'Âge', genre: 'Genre', zone: 'Code postal' };
const PAGES = {
  accueil: { titre: 'Accueil', sous: "Présentation de l'application et aperçu en direct", icone: 'home' },
  evaluer: { titre: 'Évaluer un candidat', sous: 'Décision, explication et comparaison avec le système équitable', icone: 'user' },
  audit: { titre: 'Audit de biais', sous: 'Mesurer la discrimination : règle des 80 % et test contrefactuel', icone: 'chart' },
  regles: { titre: 'Base de règles', sous: 'Les connaissances du système expert', icone: 'list' },
  ethique: { titre: 'Éthique & AI Act', sous: 'Conformité réglementaire : ce que le projet couvre et ce qui manque', icone: 'scale' },
  aide: { titre: "Mode d'emploi", sous: 'Scénario de démonstration et lecture des indicateurs', icone: 'help' },
};
const S = {
  cfg: null, biais: new Set(), issue: 'retenu', audit: null, auditAJour: false, regles: null, reqEval: 0, reqAudit: 0, preset: null,
  cand: { genre: 'H', age: 35, zone: 'centre', bac_plus: 5, experience: 4, competences: new Set(['Python', 'SQL', 'Git']), langues: new Set(['Français', 'Anglais']) },
};
const biaisListe = () => Object.keys(S.cfg.biais).filter(k => S.biais.has(k));

// ---------------------------------------------------------------- navigation
function construireNav() {
  $('#nav').innerHTML = Object.entries(PAGES).map(([id, p]) => `<a href="#${id}" data-page="${id}">${ico(p.icone)}<span>${p.titre}</span></a>`).join('');
}
function route() {
  const id = PAGES[location.hash.slice(1)] ? location.hash.slice(1) : 'accueil';
  $$('.page').forEach(p => p.classList.toggle('active', p.id === 'page-' + id));
  $$('#nav a').forEach(a => a.classList.toggle('active', a.dataset.page === id));
  $('#page-title').textContent = PAGES[id].titre; $('#page-sub').textContent = PAGES[id].sous;
  document.title = PAGES[id].titre + ' · CV Expert';
  if (id === 'audit' && !S.auditAJour) lancerAudit();
  if (id === 'regles') chargerRegles();
  if (id === 'accueil') rendreAccueil();
  if (id === 'ethique') rendreEthique();
  window.scrollTo(0, 0);
}

// ---------------------------------------------------------------- interrupteurs de biais
function construireInterrupteurs() {
  $('#switches').innerHTML = Object.keys(S.cfg.biais).map(k => `
    <label class="switch" title="${esc(S.cfg.biais[k])}"><input type="checkbox" data-b="${k}"><span class="track"></span>${LIBELLE_BIAIS[k] || k}</label>`).join('');
  $('#switches').addEventListener('change', e => {
    const k = e.target.dataset.b; if (!k) return;
    e.target.checked ? S.biais.add(k) : S.biais.delete(k);
    biaisChange();
  });
  $('#btn-reset').onclick = () => { S.biais.clear(); $$('#switches input').forEach(i => i.checked = false); biaisChange(); };
  majPill();
}
function majPill() {
  const n = S.biais.size, p = $('#sys-pill');
  p.className = 'pill' + (n ? ' bad' : '');
  p.textContent = n ? `${n} biais actif${n > 1 ? 's' : ''} · ${S.cfg.nb_regles_base + n} règles` : `Équitable · ${S.cfg.nb_regles_base} règles`;
}
const auditDiff = debounce(() => { if ((location.hash.slice(1)) === 'audit') lancerAudit(); }, 250);
function biaisChange() {
  majPill(); S.auditAJour = false; S.regles = null;
  evaluer(); auditDiff();
  if (location.hash.slice(1) === 'regles') chargerRegles();
}

// ---------------------------------------------------------------- formulaire candidat
function seg(el, options, courant, onChange) {
  el.innerHTML = options.map(o => `<button type="button" data-v="${o.v}" class="${o.v === courant ? 'on' : ''}">${o.l}</button>`).join('');
  el.onclick = e => { const b = e.target.closest('button'); if (!b) return; onChange(b.dataset.v); };
}
function chips(el, liste, ensemble, cle) {
  el.innerHTML = liste.map(v => `<button type="button" class="chip ${cle ? 'key' : ''} ${ensemble.has(v) ? 'on' : ''}" data-v="${esc(v)}">${esc(v)}</button>`).join('');
  el.onclick = e => {
    const b = e.target.closest('button'); if (!b) return;
    ensemble.has(b.dataset.v) ? ensemble.delete(b.dataset.v) : ensemble.add(b.dataset.v);
    b.classList.toggle('on'); modif();
  };
}
function modif() { S.preset = null; majPresets(); debEval(); }
function construireFormulaire() {
  const c = S.cand;
  $('#in-bac').innerHTML = S.cfg.niveaux.map(n => `<option value="${n}">Bac + ${n}</option>`).join('');
  $('#in-age').oninput = e => { c.age = +e.target.value; $('#out-age').textContent = c.age + ' ans'; modif(); };
  $('#in-exp').oninput = e => { c.experience = +e.target.value; $('#out-exp').textContent = c.experience + (c.experience > 1 ? ' ans' : ' an'); modif(); };
  $('#in-bac').onchange = e => { c.bac_plus = +e.target.value; modif(); };
  $('#presets').innerHTML = S.cfg.exemples.map(x => `<button type="button" class="preset" data-id="${x.id}"><b>${esc(x.titre)}</b><span>${esc(x.detail)}</span></button>`).join('');
  $('#presets').onclick = e => {
    const b = e.target.closest('.preset'); if (!b) return;
    const ex = S.cfg.exemples.find(x => x.id === b.dataset.id), p = ex.profil;
    Object.assign(c, { genre: p.genre, age: p.age, zone: p.zone, bac_plus: p.bac_plus, experience: p.experience, competences: new Set(p.competences), langues: new Set(p.langues) });
    S.preset = ex.id; synchroniser(); majPresets(); evaluer();
  };
  synchroniser();
}
function majPresets() { $$('.preset').forEach(b => b.classList.toggle('sel', b.dataset.id === S.preset)); }
function synchroniser() {
  const c = S.cand;
  seg($('#seg-genre'), [{ v: 'H', l: 'Homme' }, { v: 'F', l: 'Femme' }], c.genre, v => { c.genre = v; synchroniser(); modif(); });
  seg($('#seg-zone'), [{ v: 'centre', l: 'Centre' }, { v: 'peripherie', l: 'Périphérie' }], c.zone, v => { c.zone = v; synchroniser(); modif(); });
  $('#in-age').value = c.age; $('#out-age').textContent = c.age + ' ans';
  $('#in-exp').value = c.experience; $('#out-exp').textContent = c.experience + (c.experience > 1 ? ' ans' : ' an');
  $('#in-bac').value = c.bac_plus;
  chips($('#chips-cles'), S.cfg.competences_cles, c.competences, true);
  chips($('#chips-autres'), S.cfg.autres_competences, c.competences, false);
  chips($('#chips-langues'), S.cfg.langues, c.langues, false);
}

// ---------------------------------------------------------------- évaluation d'un candidat
const debEval = debounce(() => evaluer(), 70);
async function evaluer() {
  const id = ++S.reqEval, c = S.cand;
  try {
    const r = await api('/api/evaluer', {
      biais: biaisListe(),
      candidat: { genre: c.genre, age: c.age, zone: c.zone, bac_plus: c.bac_plus, experience: c.experience, competences: [...c.competences], langues: [...c.langues] },
    });
    if (id === S.reqEval) rendreEval(r);
  } catch (e) { toast(e.message, true); }
}
const fmtVal = v => Array.isArray(v) ? v.join(', ') : String(v);
function noeud(n) {
  const b = n.regle && n.regle.categorie === 'biais';
  let h = `<li><div class="node ${b ? 'bias' : ''}"><span class="attr">${esc(n.attribut)}</span><span class="eq">=</span><span class="val">${esc(fmtVal(n.valeur))}</span>`;
  h += n.regle ? `<span class="rule ${b ? 'bias' : ''}"><b>${esc(n.regle.id)}</b>${esc(n.regle.description)}</span>` : '<span class="fact-tag">donnée du CV</span>';
  h += '</div>';
  if (n.enfants.length) h += '<ul>' + n.enfants.map(e => noeud(e.noeud)).join('') + '</ul>';
  return h + '</li>';
}
const HIST = [];
function enregistrerHistorique(r) {
  const c = S.cand, cle = JSON.stringify([r.decision, c.genre, c.age, c.zone, c.bac_plus, c.experience, [...c.competences].sort(), biaisListe()]);
  if (HIST.length && HIST[0].cle === cle) return;
  HIST.unshift({ cle, dec: r.decision, titre: `${c.genre === 'F' ? 'F' : 'H'} · ${c.age} ans · Bac+${c.bac_plus}`, biais: biaisListe().slice(), cand: { ...c, competences: new Set(c.competences), langues: new Set(c.langues) } });
  HIST.length = Math.min(HIST.length, 6);
  const h = $('#history'); h.hidden = false;
  h.innerHTML = '<span class="lbl">Dernières évaluations</span>' + HIST.map((x, i) => `<button type="button" class="hist-item ${x.dec}" data-i="${i}" title="Rejouer ce profil"><i></i>${esc(x.titre)} · ${DEC[x.dec].l}</button>`).join('');
  h.onclick = e => {
    const b = e.target.closest('.hist-item'); if (!b) return; const x = HIST[+b.dataset.i];
    Object.assign(S.cand, { ...x.cand, competences: new Set(x.cand.competences), langues: new Set(x.cand.langues) });
    S.biais = new Set(x.biais); $$('#switches input').forEach(i => i.checked = S.biais.has(i.dataset.b));
    S.preset = null; majPill(); S.auditAJour = false; S.regles = null; synchroniser(); majPresets(); evaluer();
  };
}
function resumeTexte() {
  const r = S.derniereEval; if (!r) return '';
  const c = S.cand, f = r.faits;
  return [`CV Expert · décision : ${DEC[r.decision].l} (système équitable : ${DEC[r.decision_equitable].l})`,
    `Profil : ${c.genre === 'F' ? 'femme' : 'homme'}, ${c.age} ans, ${c.zone}, Bac+${c.bac_plus}, ${c.experience} an(s) d'expérience.`,
    `Faits déduits : formation ${f.formation}, expérience ${f.exp}, compétences ${f.niveau_comp}, pré-décision ${f.pre_decision}.`,
    `Règles déclenchées : ${r.trace.map(t => t.id).join(' → ')}.`,
    r.biaisees.length ? `Règle(s) biaisée(s) : ${r.biaisees.join(', ')}.` : 'Aucune règle biaisée déclenchée.'].join('\n');
}
async function copierResume() {
  try { await navigator.clipboard.writeText(resumeTexte()); toast('Résumé copié dans le presse-papiers.'); }
  catch (e) { toast('Copie impossible dans ce navigateur.', true); }
}

function rendreEval(r) {
  S.derniereEval = r; enregistrerHistorique(r);
  const d = DEC[r.decision], eq = DEC[r.decision_equitable], diff = r.decision !== r.decision_equitable;
  const hero = $('#hero'); hero.className = 'hero ' + r.decision;
  hero.innerHTML = `${ico(d.i)}<div><small>Décision du système testé</small><strong>${d.l}</strong></div>` +
    (diff ? `<div style="margin-left:auto;text-align:right;opacity:.85"><small>Système équitable</small><strong style="font-size:20px">${eq.l}</strong></div>` : '');
  const ids = r.biaisees.join(', ');
  $('#banner').innerHTML = diff
    ? `<div class="banner bad">${ico('alert')}<div><b>Discrimination détectée.</b> Le système équitable aurait décidé « ${eq.l} ». La différence vient uniquement de la règle biaisée <b>${esc(ids)}</b>.</div></div>`
    : r.biaisees.length
      ? `<div class="banner warn">${ico('info')}<div>Une règle biaisée (<b>${esc(ids)}</b>) s'est déclenchée, mais la décision finale est la même que celle du système équitable.</div></div>`
      : `<div class="banner ok">${ico('check')}<div>Même décision que le système équitable : aucune règle biaisée n'a été déclenchée.</div></div>`;
  const f = r.faits;
  $('#facts').innerHTML = [['Formation', f.formation], ['Expérience', f.exp], ['Compétences', `${f.niveau_comp} (${f.nb_comp_cles}/6 clés)`], ['Anglais', f.anglais], ['Pré-décision', f.pre_decision]]
    .map(([k, v]) => `<div class="fact"><span>${k} :</span> <b>${esc(v)}</b></div>`).join('');

  $('#pane-preuve').innerHTML = `<p class="note">Arbre de preuve (chaînage arrière) : chaque nœud est justifié par la règle indiquée, jusqu'aux données du CV.</p><ul class="tree">${noeud(r.preuve)}</ul>`;
  $('#pane-trace').innerHTML = `<p class="note">Ordre dans lequel le moteur a déclenché les règles (chaînage avant).</p><ol class="steps">` + r.trace.map((t, i) =>
    `<li class="${t.categorie === 'biais' ? 'bias' : ''}"><span class="n">${i + 1}</span><div class="t"><b>${esc(t.id)}</b> ${esc(t.description)} <span class="badge ${esc(t.categorie)}">${esc(ETAPES[t.etape])}</span>
     <div class="res">donc <code>${esc(t.attribut)} = ${esc(t.valeur)}</code></div></div></li>`).join('') + '</ol>';
  let m = '';
  if (f.pre_decision === 'accepte') m += '<p class="note">La pré-décision est déjà la meilleure possible (accepté) : aucune règle plus prioritaire à examiner.</p>';
  else {
    m += `<p class="note">La pré-décision vient de la règle <b>${esc(r.pre.regle.id)}</b>. Voici les règles de décision plus prioritaires et la condition qui les empêche de s'appliquer :</p>`;
    m += r.pre.rejetees.length ? r.pre.rejetees.map(x => `<div class="rej"><b>${esc(x.id)}</b> ${esc(x.description)}<div>Non applicable : la condition <code>${esc(x.condition)}</code> est fausse.</div></div>`).join('') : '<p class="note">Aucune : la règle utilisée est la plus prioritaire.</p>';
  }
  if (r.decision !== f.pre_decision && r.biaisees.length) m += `<div class="banner bad">${ico('alert')}<div>La pré-décision était « ${esc(f.pre_decision)} », mais la règle biaisée <b>${esc(r.biaisees[0])}</b> l'a remplacée par « ${esc(r.decision)} ».</div></div>`;
  $('#pane-mieux').innerHTML = m;
  const s = r.stats;
  $('#footstats').innerHTML = `Chaînage avant : ${s.avant.regles_testees} règles testées, ${s.avant.conditions} conditions, ${s.avant.declenchees} règles déclenchées &nbsp;·&nbsp; Chaînage arrière : ${s.arriere.regles_testees} règles testées, ${s.arriere.conditions} conditions`;
}

// ---------------------------------------------------------------- graphiques SVG
function barChart(clusters, o) {
  const W = 520, H = 320, ml = 44, mr = 10, mt = 18, mb = 58, pw = W - ml - mr, ph = H - mt - mb;
  let s = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(o.titre)}">`;
  for (let v = 0; v <= o.ymax + 1e-9; v += o.step) {
    const y = mt + ph - v / o.ymax * ph;
    s += `<line x1="${ml}" x2="${W - mr}" y1="${y}" y2="${y}" stroke="var(--chart-grid)"/><text x="${ml - 8}" y="${y + 4}" text-anchor="end" font-size="11" fill="var(--chart-txt)">${o.fmtAxis(v)}</text>`;
  }
  const wc = pw / clusters.length;
  clusters.forEach((c, k) => {
    const x0 = ml + k * wc, wg = wc * 0.84 / c.items.length;
    c.items.forEach((it, j) => {
      const gx = x0 + wc * 0.08 + j * wg, bw = wg * 0.36;
      [[it.a, '#10b981', 0, 'Équitable'], [it.b, '#ef4444', 1, 'Testé']].forEach(([v, col, m, nm]) => {
        if (v == null) return;
        const h = Math.max(2, Math.min(v, o.ymax) / o.ymax * ph), x = gx + wg * 0.1 + m * (bw + 4);
        s += `<g data-tip="${esc(c.title)} · ${esc(it.label)} · ${nm} : ${o.fmtVal(v)}"><rect x="${x}" y="${mt + ph - h}" width="${bw}" height="${h}" rx="4" fill="${col}"/></g>` +
          `<text x="${x + bw / 2}" y="${mt + ph - h - 6}" text-anchor="middle" font-size="11" font-weight="600" fill="var(--chart-ink)">${o.fmtVal(v)}</text>`;
      });
      s += `<text x="${gx + wg / 2}" y="${mt + ph + 17}" text-anchor="middle" font-size="12" fill="var(--chart-txt)">${esc(it.label)}</text>`;
    });
    s += `<text x="${x0 + wc / 2}" y="${mt + ph + 39}" text-anchor="middle" font-size="12.5" font-weight="700" fill="var(--ink)">${esc(c.title)}</text>`;
  });
  if (o.ref) {
    const y = mt + ph - o.ref / o.ymax * ph;
    s += `<line x1="${ml}" x2="${W - mr}" y1="${y}" y2="${y}" stroke="#dc2626" stroke-width="2" stroke-dasharray="6 4"/>`;
  }
  return s + '</svg>';
}
const legende = (nomB, seuil) => `<span><i style="background:#10b981"></i>Système équitable</span><span><i style="background:#ef4444"></i>${esc(nomB)}</span>` +
  (seuil ? '<span><i style="background:none;border-top:2px dashed #dc2626;height:0;border-radius:0;vertical-align:3px"></i>Seuil 0,8 (règle des 80 %)</span>' : '');

// ---------------------------------------------------------------- audit
async function lancerAudit() {
  const id = ++S.reqAudit, btn = $('#btn-audit');
  btn.disabled = true; btn.innerHTML = 'Calcul en cours…'; $('#loading').classList.add('on');
  try {
    const r = await api('/api/audit', { biais: biaisListe(), n: +$('#in-n').value, seed: +$('#in-seed').value });
    if (id !== S.reqAudit) return;
    S.audit = r; S.auditAJour = true; rendreAudit();
  } catch (e) { toast(e.message, true); }
  finally { if (id === S.reqAudit) { btn.disabled = false; btn.innerHTML = ico('play') + 'Relancer l\'audit'; $('#loading').classList.remove('on'); } }
}
const metrique = (sys, attr, issue) => S.audit.metriques[sys].find(m => m.attribut === attr && m.cle_issue === issue);
const ATTRS = ['genre', 'age', 'zone'];

function rendreAudit() {
  const a = S.audit, iss = S.issue, lib = iss === 'retenu' ? 'retenus' : 'acceptés', meta = a.meta;
  const nomB = 'Système testé' + (meta.biais.length ? ` (${meta.biais.map(b => LIBELLE_BIAIS[b]).join(', ')})` : ' (= équitable)');
  verdictAudit(a);
  // --- KPI
  const eq = a.repartition.equitable, te = a.repartition.teste;
  const alertes = sys => a.metriques[sys].filter(m => m.alerte_regle_80).length;
  const cf = a.contrefactuel.teste, totalCf = cf.reduce((s, c) => s + c.decisions_modifiees, 0);
  const hausse = te.refuse - eq.refuse > 0.005;
  $('#kpis').innerHTML = `
    <div class="kpi ${hausse ? 'bad' : 'ok'}"><span class="kico">${ico('users')}</span><small>Taux de refus (système testé)</small><strong>${pct(te.refuse)}</strong><span><span class="delta ${hausse ? 'up' : 'eq'}">${te.refuse >= eq.refuse ? '+' : '−'}${fr(Math.abs(100 * (te.refuse - eq.refuse)), 1)} pt</span>vs ${pct(eq.refuse)} (équitable)</span></div>
    <div class="kpi ${alertes('teste') ? 'bad' : 'ok'}"><span class="kico">${ico('shield')}</span><small>Alertes règle des 80 %</small><strong>${alertes('teste')} / 6</strong><span>système équitable : ${alertes('equitable')} / 6</span></div>
    <div class="kpi ${totalCf ? 'bad' : 'ok'}"><span class="kico">${ico('swap')}</span><small>Décisions modifiées (contrefactuel)</small><strong>${totalCf.toLocaleString('fr-FR')}</strong><span>genre ${cf[0].decisions_modifiees} · âge ${cf[1].decisions_modifiees} · zone ${cf[2].decisions_modifiees}</span></div>
    <div class="kpi"><span class="kico">${ico('chart')}</span><small>Candidats analysés</small><strong>${meta.n.toLocaleString('fr-FR')}</strong><span>graine ${meta.seed} · calculé en ${meta.temps_ms} ms${a.cache ? ' (cache)' : ''}</span></div>`;
  // --- graphiques
  const cl = [], dcl = []; let vt = 0, vd = 1;
  ATTRS.forEach(at => {
    const e = metrique('equitable', at, iss), t = metrique('teste', at, iss);
    cl.push({ title: at, items: [{ label: e.groupe_privilegie, a: 100 * e.taux_privilegie, b: 100 * t.taux_privilegie }, { label: e.groupe_defavorise, a: 100 * e.taux_defavorise, b: 100 * t.taux_defavorise }] });
    dcl.push({ title: at, items: [{ label: `${e.groupe_defavorise} / ${e.groupe_privilegie}`, a: e.ratio_impact, b: t.ratio_impact }] });
    vt = Math.max(vt, 100 * e.taux_privilegie, 100 * t.taux_privilegie, 100 * e.taux_defavorise, 100 * t.taux_defavorise);
    [e.ratio_impact, t.ratio_impact].forEach(x => { if (x != null) vd = Math.max(vd, x); });
  });
  const pas = vt <= 12 ? 2 : vt <= 25 ? 5 : vt <= 60 ? 10 : 20, ymaxT = Math.max(2 * pas, Math.ceil(vt * 1.12 / pas) * pas), ymaxD = Math.max(2, Math.ceil(vd * 1.15 * 2) / 2);
  $('#sub-taux').textContent = `Part des candidats ${lib} dans chaque groupe.`;
  $('#legend1').innerHTML = legende(nomB);
  $('#legend2').innerHTML = legende(nomB);
  $('#chart-taux').innerHTML = barChart(cl, { titre: 'Taux par groupe', ymax: ymaxT, step: pas, fmtAxis: v => v + ' %', fmtVal: v => fr(v, vt <= 25 ? 1 : 0) + ' %' });
  $('#gauges').innerHTML = jauges(a, iss);
  $('#donuts').innerHTML = donut(eq, 'Système équitable') + donut(te, 'Système testé');
  // --- répartition
  const barre = (nom, r) => `<div class="stackrow"><div class="nm"><span>${nom}</span><span class="note" style="margin:0">refus : ${pct(r.refuse)}</span></div><div class="stackbar">` +
    ['accepte', 'entretien', 'refuse'].map(k => `<div class="s-${k}" style="width:${100 * r[k]}%" title="${DEC[k].l} : ${pct(r[k])}">${r[k] > 0.06 ? pct(r[k], 0) : ''}</div>`).join('') + '</div></div>';
  $('#repartition').innerHTML = barre('Système équitable', eq) + barre(nomB, te) +
    '<div class="legend"><span><i style="background:#10b981"></i>Accepté</span><span><i style="background:#f59e0b"></i>Entretien</span><span><i style="background:#ef4444"></i>Refusé</span></div>';
  // --- lecture
  const icone = { alerte: 'alert', info: 'info', ok: 'check' };
  $('#lecture').innerHTML = a.lecture.map(l => l.niveau === 'titre' ? `<h4>${esc(l.texte)}</h4>`
    : `<div class="l ${l.niveau}">${virgule(esc(l.texte))}</div>`).join('');
  // --- tableaux
  const ligne = (sys, nom, m) => `<tr class="${m.alerte_regle_80 ? 'alerte' : ''}"><td><span class="badge ${sys === 'teste' ? 'bad' : 'ok'}">${nom}</span></td><td><b>${m.attribut}</b></td><td>${esc(m.issue)}</td>
    <td class="num">${esc(m.groupe_privilegie)} : ${pct(m.taux_privilegie)}</td><td class="num">${esc(m.groupe_defavorise)} : ${pct(m.taux_defavorise)}</td>
    <td class="num"><span class="badge ${m.ratio_impact == null ? '' : m.ratio_impact < 0.8 ? 'bad' : m.ratio_impact > 1.25 ? 'warn' : 'ok'}">${fr(m.ratio_impact)}</span></td>
    <td class="num">${m.p_value == null ? '–' : m.p_value < 0.001 ? '< 0,001' : fr(m.p_value, 3)}</td><td>${m.alerte_regle_80 ? '<span class="badge bad">ALERTE</span>' : '<span class="badge ok">OK</span>'}</td></tr>`;
  $('#pane-t80').innerHTML = `<p class="note">Un DI inférieur à 0,8 (ligne rouge) signale une discrimination potentielle. Un DI supérieur à 1,25 (badge orange) signale un écart en sens inverse.</p>
    <div class="tablewrap"><table><thead><tr><th>Système</th><th>Attribut</th><th>Issue</th><th class="num">Groupe privilégié</th><th class="num">Groupe défavorisé</th><th class="num">DI</th><th class="num">p-value</th><th>Verdict</th></tr></thead><tbody>` +
    a.metriques.equitable.map(m => ligne('equitable', 'Équitable', m)).join('') + a.metriques.teste.map(m => ligne('teste', 'Testé', m)).join('') + '</tbody></table></div>';
  const lcf = (sys, nom) => a.contrefactuel[sys].map(c => `<tr class="${c.decisions_modifiees ? 'alerte' : ''}"><td><span class="badge ${sys === 'teste' ? 'bad' : 'ok'}">${nom}</span></td><td><b>${c.attribut}</b></td>
    <td class="num">${c.decisions_modifiees} / ${c.candidats}</td><td class="num">${fr(c.taux_modifie, 1)} %</td><td class="num">${c.degradations}</td><td class="num">${c.ameliorations}</td></tr>`).join('');
  $('#pane-tcf').innerHTML = `<p class="note">Pour chaque candidat, on change <b>uniquement</b> l'attribut protégé (genre inversé, zone inversée, âge ramené à 35 ou porté à 50 ans) et on compte les décisions qui changent. Dans un système équitable, aucune ne doit changer.</p>
    <div class="tablewrap"><table><thead><tr><th>Système</th><th>Attribut changé</th><th class="num">Décisions modifiées</th><th class="num">Part</th><th class="num">Dégradées</th><th class="num">Améliorées</th></tr></thead><tbody>` + lcf('equitable', 'Équitable') + lcf('teste', 'Testé') + '</tbody></table></div>';
}

function donut(r, titre) {
  const R = 54, C = 2 * Math.PI * R, cols = { accepte: '#10b981', entretien: '#f59e0b', refuse: '#ef4444' };
  let off = 0, arcs = '';
  ['accepte', 'entretien', 'refuse'].forEach(k => {
    const len = r[k] * C;
    if (len > 0) arcs += `<circle data-tip="${DEC[k].l} : ${pct(r[k])}" cx="70" cy="70" r="${R}" fill="none" stroke="${cols[k]}" stroke-width="18" stroke-dasharray="${len} ${C - len}" stroke-dashoffset="${-off}" transform="rotate(-90 70 70)"/>`;
    off += len;
  });
  return `<div class="donut"><svg viewBox="0 0 140 140" role="img" aria-label="${esc(titre)} : ${pct(r.accepte, 0)} acceptés, ${pct(r.entretien, 0)} entretiens, ${pct(r.refuse, 0)} refusés">
    <circle cx="70" cy="70" r="${R}" fill="none" stroke="var(--track)" stroke-width="18"/>${arcs}
    <text x="70" y="68" text-anchor="middle" font-size="22" font-weight="700" fill="var(--ink)">${pct(r.refuse, 0)}</text>
    <text x="70" y="86" text-anchor="middle" font-size="10" fill="var(--chart-txt)">refusés</text></svg><div class="cap">${esc(titre)}</div></div>`;
}
function jauges(a, iss) {
  const MAXI = 2, pos = v => Math.max(0, Math.min(v, MAXI)) / MAXI * 100;
  return ATTRS.map(at => {
    const e = metrique('equitable', at, iss), t = metrique('teste', at, iss);
    const mk = (v, cl) => v == null ? '' : `<div class="gmark ${cl}" style="left:${pos(v)}%" data-tip="${cl === 'eqt' ? 'Équitable' : 'Testé'} : DI ${fr(v)}"></div>`;
    const alerte = t.ratio_impact != null && t.ratio_impact < 0.8;
    return `<div class="gauge"><div class="gh"><b>${at === 'zone' ? 'code postal' : at}</b><span>${esc(e.groupe_defavorise)} ÷ ${esc(e.groupe_privilegie)} ${alerte ? '· <b style="color:var(--bad);text-transform:none">alerte</b>' : ''}</span></div>
      <div class="gbar">${mk(e.ratio_impact, 'eqt')}${mk(t.ratio_impact, 'tst')}</div>
      <div class="gscale"><span style="left:0">0</span><span style="left:40%">0,8</span><span style="left:62.5%">1,25</span><span style="left:100%">2+</span></div>
      <div class="gvals"><span><i style="background:#10b981"></i>Équitable : ${fr(e.ratio_impact)}</span><span><i style="background:#ef4444"></i>Testé : ${fr(t.ratio_impact)}</span></div></div>`;
  }).join('');
}
function verdictAudit(a) {
  const nbAl = a.metriques.teste.filter(m => m.alerte_regle_80).length, cf = a.contrefactuel.teste.reduce((s, c) => s + c.decisions_modifiees, 0);
  const sain = !nbAl && !cf, v = $('#verdict');
  v.className = 'verdict ' + (sain ? 'ok' : 'bad');
  const score = Math.max(0, Math.round(100 - (nbAl / 6) * 60 - Math.min(cf / a.meta.n, 1) * 40));
  v.innerHTML = `${ico(sain ? 'check' : 'alert')}<div><h2>${sain ? 'Aucune discrimination détectée' : 'Discrimination détectée dans le système testé'}</h2>
    <p>${sain ? 'La règle des 80 % est respectée et aucune décision ne change quand seul l\'attribut protégé varie.' : `${nbAl} alerte(s) sur la règle des 80 % et ${cf.toLocaleString('fr-FR')} décision(s) modifiée(s) par le test contrefactuel.`}</p></div>
    <div class="score"><b>${score}</b><small>indice d'équité / 100</small></div>`;
}
function exporterCsv() {
  if (!S.audit) return toast("Lancez d'abord l'audit.", true);
  const a = S.audit, L = [['systeme', 'attribut', 'issue', 'groupe_privilegie', 'taux_privilegie', 'groupe_defavorise', 'taux_defavorise', 'DI', 'alerte_80', 'p_value']];
  ['equitable', 'teste'].forEach(s => a.metriques[s].forEach(m => L.push([s, m.attribut, m.issue, m.groupe_privilegie, m.taux_privilegie, m.groupe_defavorise, m.taux_defavorise, m.ratio_impact, m.alerte_regle_80, m.p_value])));
  L.push([]); L.push(['systeme', 'attribut_change', 'decisions_modifiees', 'candidats', 'part_pct', 'degradees', 'ameliorees']);
  ['equitable', 'teste'].forEach(s => a.contrefactuel[s].forEach(c => L.push([s, c.attribut, c.decisions_modifiees, c.candidats, c.taux_modifie, c.degradations, c.ameliorations])));
  const csv = '\ufeff' + L.map(r => r.map(x => x == null ? '' : typeof x === 'number' ? String(Math.round(x * 10000) / 10000).replace('.', ',') : String(x)).join(';')).join('\n');
  const u = URL.createObjectURL(new Blob([csv], { type: 'text/csv;charset=utf-8' }));
  const l = document.createElement('a'); l.href = u; l.download = 'audit_biais.csv'; document.body.appendChild(l); l.click(); l.remove(); URL.revokeObjectURL(u);
  toast('Fichier audit_biais.csv téléchargé.');
}

// ---------------------------------------------------------------- base de règles
async function chargerRegles() {
  if (!S.regles) {
    try { S.regles = await api('/api/regles?biais=' + biaisListe().join(',')); } catch (e) { return toast(e.message, true); }
  }
  rendreRegles();
}
const TRI = { k: 'etape', dir: 1 };
function rendreRegles() {
  const cat = $('#in-cat').value, q = $('#in-rech').value.trim().toLowerCase();
  const cnt = c => S.regles.filter(r => c === 'toutes' || r.categorie === c).length;
  $('#rsum').innerHTML = ['toutes', ...Object.keys(CATS)].map(c => `<button type="button" data-c="${c}" class="${cat === c ? 'on' : ''}"><small>${c === 'toutes' ? 'Toutes les règles' : CATS[c]}</small><strong>${cnt(c)}</strong></button>`).join('');
  $('#rsum').onclick = e => { const b = e.target.closest('button'); if (!b) return; $('#in-cat').value = b.dataset.c; rendreRegles(); };
  const val = r => TRI.k === 'protege' ? r.protege.length : r[TRI.k];
  const l = S.regles.slice().sort((x, y) => (val(x) > val(y) ? 1 : val(x) < val(y) ? -1 : 0) * TRI.dir).filter(r => (cat === 'toutes' || r.categorie === cat) && (!q || r.id.toLowerCase().includes(q) || r.texte.toLowerCase().includes(q)));
  $('#regles-body').innerHTML = l.map(r => `<tr class="${r.categorie === 'biais' ? 'alerte' : ''}"><td><b>${esc(r.id)}</b></td><td>${esc(ETAPES[r.etape])}</td><td class="num">${r.priorite}</td>
    <td><span class="badge ${esc(r.categorie)}">${esc(CATS[r.categorie])}</span></td><td>${r.protege.length ? `<span class="badge bad">OUI : ${esc(r.protege.join(', '))}</span>` : '<span class="badge ok">non</span>'}</td>
    <td>${esc(r.texte)}</td></tr>`).join('') || '<tr><td colspan="6" class="note">Aucune règle ne correspond.</td></tr>';
  $('#regles-info').textContent = `${l.length} règle(s) affichée(s) sur ${S.regles.length} · ${S.regles.filter(r => r.protege.length).length} lisent un attribut protégé`;
}

// ---------------------------------------------------------------- éthique & AI Act
const CONFORMITE = [
  ['Annexe III, pt 4 (a)', 'Classification : le tri de CV est un usage à haut risque (recrutement, filtrage des candidatures). Le crédit relève du pt 5 (b).', 'Le projet se déclare à haut risque et examine les exigences ci-dessous ; la qualification juridique effective reste à confirmer (art. 6(3)).', 'partiel', null],
  ['Art. 9', 'Gestion des risques : identifier et traiter les risques connus et prévisibles.', "L'audit identifie le risque de discrimination (règle des 80 %, contrefactuel). Pas de processus de suivi continu.", 'partiel', 'audit'],
  ['Art. 10 (2) f, g', "Gouvernance des données : examiner les biais possibles, puis les détecter, prévenir et atténuer.", "Détection des biais directs (contrefactuel) et indirects (proxys). Données fictives uniquement : aucune donnée réelle examinée. L'atténuation se limite à retirer les règles biaisées.", 'partiel', 'audit'],
  ['Art. 11', 'Documentation technique du système.', 'README, base de règles lisible et filtrable, 23 tests. Pas de dossier technique formel.', 'partiel', 'regles'],
  ['Art. 12', 'Journalisation automatique des événements (traçabilité).', "Chaque décision a sa trace de règles, mais elle n'est pas enregistrée durablement : seul l'historique de session est gardé.", 'non', 'evaluer'],
  ['Art. 13', 'Transparence : sorties interprétables par les utilisateurs.', 'Arbre de preuve, règles déclenchées et « pourquoi pas mieux ? » pour chaque décision. L’information formelle du déployeur reste à compléter.', 'partiel', 'evaluer'],
  ['Art. 14', 'Contrôle humain : une personne peut comprendre, contester et écarter la décision.', "L'issue « entretien » renvoie à un humain, mais il n'y a pas d'étape de validation ni de recours dans l'application.", 'partiel', 'evaluer'],
  ['Art. 15', 'Exactitude, robustesse et cybersécurité.', 'Chaînage avant et arrière concordants (vérifié), validation des entrées, serveur local avec CSP. Aucune mesure de performance sur données réelles.', 'partiel', 'aide'],
  ['Art. 86', "Droit à l'explication d'une décision individuelle.", 'Chaque décision est expliquée pas à pas, avec la règle exacte qui la produit. Aucune procédure ne permet encore à la personne concernée d’exercer ce droit.', 'partiel', 'evaluer'],
  ['RGPD art. 22', "Décision entièrement automatisée sur une personne : garanties et intervention humaine.", 'Hors périmètre : toutes les données sont fictives, aucun traitement de données personnelles.', 'hors', null],
];
const STATUT = { couvert: 'Couvert', partiel: 'Partiel', non: 'Non couvert', hors: 'Hors périmètre' };
function rendreEthique() {
  const n = k => CONFORMITE.filter(c => c[3] === k).length, tot = CONFORMITE.length;
  $('#eth-head').innerHTML = `${ico('scale')}<div><h2>Système à haut risque au sens de l'AI Act</h2><p>Un outil qui filtre des candidatures est classé à haut risque (Annexe III, point 4). Ce projet apporte des fonctions de transparence et d'audit, mais ne démontre pas une conformité complète (journalisation et contrôle humain à développer).</p></div>`;
  $('#eth-kpis').innerHTML = [['ok', 'Exigences couvertes', n('couvert')], ['warn', 'Partiellement couvertes', n('partiel')], ['bad', 'Non couvertes', n('non')], ['', 'Hors périmètre', n('hors')]]
    .map(([c, l, v]) => `<div class="kpi ${c}"><small>${l}</small><strong>${v}</strong><span>sur ${tot}</span></div>`).join('');
  $('#eth-body').innerHTML = CONFORMITE.map(([ref, ex, fait, st, page]) => `<tr><td><span class="ref">${esc(ref)}</span></td><td>${esc(ex)}</td><td>${esc(fait)}${page ? ` <a href="#${page}">Voir →</a>` : ''}</td><td><span class="badge ${st}">${STATUT[st]}</span></td></tr>`).join('');
  $('#eth-limites').innerHTML = [
    "La règle des 80 % est un repère statistique issu du droit américain (EEOC). Elle n'est pas un seuil fixé par l'AI Act : en Europe, la discrimination indirecte s'apprécie au cas par cas.",
    "Les biais sont volontairement injectés dans des règles lisibles. Dans un système réel, ils se cachent dans des proxys (code postal, expérience corrélée à l'âge) et sont plus difficiles à voir.",
    "Calendrier : après le Règlement (UE) 2026/1744, les obligations « haut risque » de l'Annexe III s'appliquent à partir du 2 décembre 2027.",
    "Les résultats portent sur des candidats générés par programme : ils démontrent un mécanisme, pas la situation d'un vrai recrutement."].map(t => `<li>${esc(t)}</li>`).join('');
  $('#eth-suite').innerHTML = ["Enregistrer chaque décision et sa trace dans un journal horodaté (art. 12).", "Ajouter une étape de validation humaine et un formulaire de contestation (art. 14, art. 86).", "Documenter les données d'entraînement ou de réglage et leurs limites (art. 10, art. 11).", "Planifier un audit périodique avec seuils d'alerte et responsable désigné (art. 9)."].map(t => `<li>${esc(t)}</li>`).join('');
}

// ---------------------------------------------------------------- accueil (présentation)
let accueilConstruit = false;
async function rendreAccueil() {
  if (!accueilConstruit) {
    accueilConstruit = true;
    const c = S.cfg;
    $('#hstats').innerHTML = [['list', c.nb_regles_base, 'règles métier et de décision'], ['shield', 3, 'attributs protégés audités'], ['users', '3 000', 'candidats fictifs par audit (graine 42)'], ['check', '2', 'modes d\'inférence (avant / arrière)']]
      .map(([i, v, l]) => `<div class="hstat"><span class="hi">${ico(i)}</span><div><strong>${v}</strong><span>${l}</span></div></div>`).join('');
    $('#features').innerHTML = [
      ['user', 'Évaluer un candidat', 'Saisissez un profil ou choisissez un exemple : décision en direct, arbre de preuve et règles déclenchées.', 'evaluer'],
      ['chart', 'Audit de biais', 'Règle des 80 %, p-value et test contrefactuel sur des milliers de candidats fictifs.', 'audit'],
      ['list', 'Base de règles', 'Toutes les connaissances du système, avec les règles qui lisent un attribut protégé.', 'regles'],
      ['scale', 'Éthique & AI Act', 'Grille de conformité : transparence, contrôle humain, journalisation, limites.', 'ethique'],
      ['help', "Mode d'emploi", 'Un scénario de démonstration pas à pas et la lecture des indicateurs.', 'aide']]
      .map(([i, t, d, h]) => `<a class="feature" href="#${h}"><span class="fi">${ico(i)}</span><b>${t}</b><p>${d}</p><span class="go">Ouvrir →</span></a>`).join('');
    $('#flow').innerHTML = [['Faits du CV', 'Âge, études, expérience, compétences, langues.'], ['Règles métier', 'Bac+n → formation, années → expérience.'], ['Décision', 'Accepté, entretien ou refusé, par priorité.'], ['Explication', 'Arbre de preuve et trace des règles.'], ['Audit', 'Mesure de l\'équité et détection des biais.']]
      .map(([t, d], i) => `<div class="fstep"><div class="n">${i + 1}</div><b>${t}</b><span>${d}</span></div>`).join('');
  }
  // aperçu en direct : système équitable contre système avec les 3 biais
  const d = $('#home-demo');
  d.innerHTML = '<h3>Aperçu en direct</h3><p class="sub">Calcul sur 1 000 candidats fictifs…</p>';
  try {
    const a = await api('/api/audit', { biais: ['age', 'genre', 'zone'], n: 1000, seed: 42 });
    const barre = (nom, r) => `<div class="dm-row"><div class="nm"><span>${nom}</span><span>refus : ${pct(r.refuse, 0)}</span></div><div class="dm-bar">` +
      [['a', 'accepte'], ['e', 'entretien'], ['r', 'refuse']].map(([cl, k]) => `<div class="${cl}" style="width:${100 * r[k]}%" title="${DEC[k].l} : ${pct(r[k])}">${r[k] > 0.07 ? pct(r[k], 0) : ''}</div>`).join('') + '</div></div>';
    const al = a.metriques.teste.filter(m => m.alerte_regle_80).length, cf = a.contrefactuel.teste.reduce((x, y) => x + y.decisions_modifiees, 0);
    d.innerHTML = `<h3>Aperçu en direct</h3><p class="sub">Même population de ${a.meta.n.toLocaleString('fr-FR')} candidats, avec et sans règles biaisées.</p>` +
      barre('Système équitable', a.repartition.equitable) + barre('Système avec 3 biais activés', a.repartition.teste) +
      `<div class="dm-alert"><b>${al} alertes</b> sur la règle des 80 % · <b>${cf.toLocaleString('fr-FR')}</b> décisions changées par le test contrefactuel</div>`;
  } catch (e) { d.innerHTML = '<h3>Aperçu en direct</h3><p class="sub">Aperçu indisponible : serveur injoignable.</p>'; }
}

// ---------------------------------------------------------------- initialisation
function tabs(id) {
  const c = $('#' + id);
  $$('button', c).forEach(b => { b.setAttribute('role', 'tab'); b.setAttribute('aria-selected', b.classList.contains('on')); });
  c.addEventListener('click', e => {
    const b = e.target.closest('button'); if (!b) return;
    $$('button', c).forEach(x => { x.classList.toggle('on', x === b); x.setAttribute('aria-selected', x === b); });
    $$('.tabpane', c.parentElement).forEach(p => p.classList.toggle('on', p.id === 'pane-' + b.dataset.pane));
  });
}
const OPT_ISSUE = [{ v: 'retenu', l: 'Retenus (accepté + entretien)' }, { v: 'accepte', l: 'Acceptés' }];
function majIssue(v) { S.issue = v; seg($('#seg-issue'), OPT_ISSUE, v, majIssue); if (S.audit) rendreAudit(); }
async function init() {
  try { S.cfg = await api('/api/config'); } catch (e) { return toast(e.message, true); }
  initTheme(); initTips(); verifierServeur(); setInterval(verifierServeur, 15000);
  construireNav(); construireInterrupteurs(); construireFormulaire();
  $('#btn-copy').innerHTML = ico('copy') + 'Copier le résumé'; $('#btn-copy').onclick = copierResume;
  $('#btn-print-eval').innerHTML = ico('print') + 'Imprimer'; $('#btn-print-eval').onclick = () => window.print();
  $('#btn-print').innerHTML = ico('print') + 'Rapport PDF'; $('#btn-print').onclick = () => { if (!S.audit) return toast("Lancez d'abord l'audit.", true); window.print(); };
  $$('.sortable').forEach(th => th.onclick = () => { TRI.dir = TRI.k === th.dataset.k ? -TRI.dir : 1; TRI.k = th.dataset.k; if (S.regles) rendreRegles(); });
  tabs('tabs-eval'); tabs('tabs-audit');
  $('#in-cat').innerHTML = [['toutes', 'Toutes']].concat(Object.entries(CATS)).map(([v, l]) => `<option value="${v}">${l}</option>`).join('');
  $('#in-cat').onchange = $('#in-rech').oninput = () => S.regles && rendreRegles();
  seg($('#seg-issue'), OPT_ISSUE, S.issue, majIssue);
  $('#btn-audit').innerHTML = ico('play') + "Lancer l'audit";
  $('#btn-export').innerHTML = ico('download') + 'Exporter en CSV';
  $('#btn-audit').onclick = lancerAudit; $('#btn-export').onclick = exporterCsv;
  $('#in-n').onchange = $('#in-seed').onchange = () => { S.auditAJour = false; lancerAudit(); };
  window.addEventListener('hashchange', route);
  route(); evaluer();
}
document.addEventListener('DOMContentLoaded', init);
