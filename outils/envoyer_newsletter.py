#!/usr/bin/env python3
"""Prépare (ou envoie) la newsletter du dernier article via l'API de Brevo.

Sans dépendance : uniquement la bibliothèque standard de Python.

Lecture : le fichier feed.xml du site construit (chemin donné en argument).
Mode (variable NEWSLETTER_MODE) :
  - draft (par défaut) : crée la campagne dans Brevo, en brouillon. Hervé la valide d'un clic.
  - send               : crée la campagne puis l'envoie tout de suite.
Clé d'API : variable BREVO_API_KEY (secret GitHub, jamais dans un fichier du dépôt).
Sécurités : un seul envoi par article (la campagne porte le nom de l'article),
et aucun envoi pour un article vieux de plus de 3 jours.
Option --essai : n'appelle pas Brevo, affiche seulement ce qui serait fait.
"""
import html
import json
import os
import sys
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

API = os.environ.get("BREVO_API_URL", "https://api.brevo.com/v3").rstrip("/")
CLE = os.environ.get("BREVO_API_KEY", "").strip()
MODE = os.environ.get("NEWSLETTER_MODE", "draft").strip().lower()
LISTE = os.environ.get("NEWSLETTER_LISTE", "Carnet des Interstices").strip()
EXPEDITEUR_NOM = os.environ.get("NEWSLETTER_NOM", "Carnet des Interstices").strip()
EXPEDITEUR_MAIL = os.environ.get("NEWSLETTER_MAIL", "contact@carnetdesinterstices.com").strip()
AGE_MAX_JOURS = 3


def appel(methode, chemin, corps=None):
    donnees = json.dumps(corps).encode("utf-8") if corps is not None else None
    req = urllib.request.Request(
        API + chemin, data=donnees, method=methode,
        headers={"api-key": CLE, "accept": "application/json",
                 "content-type": "application/json", "user-agent": "carnet-des-interstices"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            texte = r.read().decode("utf-8")
            return json.loads(texte) if texte.strip() else {}
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", "replace")
        sys.exit(f"Brevo a refusé la demande ({methode} {chemin}) : code {e.code}. Réponse : {detail}")
    except urllib.error.URLError as e:
        sys.exit(f"Impossible de joindre Brevo : {e.reason}")


def dernier_article(chemin_flux):
    canal = ET.parse(chemin_flux).getroot().find("channel")
    item = canal.find("item")
    if item is None:
        return None
    g = lambda nom: (item.findtext(nom) or "").strip()
    return {"titre": g("title"), "lien": g("link"), "resume": g("description"),
            "date": parsedate_to_datetime(g("pubDate"))}


def contenu_email(a):
    t, r, l = html.escape(a["titre"]), html.escape(a["resume"]), html.escape(a["lien"], quote=True)
    return f"""<!DOCTYPE html><html lang="fr"><body style="margin:0;padding:0;background:#F3EFE6">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#F3EFE6"><tr><td align="center" style="padding:32px 16px">
<table role="presentation" width="560" cellpadding="0" cellspacing="0" style="max-width:560px;width:100%">
<tr><td style="font-family:Arial,sans-serif;font-size:12px;letter-spacing:2px;text-transform:uppercase;color:#7A2E22;padding-bottom:18px">Carnet des interstices</td></tr>
<tr><td style="font-family:Georgia,serif;font-size:28px;line-height:1.25;color:#1C1B18;padding-bottom:16px">{t}</td></tr>
<tr><td style="font-family:Georgia,serif;font-size:18px;line-height:1.6;color:#1C1B18;padding-bottom:24px">{r}</td></tr>
<tr><td style="padding-bottom:32px"><a href="{l}" style="display:inline-block;background:#7A2E22;color:#ffffff;font-family:Arial,sans-serif;font-size:16px;text-decoration:none;padding:12px 22px;border-radius:3px">Lire l’article</a></td></tr>
<tr><td style="font-family:Arial,sans-serif;font-size:12px;line-height:1.5;color:#5E5A50;border-top:1px solid #C9C0AA;padding-top:16px">Vous recevez ce message parce que vous êtes abonné(e) au Carnet des interstices.<br>
<a href="{{{{ unsubscribe }}}}" style="color:#5E5A50">Se désinscrire</a></td></tr>
</table></td></tr></table></body></html>"""


def main():
    essai = "--essai" in sys.argv
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    chemin_flux = args[0] if args else "site/feed.xml"
    if MODE not in ("draft", "send"):
        sys.exit(f"NEWSLETTER_MODE doit valoir draft ou send (reçu : {MODE!r}).")

    a = dernier_article(chemin_flux)
    if not a:
        print("Aucun article dans le flux : rien à faire.")
        return
    age = (datetime.now(timezone.utc) - a["date"]).total_seconds() / 86400
    if age > AGE_MAX_JOURS:
        print(f"Le dernier article ({a['titre']}) date de {age:.0f} jours : pas de newsletter.")
        return
    if age < 0:
        print("Le dernier article est daté dans le futur : pas de newsletter.")
        return

    nom_campagne = "Carnet — " + a["lien"].rstrip("/").rsplit("/", 1)[-1]
    sujet = a["titre"]

    if essai:
        print(f"[essai] Mode {MODE}. Campagne : {nom_campagne}\n[essai] Objet : {sujet}\n"
              f"[essai] Expéditeur : {EXPEDITEUR_NOM} <{EXPEDITEUR_MAIL}> · liste « {LISTE} »")
        print(contenu_email(a))
        return

    if not CLE:
        sys.exit("La clé d'API Brevo est absente (secret BREVO_API_KEY).")

    # 1. Déjà traité ?
    offset = 0
    while True:
        rep = appel("GET", f"/emailCampaigns?limit=100&offset={offset}&sort=desc")
        campagnes = rep.get("campaigns", [])
        if any(c.get("name") == nom_campagne for c in campagnes):
            print(f"La campagne « {nom_campagne} » existe déjà : rien à faire.")
            return
        if len(campagnes) < 100:
            break
        offset += 100

    # 2. Liste de destinataires
    listes = appel("GET", "/contacts/lists?limit=50&offset=0").get("lists", [])
    cible = [l for l in listes if l.get("name", "").strip().lower() == LISTE.lower()]
    if not cible:
        noms = ", ".join(l.get("name", "?") for l in listes) or "aucune"
        sys.exit(f"Liste « {LISTE} » introuvable dans Brevo. Listes existantes : {noms}.")

    # 3. Création de la campagne (brouillon)
    rep = appel("POST", "/emailCampaigns", {
        "name": nom_campagne,
        "subject": sujet,
        "sender": {"name": EXPEDITEUR_NOM, "email": EXPEDITEUR_MAIL},
        "htmlContent": contenu_email(a),
        "recipients": {"listIds": [cible[0]["id"]]},
    })
    cid = rep.get("id")
    print(f"Campagne créée dans Brevo (n° {cid}) : {nom_campagne}")

    # 4. Envoi immédiat seulement si demandé
    if MODE == "send":
        appel("POST", f"/emailCampaigns/{cid}/sendNow")
        print("Campagne envoyée.")
    else:
        print("Mode brouillon : à valider dans Brevo (Campagnes, puis Brouillons).")


if __name__ == "__main__":
    main()
