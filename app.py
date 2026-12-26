"""Tableau de bord web : système expert de tri de CV avec audit de biais.

Lancer :   python app.py
Un serveur local démarre (127.0.0.1 uniquement) et le navigateur s'ouvre automatiquement.
Aucune installation : seule la bibliothèque standard de Python est utilisée. Ctrl+C pour arrêter.
"""
import json
import os
import threading
import time
import webbrowser
from collections import OrderedDict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from systeme_expert import api

DOSSIER_WEB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "web")
FICHIERS = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/index.html": ("index.html", "text/html; charset=utf-8"),
    "/style.css": ("style.css", "text/css; charset=utf-8"),
    "/app.js": ("app.js", "application/javascript; charset=utf-8"),
    "/theme.js": ("theme.js", "application/javascript; charset=utf-8"),
}
VERSION = "2.0"
TAILLE_MAX = 200_000
DEMARRAGE = time.time()
CSP = ("default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; "
       "script-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")

_CACHE_AUDIT = OrderedDict()                    # petit cache LRU : un même audit n'est jamais recalculé
_VERROU = threading.Lock()


def audit_en_cache(donnees):
    """Audit déterministe (graine fixe) : on mémorise les 32 derniers résultats."""
    cle = json.dumps(donnees, sort_keys=True)
    with _VERROU:
        if cle in _CACHE_AUDIT:
            _CACHE_AUDIT.move_to_end(cle)
            return dict(_CACHE_AUDIT[cle], cache=True)
    resultat = api.audit(donnees)
    with _VERROU:
        _CACHE_AUDIT[cle] = resultat
        while len(_CACHE_AUDIT) > 32:
            _CACHE_AUDIT.popitem(last=False)
    return dict(resultat, cache=False)


class Gestionnaire(BaseHTTPRequestHandler):
    server_version = "CVExpert/2.0"

    def log_message(self, format, *args):      # console silencieuse
        pass

    def _envoyer(self, code, corps: bytes, type_mime):
        self.send_response(code)
        self.send_header("Content-Type", type_mime)
        self.send_header("Content-Length", str(len(corps)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", CSP)
        self.end_headers()
        self.wfile.write(corps)

    def _json(self, code, objet):
        self._envoyer(code, json.dumps(objet, ensure_ascii=False, allow_nan=False).encode("utf-8"),
                      "application/json; charset=utf-8")

    def do_GET(self):
        url = urlparse(self.path)
        if url.path in FICHIERS:
            nom, mime = FICHIERS[url.path]
            with open(os.path.join(DOSSIER_WEB, nom), "rb") as f:
                return self._envoyer(200, f.read(), mime)
        try:
            if url.path == "/api/sante":
                return self._json(200, {"statut": "ok", "version": VERSION, "uptime_s": round(time.time() - DEMARRAGE)})
            if url.path == "/api/config":
                return self._json(200, api.config())
            if url.path == "/api/regles":
                biais = [b for b in parse_qs(url.query).get("biais", [""])[0].split(",") if b]
                return self._json(200, api.regles(biais))
        except ValueError as e:
            return self._json(400, {"erreur": str(e)})
        self._json(404, {"erreur": "introuvable"})

    def do_POST(self):
        url = urlparse(self.path)
        routes = {"/api/evaluer": api.evaluer, "/api/audit": audit_en_cache}
        if url.path not in routes:
            return self._json(404, {"erreur": "introuvable"})
        try:
            taille = int(self.headers.get("Content-Length", 0))
            if taille > TAILLE_MAX:
                raise ValueError("requête trop volumineuse")
            donnees = json.loads(self.rfile.read(taille) or b"{}")
            if not isinstance(donnees, dict):
                raise ValueError("JSON invalide")
            self._json(200, routes[url.path](donnees))
        except (ValueError, json.JSONDecodeError) as e:
            self._json(400, {"erreur": str(e)})
        except Exception as e:                  # erreur interne : on la signale sans planter le serveur
            self._json(500, {"erreur": f"erreur interne : {e}"})


def creer_serveur(port_depart=8765):
    for port in range(port_depart, port_depart + 20):
        try:
            return ThreadingHTTPServer(("127.0.0.1", port), Gestionnaire), port
        except OSError:
            continue
    raise SystemExit("Aucun port libre entre %d et %d." % (port_depart, port_depart + 19))


def main():
    serveur, port = creer_serveur()
    url = f"http://127.0.0.1:{port}/"
    print("=" * 60)
    print(" CV Expert - Systeme expert de tri de CV avec audit de biais")
    print(f" Application disponible sur : {url}")
    print(" Le navigateur va s'ouvrir. Pour arreter : Ctrl+C")
    print("=" * 60)
    threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    try:
        serveur.serve_forever()
    except KeyboardInterrupt:
        print("\nArret de l'application.")
    finally:
        serveur.server_close()


if __name__ == "__main__":
    main()
