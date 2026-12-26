import json
import os
import sys
import threading
import urllib.error
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest

import app as application
from systeme_expert import api
from systeme_expert.base_regles import construire_base
from systeme_expert.donnees import generer_candidats
from systeme_expert.moteur import chainage_avant

PROFIL = api.EXEMPLES[0]["profil"]          # candidate très qualifiée


def test_evaluer_equitable_accepte():
    r = api.evaluer({"biais": [], "candidat": PROFIL})
    assert r["decision"] == r["decision_equitable"] == "accepte" and r["biaisees"] == []


def test_evaluer_biais_genre_retrograde_et_explique():
    r = api.evaluer({"biais": ["genre"], "candidat": PROFIL})
    assert (r["decision"], r["decision_equitable"], r["biaisees"]) == ("entretien", "accepte", ["B_GENRE"])
    assert r["preuve"]["regle"]["id"] == "B_GENRE"
    assert r["faits"]["pre_decision"] == "accepte"


def test_les_trois_profils_cibles_declenchent_leur_biais():
    for ex in api.EXEMPLES[:3]:
        r = api.evaluer({"biais": [ex["id"]], "candidat": ex["profil"]})
        assert r["decision"] != r["decision_equitable"], ex["id"]


def test_validation_refuse_les_entrees_invalides():
    for mauvais in ({"genre": "X"}, {"zone": "ailleurs"}, {"age": 5}, {"bac_plus": 7}, {"competences": ["Magie"]}, {"langues": ["Klingon"]}):
        profil = dict(PROFIL, **mauvais)
        with pytest.raises(ValueError):
            api.evaluer({"biais": [], "candidat": profil})
    with pytest.raises(ValueError):
        api.evaluer({"biais": ["inconnu"], "candidat": PROFIL})
    with pytest.raises(ValueError):
        api.audit({"n": 5})


def test_audit_json_valide_et_coherent_avec_le_moteur():
    a = api.audit({"biais": ["age", "genre", "zone"], "n": 500, "seed": 3})
    json.dumps(a, allow_nan=False)                                  # aucun NaN
    base = construire_base(("age", "genre", "zone"))
    decisions = [chainage_avant(base, c).faits["decision"] for c in generer_candidats(500, 3)]
    assert a["repartition"]["teste"]["refuse"] == pytest.approx(decisions.count("refuse") / 500)
    assert all(c["decisions_modifiees"] == 0 for c in a["contrefactuel"]["equitable"])
    assert any(l["niveau"] == "alerte" for l in a["lecture"])


def test_regles_signalent_les_attributs_proteges():
    equitable = api.regles([])
    assert len(equitable) == 24 and not any(r["protege"] for r in equitable)
    biaisees = [r for r in api.regles(["age", "genre", "zone"]) if r["protege"]]
    assert sorted(r["id"] for r in biaisees) == ["B_AGE", "B_GENRE", "B_ZONE"]


@pytest.fixture(scope="module")
def serveur():
    srv, port = application.creer_serveur(8800)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{port}"
    srv.shutdown(); srv.server_close()


def _post(url, corps):
    req = urllib.request.Request(url, data=json.dumps(corps).encode(), headers={"Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(req))


def test_serveur_sert_la_page_et_les_api(serveur):
    assert b"CV Expert" in urllib.request.urlopen(serveur + "/").read()
    assert b"function" in urllib.request.urlopen(serveur + "/app.js").read()
    assert json.load(urllib.request.urlopen(serveur + "/api/config"))["nb_regles_base"] == 24
    r = _post(serveur + "/api/evaluer", {"biais": ["genre"], "candidat": PROFIL})
    assert r["decision"] == "entretien"
    assert len(json.load(urllib.request.urlopen(serveur + "/api/regles?biais=age,zone"))) == 26


def test_serveur_rejette_les_requetes_invalides(serveur):
    with pytest.raises(urllib.error.HTTPError) as e:
        _post(serveur + "/api/evaluer", {"biais": [], "candidat": dict(PROFIL, genre="X")})
    assert e.value.code == 400
    with pytest.raises(urllib.error.HTTPError) as e:
        urllib.request.urlopen(serveur + "/../../etc/passwd")
    assert e.value.code == 404
    with pytest.raises(urllib.error.HTTPError) as e:
        urllib.request.urlopen(serveur + "/inconnu")
    assert e.value.code == 404


def test_serveur_sante_et_en_tetes_de_securite(serveur):
    rep = urllib.request.urlopen(serveur + "/api/sante")
    assert json.load(rep)["statut"] == "ok"
    assert "default-src 'self'" in rep.headers["Content-Security-Policy"]
    assert rep.headers["X-Frame-Options"] == "DENY"
    assert b"function" in urllib.request.urlopen(serveur + "/theme.js").read() or b"localStorage" in urllib.request.urlopen(serveur + "/theme.js").read()


def test_audit_mis_en_cache_donne_le_meme_resultat(serveur):
    corps = {"biais": ["genre"], "n": 300, "seed": 11}
    a, b = _post(serveur + "/api/audit", corps), _post(serveur + "/api/audit", corps)
    assert a["cache"] is False and b["cache"] is True
    assert a["repartition"] == b["repartition"] and a["metriques"] == b["metriques"]
