#!/usr/bin/env python3
"""Generateur du site « Carnet des interstices » a partir d'un export WordPress (XML).

Usage :  python3 build.py export.xml dossier_de_sortie [AAAA-MM-JJ]

Le 3e argument (date de reference) sert aux articles programmes : seuls ceux dont
la date est atteinte sont publies. Relancez simplement le script pour faire
apparaitre les nouveaux articles programmes.
"""
import xml.etree.ElementTree as ET
import hashlib, re, html, json, os, sys, datetime, collections, shutil, unicodedata, math
from urllib.parse import quote

# --------------------------------------------------------------------------
# REGLAGES (a adapter)
# --------------------------------------------------------------------------
SITE = {
    "name": "Carnet des interstices",
    "url": "https://carnetdesinterstices.com",   # adresse finale du site
    "tagline": ("Un espace rare où philosophie et management se rencontrent, "
                "où les évidences se confrontent et où le sens se cherche dans "
                "les interstices du réel."),
    "author": "Hervé Leblanc",
    "contact_email": "",   # facultatif : adresse de contact affichée sur la page « À propos »
    "newsletter_iframe": "https://daee9e65.sibforms.com/serve/MUIFAEe7GxnHHZTNVo9S-kRwx7SsH1UrFjlKYIa0Z3aW1WoHdQGfm8e6xOPy2TSoiqCEWoY8YM0A4GaAOtvPNMK0VxSdNqlsoYxKkHk-tm7xi-_1vudJkPeULWHYe1P9QriKRRG4wd3BaL2UyOjLB7T06W6lzccJ0I_HHX6f7pQxQheMKjggHKbOCVjSqMQuBT2O5f4obpsNF3KoDw==",   # formulaire Brevo (adresse « serve » du formulaire)
    "newsletter_action": "",   # URL de formulaire (Buttondown, Brevo, MailerLite...). Vide = bloc remplacé par LinkedIn + RSS
    "social": [
        ("LinkedIn", "https://www.linkedin.com/in/herve-leblanc-hl"),
        ("Bluesky", "https://bsky.app/profile/herveleblanc.bsky.social"),
        ("Facebook", "https://www.facebook.com/lblc.he/"),
        ("Instagram", "https://www.instagram.com/herve.leblanc.hl/"),
    ],
}
PAGES_NAV = [  # (slug WordPress, libelle)
    ("commencer-ici", "Commencer ici"),
    ("le-carnet-des-interstices", "Le Carnet des Interstices"),
    ("a-propos-about", "À propos / About"),
]
LEGAL_PAGES = [("newsletter", "Newsletter"), ("mentions-legales", "Mentions légales"), ("confidentialite", "Confidentialité")]
CAT_SLUG = "carnet-dinspiration"

THINKER_INTROS = {  # courte presentation affichee en haut de la page du penseur
    "Hannah Arendt": "Philosophe allemande (1906-1975), élève de Heidegger puis exilée aux États-Unis. Elle distingue le travail, l’œuvre et l’action, et pense la responsabilité, la pluralité humaine et ce que devient le monde commun. Une boussole du Carnet pour parler de travail, d’autorité et de jugement.",
    "Hartmut Rosa": "Sociologue et philosophe allemand (né en 1965), théoricien de l’accélération sociale et de la résonance : la qualité de la relation qui nous lie au monde, aux autres et à ce que nous faisons. Il sert au Carnet à penser la fatigue, l’attention et le sens dans les organisations.",
    "Aristote": "Philosophe grec (384-322 av. J.-C.). Son éthique de la vertu, sa pensée de la prudence (phronèsis) et de l’action juste éclairent la question du geste approprié, de l’habitude et du bien vivre ensemble.",
    "Michel Foucault": "Philosophe français (1926-1984). Il analyse les rapports entre savoir et pouvoir, la discipline, la surveillance et les manières dont on gouverne les conduites. Une grille de lecture pour regarder les institutions et leurs normes.",
    "Friedrich Nietzsche": "Philosophe allemand (1844-1900). Critique des valeurs reçues, de la morale du ressentiment et des évidences, il invite à se demander ce que l’on valorise vraiment et pourquoi.",
    "Maurice Merleau-Ponty": "Philosophe français (1908-1961), penseur du corps vécu et de la perception. Pour lui, nous habitons le monde par notre corps avant de le penser : un appui pour parler de présence, de regard et de relation.",
    "Emmanuel Levinas": "Philosophe français d’origine lituanienne (1906-1995). Son éthique part du visage d’autrui, qui nous oblige avant tout contrat : une manière de penser la responsabilité envers l’autre, au cœur de toute relation de soin.",
    "Karl Marx": "Philosophe et économiste allemand (1818-1883). Son analyse du travail, de l’aliénation et de la valeur permet d’interroger ce que le travail fait à celles et ceux qui l’accomplissent.",
    "Karl Weick": "Psychosociologue américain (né en 1936), théoricien de l’organisation. Il décrit comment les équipes donnent du sens à ce qui leur arrive (sensemaking) et comment les organisations tiennent face à l’imprévu.",
    "Martin Heidegger": "Philosophe allemand (1889-1976). Sa réflexion sur l’être-au-monde, la technique et l’habiter nourrit les textes du Carnet sur la présence, le temps et le lieu.",
    "Paul Ricœur": "Philosophe français (1913-2005). Penseur du récit, de l’identité narrative, de la reconnaissance et de la justice, il aide à comprendre comment nous nous racontons et comment nous sommes reconnus.",
    "Axel Honneth": "Philosophe et sociologue allemand (né en 1949). Sa théorie de la reconnaissance montre que l’estime et le respect reçus des autres sont une condition de la confiance en soi, y compris au travail.",
    "Simone Weil": "Philosophe française (1909-1943). Elle a connu le travail d’usine et fait de l’attention la forme la plus rare et la plus pure de la générosité. Une voix pour penser l’enracinement, le malheur et le soin.",
    "Byung-Chul Han": "Philosophe germano-coréen (né en 1959). Il décrit la société de la performance, de la transparence et de la fatigue, où chacun devient l’entrepreneur épuisé de lui-même.",
}

THINKERS = [  # (nom affiche, motif)
    ("Hannah Arendt", r"\bArendt\b"), ("Hartmut Rosa", r"\bRosa\b(?! Parks| Luxemburg)"),
    ("Aristote", r"\bAristote\b"), ("Platon", r"\bPlaton\b"), ("Socrate", r"\bSocrate\b"),
    ("Michel Foucault", r"\bFoucault\b"), ("Friedrich Nietzsche", r"\bNietzsche\b"),
    ("Maurice Merleau-Ponty", r"\bMerleau-Ponty\b"), ("Emmanuel Levinas", r"\bL[ée]vinas\b"),
    ("Simone Weil", r"\bSimone Weil\b"), ("Paul Ricœur", r"\bRic(?:œ|oe)ur\b"),
    ("Axel Honneth", r"\bHonneth\b"), ("Martin Heidegger", r"\bHeidegger\b"),
    ("Spinoza", r"\bSpinoza\b"), ("Martha Nussbaum", r"\bNussbaum\b"), ("Karl Marx", r"\bMarx\b"),
    ("Emmanuel Kant", r"\bKant\b"), ("Georg Simmel", r"\bSimmel\b"),
    ("Deci & Ryan", r"\bDeci\b"), ("Chris Argyris", r"\bArgyris\b"), ("Karl Weick", r"\bWeick\b"),
    ("Byung-Chul Han", r"\bByung-Chul Han\b"), ("John Dewey", r"\bDewey\b"), ("Crozier & Friedberg", r"\bCrozier\b|\bFriedberg\b"), ("Renaud Sainsaulieu", r"\bSainsaulieu\b"), ("Nuccio Ordine", r"\bOrdine\b"), ("Josef Pieper", r"\bPieper\b"), ("Georges Bataille", r"\bGeorges Bataille\b"),
    ("Albert Camus", r"\bCamus\b"), ("Pierre Bourdieu", r"\bBourdieu\b"), ("Hegel", r"\bHegel\b"),
    ("Erving Goffman", r"\bGoffman\b"), ("Søren Kierkegaard", r"\bKierkegaard\b"),
    ("Émile Durkheim", r"\bDurkheim\b"), ("Herbert Marcuse", r"\bMarcuse\b"),
    ("Theodor Adorno", r"\bAdorno\b"), ("Martin Buber", r"\bBuber\b"),
    ("Boltanski & Chiapello", r"\bBoltanski\b"), ("Arlie Hochschild", r"\bHochschild\b"),
    ("Neckel & Wagner", r"\bNeckel\b"), ("Donald Winnicott", r"\bWinnicott\b"),
    ("Ivan Illich", r"\bIllich\b"), ("Richard Sennett", r"\bSennett\b"),
    ("Zygmunt Bauman", r"\bBauman\b"), ("René Descartes", r"\bDescartes\b"),
]

MONTHS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août",
          "septembre", "octobre", "novembre", "décembre"]
NS = {"wp": "http://wordpress.org/export/1.2/", "content": "http://purl.org/rss/1.0/modules/content/",
      "dc": "http://purl.org/dc/elements/1.1/", "excerpt": "http://wordpress.org/export/1.2/excerpt/"}

E = html.escape


def fdate(d):
    return f"{'1er' if d.day == 1 else d.day} {MONTHS[d.month - 1]} {d.year}"


def slugify(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-") or "x"


def text_of(h):
    return html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", h))).strip()


def short(t, n=230):
    if len(t) <= n:
        return t
    cut = t[:n].rsplit(" ", 1)[0].rstrip(",;:—-– ")
    return cut + "…"


# --------------------------------------------------------------------------
# Nettoyage du contenu WordPress (blocs Gutenberg / Jetpack)
# --------------------------------------------------------------------------
def clean(c):
    c = c or ""
    contact = (f'<p class="contact-note">Pour me contacter : <a href="mailto:{SITE["contact_email"]}">{SITE["contact_email"]}</a></p>'
               if SITE["contact_email"] else
               f'<p class="contact-note">Pour me contacter : <a href="{SITE["social"][0][1]}">LinkedIn</a></p>')
    c = re.sub(r"<!-- wp:jetpack/contact-form.*?<!-- /wp:jetpack/contact-form -->", contact, c, flags=re.S)
    c = re.sub(r'<ul class="wp-block-jetpack-sharing-buttons.*?</ul>', "", c, flags=re.S)
    c = re.sub(r'<div class="wp-block-comments">.*?</div>', "", c, flags=re.S)
    c = re.sub(r"<!--.*?-->", "", c, flags=re.S)
    c = re.sub(r"<p>\s*</p>", "", c)
    c = re.sub(r"<img ", '<img loading="lazy" referrerpolicy="no-referrer" ', c)
    return c.strip()


def split_exergue(c):
    """Si le contenu commence par une image, la sortir comme « exergue »."""
    m = re.match(r"\s*<figure[^>]*wp-block-image[^>]*>(.*?)</figure>", c, flags=re.S)
    if not m:
        return None, c
    inner = m.group(1)
    im = re.search(r"<img [^>]*>", inner)
    if not im:
        return None, c
    src = re.search(r'src="([^"]+)"', im.group(0))
    alt = re.search(r'alt="([^"]*)"', im.group(0))
    cap = re.search(r"<figcaption[^>]*>(.*?)</figcaption>", inner, flags=re.S)
    ex = {"src": html.unescape(src.group(1)) if src else "", "alt": html.unescape(alt.group(1)) if alt else "",
          "caption": text_of(cap.group(1)) if cap else ""}
    return ex, c[m.end():].strip()


def process_headings(c):
    heads = list(re.finditer(r"<h([1-6])[^>]*>(.*?)</h\1>", c, flags=re.S))
    if not heads:
        return c, []
    minlvl = min(int(h.group(1)) for h in heads)
    shift = 2 - minlvl
    used, toc, out, last = set(), [], [], 0
    for h in heads:
        lvl = int(h.group(1))
        txt = text_of(h.group(2))
        sid = slugify(txt)[:60]
        base, k = sid, 2
        while sid in used:
            sid = f"{base}-{k}"; k += 1
        used.add(sid)
        nl = min(6, max(2, lvl + shift))
        out.append(c[last:h.start()])
        out.append(f'<h{nl} id="{sid}">{h.group(2)}</h{nl}>')
        last = h.end()
        if nl == 2:
            toc.append((sid, txt))
    out.append(c[last:])
    return "".join(out), toc


def mark_standfirst(c):
    m = re.match(r"\s*<p>(\s*<em>.*?</em>\s*)</p>", c, flags=re.S)
    if m and len(text_of(m.group(1))) > 20:
        return c[:m.start()] + '<p class="standfirst">' + m.group(1).strip() + "</p>" + c[m.end():], text_of(m.group(1))
    return c, None


# --------------------------------------------------------------------------
# Lecture des fichiers Markdown (articles/, pages/, commentaires.json)
# --------------------------------------------------------------------------
_ESC = "\\*[]`"


def inline(t):
    """Markdown en ligne -> HTML (gras, italique, liens, images, sauts de ligne)."""
    t = t.replace("\\\n", "\x01")
    t = re.sub(r"\\([\\*\[\]`])", lambda m: f"\x00{ord(m.group(1))}\x00", t)
    t = re.sub(r"&(?!(?:#\d+|#x[0-9a-fA-F]+|[a-zA-Z][a-zA-Z0-9]*);)", "&amp;", t)
    t = t.replace("<", "&lt;").replace(">", "&gt;")
    t = re.sub(r'!\[([^\]]*)\]\(([^)\s]+)(?: "([^"]*)")?\)',
               lambda m: f'<img src="{E(m.group(2), True)}" alt="{E(html.unescape(m.group(1)), True)}">', t)
    t = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", lambda m: f'<a href="{m.group(2)}">{m.group(1)}</a>', t)
    t = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", t, flags=re.S)
    t = re.sub(r"\*(?!\s)(.+?)(?<!\s)\*", r"<em>\1</em>", t, flags=re.S)
    t = t.replace("\x01", "<br>\n")
    t = re.sub(r"\x00(\d+)\x00", lambda m: chr(int(m.group(1))), t)
    return t


def md_to_html(md):
    out = []
    blocks = re.split(r"\n\s*\n", md.strip().replace("\r\n", "\n"))
    for blk in blocks:
        blk = blk.strip("\n")
        if not blk.strip():
            continue
        if re.fullmatch(r"(?:-{3,}|\*{3,}|_{3,})", blk.strip()):
            out.append("<hr>")
            continue
        m = re.match(r"(#{1,6})\s+(.*)$", blk, flags=re.S)
        if m:
            n = len(m.group(1))
            out.append(f"<h{n}>{inline(m.group(2).strip())}</h{n}>")
            continue
        if blk.startswith(">"):
            inner = "\n".join(re.sub(r"^>\s?", "", l) for l in blk.split("\n"))
            out.append("<blockquote>" + md_to_html(inner) + "</blockquote>")
            continue
        if re.match(r"([-+*]|\d+[.)])\s", blk):
            ordered = bool(re.match(r"\d", blk))
            items, cur = [], None
            for l in blk.split("\n"):
                mm = re.match(r"(?:[-+*]|\d+[.)])\s+(.*)$", l)
                if mm:
                    cur = [mm.group(1)]
                    items.append(cur)
                elif cur is not None:
                    cur.append(l.strip())
            tag = "ol" if ordered else "ul"
            out.append(f"<{tag}>" + "".join(f"<li>{inline(chr(10).join(i))}</li>" for i in items) + f"</{tag}>")
            continue
        mm = re.fullmatch(r'!\[([^\]]*)\]\(([^)\s]+)(?: "([^"]*)")?\)', blk.strip())
        if mm:
            cap = f"<figcaption>{inline(mm.group(3))}</figcaption>" if mm.group(3) else ""
            out.append(f'<figure><img src="{E(mm.group(2), True)}" alt="{E(html.unescape(mm.group(1)), True)}">{cap}</figure>')
            continue
        blk = re.sub(r"\n(?!$)", " ", blk) if "\\\n" not in blk else re.sub(r"(?<!\\)\n", " ", blk)
        out.append(f"<p>{inline(blk.strip())}</p>")
    h = "\n\n".join(out)
    return re.sub(r"<img ", '<img loading="lazy" referrerpolicy="no-referrer" ', h)


def read_md(path):
    txt = open(path, encoding="utf-8").read().replace("\r\n", "\n")
    meta, body = {}, txt
    if txt.startswith("---\n"):
        end = txt.find("\n---", 4)
        if end > 0:
            for l in txt[4:end].split("\n"):
                if ":" in l:
                    k, v = l.split(":", 1)
                    meta[k.strip()] = v.strip()
            body = txt[end + 4:].lstrip("\n")
    return meta, body


def parse_date(s):
    s = (s or "").strip()
    for f in ("%Y-%m-%d %H:%M", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
        try:
            return datetime.datetime.strptime(s, f)
        except ValueError:
            pass
    raise ValueError(f"date illisible : « {s} » (format attendu : 2026-12-05 ou 2026-12-05 07:00)")


def load(root, today):
    posts, pages, problems = [], {}, []
    adir, pdir = os.path.join(root, "articles"), os.path.join(root, "pages")
    cfile = os.path.join(root, "commentaires.json")
    cmts = json.load(open(cfile, encoding="utf-8")) if os.path.exists(cfile) else {}
    for fn in sorted(os.listdir(adir)) if os.path.isdir(adir) else []:
        if not fn.endswith(".md") or fn.startswith(("_", ".")):
            continue
        try:
            meta, body = read_md(os.path.join(adir, fn))
            title = meta.get("titre") or ""
            if not title:
                raise ValueError("titre manquant")
            if meta.get("brouillon", "").lower() in ("oui", "true", "1"):
                continue
            date = parse_date(meta.get("date"))
        except ValueError as e:
            problems.append(f"articles/{fn} : {e}")
            continue
        if date.date() > today:
            continue
        slug = meta.get("slug") or slugify(title)[:80]
        ex = None
        if meta.get("exergue"):
            ex = {"src": meta["exergue"], "alt": meta.get("exergue_alt", ""), "caption": meta.get("exergue_legende", "")}
        h = md_to_html(body)
        h, sf = mark_standfirst(h)
        h, toc = process_headings(h)
        plain = text_of(h)
        paras = [text_of(x) for x in re.findall(r"<p[^>]*>(.*?)</p>", h, flags=re.S)]
        paras = [x for x in paras if len(x) > 60]
        d = {"title": title, "slug": slug, "date": date, "body": h, "exergue": ex, "toc": toc,
             "words": len(plain.split()), "excerpt": meta.get("resume") or short(sf or (paras[0] if paras else plain)),
             "url": f"{date.year:04d}/{date.month:02d}/{date.day:02d}/{slug}/", "plain": plain, "comments": []}
        for c in cmts.get(slug, []):
            d["comments"].append({"id": c["id"], "parent": c.get("parent", "0"), "author": c["auteur"],
                                  "date": parse_date(c["date"]),
                                  "html": "".join("<p>" + E(x).replace("\n", "<br>") + "</p>" for x in c["texte"].split("\n\n"))})
        posts.append(d)
    for fn in sorted(os.listdir(pdir)) if os.path.isdir(pdir) else []:
        if not fn.endswith(".md"):
            continue
        meta, body = read_md(os.path.join(pdir, fn))
        slug = meta.get("slug") or fn[:-3]
        h = body if meta.get("format") == "html" else md_to_html(body)
        h = re.sub(r"<img ", '<img loading="lazy" referrerpolicy="no-referrer" ', h) if meta.get("format") == "html" else h
        h, toc = process_headings(h)
        pages[slug] = {"title": meta.get("titre", slug), "slug": slug, "body": h, "toc": toc, "url": f"{slug}/"}
    posts.sort(key=lambda p: p["date"], reverse=True)
    seen = {}
    for p in posts:
        if p["url"] in seen:
            problems.append(f"adresse en double : {p['url']}")
        seen[p["url"]] = 1
        p["thinkers"] = [n for n, rx in THINKERS if re.search(rx, p["plain"])]
    if problems:
        print("ATTENTION :\n  " + "\n  ".join(problems), file=sys.stderr)
    return posts, pages


# --------------------------------------------------------------------------
# Gabarits
# --------------------------------------------------------------------------
FONTS = ("https://fonts.googleapis.com/css2?family=Fraunces:ital,opsz,wght@0,9..144,300..600;1,9..144,300..500"
         "&family=Newsreader:ital,opsz,wght@0,6..72,400..600;1,6..72,400..500&family=Inter:wght@400;500;600&display=swap")


CSS_V = ""   # empreinte de la feuille de style (force les navigateurs à recharger le style quand il change)
OG_DEFAULT = None   # adresse de l'image de partage par défaut (renseignée au moment de la construction)


def head(title, desc, path, base, og_image=None, article=False, jsonld=None):
    full = SITE["name"] if not title else f"{title} — {SITE['name']}"
    url = SITE["url"] + "/" + re.sub(r"index\.html$", "", path)
    og_image = og_image or OG_DEFAULT
    img = f'<meta property="og:image" content="{E(og_image)}">' if og_image else ""
    if og_image:
        img += '\n<meta name="twitter:card" content="summary_large_image">'
        img += f'\n<meta name="twitter:image" content="{E(og_image)}">'
        if og_image == OG_DEFAULT:
            img += '\n<meta property="og:image:width" content="1200">\n<meta property="og:image:height" content="630">'
    ld = ""
    if jsonld:
        ld = '<script type="application/ld+json">' + json.dumps(jsonld, ensure_ascii=False).replace("</", "<\\/") + "</script>\n"
    return f"""<!doctype html>
<html lang="fr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{E(full)}</title>
<meta name="description" content="{E(desc)}">
<link rel="canonical" href="{E(url)}">
<meta property="og:type" content="{'article' if article else 'website'}">
<meta property="og:site_name" content="{E(SITE['name'])}">
<meta property="og:title" content="{E(title or SITE['name'])}">
<meta property="og:description" content="{E(desc)}">
<meta property="og:url" content="{E(url)}">
<meta property="og:locale" content="fr_FR">
{img}
<link rel="alternate" type="application/rss+xml" title="{E(SITE['name'])}" href="{base}feed.xml">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="{FONTS}">
<link rel="stylesheet" href="{base}style.css?v={CSS_V}">
{ld}</head>
<body>
<a class="skip" href="#contenu">Aller au contenu principal</a>
"""


def header(base, active=""):
    def a(href, label, key):
        cur = ' aria-current="page"' if key == active else ""
        return f'<a href="{href}"{cur}>{E(label)}</a>'
    # ordre du menu : parcours du visiteur (la page de présentation « Le Carnet des Interstices » reste dans le pied de page)
    lab = dict(PAGES_NAV)
    nav = [a(base, "Accueil", "home")]
    for key in ("commencer-ici", "cat", "atelier", "penseurs", "a-propos-about"):
        if key == "cat":
            nav.append(a(f"{base}{CAT_SLUG}/", "Carnet d’inspiration", "cat"))
        elif key == "penseurs":
            nav.append(a(f"{base}penseurs/", "Penseurs", "penseurs"))
        elif key in lab:
            nav.append(a(f"{base}{key}/", lab[key], key))
    return f"""<header class="site-header">
<div class="wrap header-in">
<a class="brand" href="{base}"><svg width="28" height="28" viewBox="0 0 28 28" aria-hidden="true"><rect x="0" y="0" width="12" height="28" fill="currentColor"/><rect x="16" y="0" width="12" height="12" fill="var(--accent)"/><rect x="16" y="16" width="12" height="12" fill="currentColor"/></svg><span>{E(SITE['name'])}</span></a>
<input type="checkbox" id="mn" class="menu-chk" aria-label="Ouvrir le menu"><label for="mn" class="menu-btn">Menu</label>
<nav class="main-nav" aria-label="Navigation principale">{''.join(nav)}<a class="btn-nav" href="{base}{CAT_SLUG}/#recherche">Rechercher</a></nav>
</div>
</header>
<main id="contenu">
"""


def jsonld_site():
    return {"@context": "https://schema.org", "@type": "WebSite", "name": SITE["name"],
            "url": SITE["url"] + "/", "inLanguage": "fr-FR", "description": SITE["tagline"],
            "publisher": {"@type": "Person", "name": SITE["author"]}}


def jsonld_article(p, url, image):
    d = {"@context": "https://schema.org", "@type": "BlogPosting", "headline": p["title"],
         "description": p["excerpt"], "inLanguage": "fr-FR",
         "datePublished": p["date"].strftime("%Y-%m-%d"),
         "author": {"@type": "Person", "name": SITE["author"]},
         "publisher": {"@type": "Person", "name": SITE["author"]},
         "mainEntityOfPage": {"@type": "WebPage", "@id": url},
         "isPartOf": {"@type": "Blog", "name": SITE["name"], "url": SITE["url"] + "/"}}
    if image:
        d["image"] = [image]
    if p.get("thinkers"):
        d["about"] = [{"@type": "Person", "name": n} for n in p["thinkers"]]
    return d


def subscribe_cta(base):
    """Bloc d'abonnement bien visible en fin d'article."""
    return (f'<section class="cta" aria-labelledby="cta-t"><p class="cta-k">Le Carnet, chaque samedi</p>'
            f'<h2 id="cta-t">Ce texte vous a parlé ?</h2>'
            f'<p class="cta-p">Recevez chaque nouvel article directement dans votre boîte mail : '
            f'une lecture pour penser le travail autrement, sans publicité.</p>'
            f'{follow_block(base, "abo-fin")}</section>')


def follow_block(base, ident="abo"):
    if SITE.get("newsletter_iframe"):
        ep = E(SITE["newsletter_iframe"])
        li = SITE["social"][0][1]
        return f"""<div class="follow" id="{ident}">
<form action="{ep}" method="post" data-nl data-alt="{ep}">
<label for="{ident}-mail">Restez informé(e) de mes derniers articles et ne manquez rien !</label>
<div class="row"><input id="{ident}-mail" name="EMAIL" type="email" required autocomplete="email" placeholder="Votre adresse e-mail"><button type="submit">Abonnez-vous</button></div>
<input type="text" name="email_address_check" value="" tabindex="-1" autocomplete="off" aria-hidden="true" style="position:absolute;left:-9999px;width:1px;height:1px;opacity:0">
<input type="hidden" name="locale" value="fr">
<p class="nl-msg" role="status" aria-live="polite"></p>
<p class="nl-note">Un e-mail par nouvel article. Désinscription possible à tout moment.</p>
</form>
<p class="follow-l"><a href="{E(li)}">LinkedIn</a> · <a href="{base}feed.xml">Flux RSS</a></p>
</div>"""
    if SITE["newsletter_action"]:
        return f"""<div class="follow" id="{ident}">
<form action="{E(SITE['newsletter_action'])}" method="post">
<label for="{ident}-mail">Restez informé(e) de mes derniers articles et ne manquez rien !</label>
<div class="row"><input id="{ident}-mail" name="email" type="email" required placeholder="Saisissez votre adresse e-mail…"><button type="submit">Abonnez-vous</button></div>
</form></div>"""
    li = SITE["social"][0][1]
    return f"""<div class="follow" id="{ident}">
<p class="follow-t">Suivre le carnet</p>
<p class="follow-l"><a href="{E(li)}">LinkedIn</a> · <a href="{base}feed.xml">Flux RSS</a></p>
</div>"""


def footer(base):
    soc = "".join(f'<a href="{E(u)}" rel="me noopener">{E(n)}</a>' for n, u in SITE["social"])
    pg = "".join(f'<a href="{base}{s}/">{E(l)}</a>' for s, l in PAGES_NAV)
    legal = "".join(f' · <a href="{base}{s}/">{E(l)}</a>' for s, l in LEGAL_PAGES)
    return f"""</main>
<footer class="site-footer">
<div class="wrap foot-in">
<div class="foot-brand"><p class="foot-name">{E(SITE['name'])}</p><p>{E(SITE['tagline'])}</p></div>
<nav aria-label="Pages"><a href="{base}{CAT_SLUG}/">Carnet d’inspiration</a>{pg}<a href="{base}penseurs/">Penseurs</a></nav>
<nav aria-label="Réseaux">{soc}<a href="{base}feed.xml">Flux RSS</a></nav>
</div>
<div class="foot-line"><div class="wrap">{E(SITE['url'].replace('https://', ''))}{legal}</div></div>
</footer>
<script src="{base}site.js" defer></script>
</body>
</html>
"""


def base_of(path):
    d = os.path.dirname(path)
    return "../" * (d.count("/") + 1) if d else ""


def write(out, path, content):
    fp = os.path.join(out, path)
    os.makedirs(os.path.dirname(fp) or out, exist_ok=True)
    with open(fp, "w", encoding="utf-8") as f:
        f.write(content)


def is_local(src):
    return not re.match(r"(https?:)?//|/|data:", src or "")


def img_src(src, base):
    """Image du dépôt (ex. images/photo.jpg) -> chemin relatif correct selon la page ; adresse externe inchangée."""
    return base + src if is_local(src) else src


def abs_src(src):
    """Adresse complète (pour les aperçus sur les réseaux sociaux)."""
    return SITE["url"] + "/" + src if is_local(src) else src


def plate(ex, cls="plate", base=""):
    if not ex:
        return ""
    cap = f"<figcaption>{E(ex['caption'])}</figcaption>" if ex["caption"] else ""
    return (f'<figure class="{cls}"><img src="{E(img_src(ex["src"], base))}" alt="{E(ex["alt"])}" loading="lazy" '
            f'referrerpolicy="no-referrer">{cap}</figure>')


def share(post, base):
    u = quote(SITE["url"] + "/" + post["url"], safe="")
    t = quote(post["title"], safe="")
    items = [("Bluesky", f"https://bsky.app/intent/compose?text={t}%20{u}"),
             ("LinkedIn", f"https://www.linkedin.com/sharing/share-offsite/?url={u}"),
             ("Facebook", f"https://www.facebook.com/sharer/sharer.php?u={u}"),
             ("X", f"https://x.com/intent/post?text={t}&url={u}"),
             ("E-mail", f"mailto:?subject={t}&body={u}")]
    return '<div class="share"><span>Partager</span>' + "".join(
        f'<a href="{h}" rel="noopener">{n}</a>' for n, h in items) + "</div>"


def comments_html(post):
    cs = post["comments"]
    if not cs:
        return ""
    by_parent = collections.defaultdict(list)
    for c in cs:
        by_parent[c["parent"]].append(c)

    def render(c, depth=0):
        kids = "".join(render(k, depth + 1) for k in by_parent.get(c["id"], []))
        return (f'<li class="comment"><p class="c-meta"><strong>{E(c["author"])}</strong> · {fdate(c["date"])}</p>'
                f'<div class="c-body">{c["html"]}</div>{("<ol>" + kids + "</ol>") if kids else ""}</li>')
    roots = [c for c in cs if c["parent"] == "0" or c["parent"] not in {x["id"] for x in cs}]
    n = len(cs)
    return (f'<section class="comments"><h2>{n} commentaire{"s" if n > 1 else ""}</h2><ol>'
            + "".join(render(c) for c in roots) + "</ol></section>")


def card(p, base, with_ex=True):
    ex = ""
    if with_ex and p["exergue"] and p["exergue"]["caption"]:
        ex = f'<p class="card-ex">Exergue : {E(short(p["exergue"]["caption"], 70))}</p>'
    return f"""<article class="card">
<p class="date">{fdate(p['date'])}</p>
<h3><a href="{base}{p['url']}">{E(p['title'])}</a></h3>
<p class="card-x">{E(p['excerpt'])}</p>{ex}
</article>"""


LOGO_COLORS = ["#1C1B18", "#E3DCCB", "#7A2E22", "#1C1B18", "#E3DCCB", "#1C1B18", "#E3DCCB", "#1C1B18"]
LOGO_BLOCKS = [(0, 0, 200, 240), (216, 0, 224, 150), (216, 166, 104, 74), (336, 166, 104, 74),
               (0, 256, 120, 264), (136, 256, 304, 120), (136, 392, 150, 128), (302, 392, 138, 128)]


def mosaic(posts, base=""):
    """Le logo en blocs, dont chaque bloc est l'œuvre d'un article récent."""
    tiles = []
    k = 0
    for p in posts:
        if not p["exergue"] or k >= len(LOGO_BLOCKS):
            continue
        x, y, w, h = LOGO_BLOCKS[k]
        ex = p["exergue"]
        cls = "mo mo-s" if w <= 110 else ("mo mo-n" if w <= 130 else "mo")
        tiles.append(
            f'<a class="{cls}" style="position:absolute;display:block;overflow:hidden;background:#D9D1BD;left:{x/440*100:.3f}%;top:{y/520*100:.3f}%;width:{w/440*100:.3f}%;height:{h/520*100:.3f}%" '
            f'href="{base}{p["url"]}" title="{E(p["title"])}">'
            f'<img style="position:absolute;left:0;top:0;width:100%;height:100%;object-fit:cover;display:block" src="{E(img_src(ex["src"], base))}" alt="{E(ex["alt"])}" loading="lazy">'
            f'<span class="mo-c">{E(short(p["title"], 40 if w <= 110 else 70))}</span></a>')
        k += 1
    return '<div class="mosaic" style="position:relative;width:100%;aspect-ratio:440/520" role="group" aria-label="Les œuvres des derniers articles">' + "".join(tiles) + '<svg class="mo-dot" viewBox="0 0 440 520" aria-hidden="true" focusable="false"><circle cx="208" cy="248" r="7.5"/></svg></div>'


def build(posts, pages, out, root=None):
    if os.path.isdir(out):
        for n in os.listdir(out):
            fp = os.path.join(out, n)
            shutil.rmtree(fp) if os.path.isdir(fp) else os.remove(fp)
    os.makedirs(out, exist_ok=True)
    if root and os.path.isdir(os.path.join(root, "images")):
        shutil.copytree(os.path.join(root, "images"), os.path.join(out, "images"),
                        ignore=shutil.ignore_patterns("*.txt", "*.md", ".*"))
    global OG_DEFAULT, CSS_V
    # page « L'Atelier des interstices » : fichier HTML autonome déposé dans pages/atelier.html
    atelier_src = os.path.join(root, "pages", "atelier.html") if root else ""
    has_atelier = bool(atelier_src) and os.path.isfile(atelier_src)
    if has_atelier and not any(s == "atelier" for s, _ in PAGES_NAV):
        PAGES_NAV.insert(1, ("atelier", "L’Atelier"))
    if has_atelier:
        write(out, "atelier/index.html", open(atelier_src, encoding="utf-8").read())
    CSS_V = hashlib.md5(CSS.encode("utf-8")).hexdigest()[:8]
    OG_DEFAULT = (SITE["url"] + "/images/og-default.jpg"
                  if os.path.isfile(os.path.join(out, "images", "og-default.jpg")) else None)
    write(out, "style.css", CSS)
    write(out, "site.js", JS)

    # penseurs
    tmap = collections.OrderedDict()
    for p in posts:
        for n in p["thinkers"]:
            tmap.setdefault(n, []).append(p)
    tlist = sorted(tmap.items(), key=lambda kv: (-len(kv[1]), kv[0]))

    # --- articles
    for i, p in enumerate(posts):
        path = p["url"] + "index.html"
        b = base_of(path)
        prev_p = posts[i + 1] if i + 1 < len(posts) else None   # plus ancien
        next_p = posts[i - 1] if i > 0 else None                # plus recent
        mins = max(1, math.ceil(p["words"] / 220))
        toc = ""
        if len(p["toc"]) >= 2:
            toc = ('<div class="side-block"><p class="side-t">Dans cet article</p><ol class="toc">' + "".join(
                f'<li><a href="#{s}"><span>{k:02d}</span>{E(t)}</a></li>' for k, (s, t) in enumerate(p["toc"], 1))
                + "</ol></div>")
        th = ""
        if p["thinkers"]:
            th = ('<div class="side-block"><p class="side-t">Penseurs cités</p><ul class="chips">' + "".join(
                f'<li><a href="{b}penseurs/{slugify(n)}/">{E(n)}</a></li>' for n in p["thinkers"]) + "</ul></div>")
        # --- « À lire ensuite » : articles publiés partageant le plus de penseurs (puis les plus proches en date)
        rel = ""
        if p["thinkers"]:
            mine = set(p["thinkers"])
            cand = []
            for q in posts:
                if q is p or q is prev_p or q is next_p:
                    continue
                common = mine & set(q["thinkers"])
                if len(common) >= 2 or (len(common) >= 1 and len(mine) <= 2):
                    cand.append((-len(common), abs((q["date"] - p["date"]).days), q))
            cand.sort(key=lambda t: (t[0], t[1]))
            pick = [c[2] for c in cand[:3]]
            if pick:
                rel = '<div class="more"><h2 class="more-t">À lire ensuite</h2><ol class="plist">' + "".join(
                    f'<li><a href="{b}{q["url"]}"><span class="pl-d">{fdate(q["date"])}</span>'
                    f'<span class="pl-t">{E(q["title"])}</span></a></li>' for q in pick) + "</ol></div>"
        nav_links = ""
        if prev_p:
            nav_links += (f'<a class="pn" href="{b}{prev_p["url"]}"><span>← Précédent · {fdate(prev_p["date"])}</span>'
                          f'{E(prev_p["title"])}</a>')
        if next_p:
            nav_links += (f'<a class="pn pn-r" href="{b}{next_p["url"]}"><span>Suivant · {fdate(next_p["date"])} →</span>'
                          f'{E(next_p["title"])}</a>')
        sf = ""
        body = re.sub(r'(<img [^>]*?src=")(?!https?:|//|/|data:)', lambda m: m.group(1) + b, p["body"])
        art_url = SITE["url"] + "/" + path.replace("index.html", "")
        art_img = abs_src(p["exergue"]["src"]) if p["exergue"] else None
        html_ = head(p["title"], p["excerpt"], path, b, art_img, True, jsonld_article(p, art_url, art_img or OG_DEFAULT))
        html_ += header(b, "cat")
        html_ += f"""<div class="wrap article-wrap">
<p class="crumb"><a href="{b}">Accueil</a> › <a href="{b}{CAT_SLUG}/">Carnet d’inspiration</a></p>
<div class="art-grid">
<article class="art-main">
<p class="eyebrow">{fdate(p['date'])} · {mins} min de lecture</p>
<h1 class="art-title">{E(p['title'])}</h1>
{plate(p['exergue'], base=b)}
<div class="prose">{body}</div>
{subscribe_cta(b)}
{share(p, b)}
{comments_html(p)}
{rel}
<nav class="pn-wrap" aria-label="Autres articles">{nav_links}</nav>
</article>
<aside class="art-side">{toc}{th}</aside>
</div>
</div>
"""
        html_ += footer(b)
        write(out, path, html_)

    # --- pages libres
    for slug, pg in pages.items():
        if slug not in [s for s, _ in PAGES_NAV] + [s for s, _ in LEGAL_PAGES]:
            continue
        path = pg["url"] + "index.html"
        b = base_of(path)
        desc = short(text_of(pg["body"]), 180)
        h = head(pg["title"], desc, path, b) + header(b, slug)
        h += f"""<div class="wrap page-wrap">
<h1 class="art-title">{E(pg['title'])}</h1>
<div class="prose">{pg['body']}</div>
{follow_block(b, 'abo') if slug == 'newsletter' else ''}
</div>"""
        h += footer(b)
        write(out, path, h)

    # --- ancienne page « Les Interstices à deux voix » : redirige vers « Commencer ici »
    dest = SITE["url"] + "/commencer-ici/"
    write(out, "les-interstices-a-deux-voix/index.html",
          '<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8"><title>Commencer ici</title>'
          f'<link rel="canonical" href="{dest}"><meta http-equiv="refresh" content="0; url={dest}">'
          '<meta name="robots" content="noindex"></head><body>'
          f'<p><a href="{dest}">Cette page a déménagé : commencer ici</a></p></body></html>')

    # --- rubrique + recherche
    byyear = collections.OrderedDict()
    for p in posts:
        byyear.setdefault(p["date"].year, []).append(p)
    path = f"{CAT_SLUG}/index.html"
    b = base_of(path)
    h = head("Carnet d’inspiration", "Tous les articles du carnet, du plus récent au plus ancien.", path, b) + header(b, "cat")
    h += f"""<div class="wrap list-wrap">
<p class="eyebrow">Rubrique</p>
<h1 class="art-title">Carnet d’inspiration</h1>
<p class="lede">{len(posts)} articles, du plus récent au plus ancien.</p>
<div class="search" id="recherche"><label for="q">Rechercher dans les titres, les extraits et les penseurs cités</label>
<input id="q" type="search" placeholder="Résonance, Arendt, autorité…" autocomplete="off"><p id="count" class="count" aria-live="polite"></p></div>
"""
    for y, ps in byyear.items():
        h += f'<section class="year"><h2>{y}</h2><ol class="plist">'
        for p in ps:
            ds = E(" ".join([p["title"], p["excerpt"]] + p["thinkers"]))
            h += (f'<li data-s="{ds}"><a href="{b}{p["url"]}"><span class="pl-d">{fdate(p["date"])}</span>'
                  f'<span class="pl-t">{E(p["title"])}</span></a></li>')
        h += "</ol></section>"
    h += "</div>" + footer(b)
    write(out, path, h)

    # --- penseurs
    path = "penseurs/index.html"
    b = base_of(path)
    h = head("Penseurs", "Les auteurs et penseurs convoqués dans le carnet.", path, b) + header(b, "penseurs")
    h += f"""<div class="wrap list-wrap"><p class="eyebrow">Index</p><h1 class="art-title">Penseurs croisés dans le carnet</h1>
<p class="lede">Chaque nom ouvre la liste des articles où il est convoqué.</p><ul class="chips big">"""
    for n, ps in tlist:
        h += f'<li><a href="{b}penseurs/{slugify(n)}/">{E(n)} <span>{len(ps)}</span></a></li>'
    h += "</ul></div>" + footer(b)
    write(out, path, h)
    for n, ps in tlist:
        path = f"penseurs/{slugify(n)}/index.html"
        b = base_of(path)
        h = head(n, (THINKER_INTROS.get(n) or f"Articles du carnet où {n} est convoqué.")[:200], path, b) + header(b, "penseurs")
        h += f'<div class="wrap list-wrap"><p class="crumb"><a href="{b}penseurs/">← Tous les penseurs</a></p><h1 class="art-title">{E(n)}</h1>'
        intro = THINKER_INTROS.get(n)
        if intro:
            h += f'<p class="lede">{E(intro)}</p><p class="count">{len(ps)} article{"s" if len(ps) > 1 else ""} du Carnet :</p><ol class="plist">'
        else:
            h += f'<p class="lede">{len(ps)} article{"s" if len(ps) > 1 else ""}.</p><ol class="plist">'
        for p in ps:
            h += (f'<li><a href="{b}{p["url"]}"><span class="pl-d">{fdate(p["date"])}</span>'
                  f'<span class="pl-t">{E(p["title"])}</span></a></li>')
        h += "</ol></div>" + footer(b)
        write(out, path, h)

    # --- accueil
    path = "index.html"
    b = ""
    top = posts[0]
    atelier_link = (' · <a href="atelier/">Pour les managers : l’Atelier →</a>' if any(s == "atelier" for s, _ in PAGES_NAV) else "")
    h = head("", SITE["tagline"], path, b, None, False, jsonld_site()) + header(b, "home")
    h += f"""<section class="wrap hero">
<div class="hero-t">
<p class="eyebrow">Philosophie · Management</p>
<h1>Un espace rare où philosophie et management se rencontrent, où les évidences se confrontent et où le sens se cherche dans les <em>interstices du réel</em>.</h1>
{follow_block(b, 'abo')}
<p class="start-link">Nouveau ici ? <a href="{b}commencer-ici/">Commencez par ces sept textes →</a>{atelier_link}</p>
</div>
<div class="hero-art">{mosaic(posts, b)}
<p>L’interstice : ce qui n’est pas complètement disponible.</p></div>
</section>
<section class="feature"><div class="wrap">
<p class="eyebrow muted">À la une · {fdate(top['date'])}</p>
<div class="feat-grid">
<div class="feat-fig">{plate(top['exergue'], 'plate') or '<div class="plate-empty"></div>'}</div>
<div class="feat-txt">
<h2><a href="{top['url']}">{E(top['title'])}</a></h2>
<p class="feat-x">{E(top['excerpt'])}</p>"""
    if len(top["toc"]) >= 2:
        h += '<p class="side-t">Dans cet article</p><ol class="toc">' + "".join(
            f'<li><a href="{top["url"]}#{s}"><span>{k:02d}</span>{E(t)}</a></li>' for k, (s, t) in enumerate(top["toc"], 1)) + "</ol>"
    h += f"""<a class="btn" href="{top['url']}">Lire l’article →</a>
</div></div></div></section>
<section class="wrap latest"><div class="sec-head"><h2>Dernières publications</h2><a href="{CAT_SLUG}/">Toutes les publications →</a></div>
<div class="cards">{''.join(card(p, b) for p in posts[1:5])}</div></section>
<section class="enter"><div class="wrap"><h2>Entrer dans le carnet</h2><div class="tiles">
<a href="{CAT_SLUG}/"><span>Rubrique · {len(posts)} articles</span><strong>Carnet d’inspiration</strong></a>"""
    for s, l in PAGES_NAV:
        h += f'<a href="{s}/"><span>Page</span><strong>{E(l)}</strong></a>'
    h += """</div></div></section>
<section class="wrap thinkers"><div class="th-t"><h2>Penseurs croisés dans le carnet</h2><p>Chaque nom ouvre la liste des articles où il est convoqué.</p></div>
<ul class="chips big">"""
    for n, ps in tlist[:16]:
        h += f'<li><a href="penseurs/{slugify(n)}/">{E(n)} <span>{len(ps)}</span></a></li>'
    h += '</ul></section>' + footer(b)
    write(out, path, h)

    # 404
    write(out, "404.html", head("Page introuvable", "Cette page n’existe pas.", "404.html", "/") + header("/") +
          '<div class="wrap page-wrap"><h1 class="art-title">Cette page est restée dans un interstice.</h1>'
          '<p class="lede"><a href="/">Revenir à l’accueil</a> ou <a href="/' + CAT_SLUG + '/">parcourir le carnet</a>.</p></div>' + footer("/"))

    # flux, plan du site, robots
    items = ""
    for p in posts[:30]:
        items += (f"<item><title>{E(p['title'])}</title><link>{SITE['url']}/{p['url']}</link>"
                  f"<guid>{SITE['url']}/{p['url']}</guid><pubDate>{p['date'].strftime('%a, %d %b %Y %H:%M:%S +0100')}</pubDate>"
                  f"<description>{E(p['excerpt'])}</description></item>")
    last = posts[0]["date"].strftime('%a, %d %b %Y %H:%M:%S +0100') if posts else ""
    write(out, "feed.xml", '<?xml version="1.0" encoding="UTF-8"?>\n'
          '<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">\n<channel>\n'
          f'<title>{E(SITE["name"])}</title>\n<link>{SITE["url"]}/</link>\n'
          f'<atom:link href="{SITE["url"]}/feed.xml" rel="self" type="application/rss+xml"/>\n'
          f'<description>{E(SITE["tagline"])}</description>\n<language>fr-FR</language>\n'
          f'<lastBuildDate>{last}</lastBuildDate>\n' + items.replace("</item>", "</item>\n") + '</channel>\n</rss>\n')
    urls = [""] + [p["url"] for p in posts] + [pg["url"] for s, pg in pages.items() if s in [x for x, _ in PAGES_NAV] + [x for x, _ in LEGAL_PAGES]] \
        + (["atelier/"] if any(s == "atelier" for s, _ in PAGES_NAV) else []) + [CAT_SLUG + "/", "penseurs/"] + [f"penseurs/{slugify(n)}/" for n, _ in tlist]
    write(out, "sitemap.xml", '<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
          + "".join(f"<url><loc>{SITE['url']}/{u}</loc></url>" for u in urls) + "</urlset>")
    write(out, "robots.txt", f"User-agent: *\nAllow: /\nSitemap: {SITE['url']}/sitemap.xml\n")
    return tlist


CSS = r"""
:root{--paper:#F3EFE6;--paper2:#EAE4D6;--ink:#1C1B18;--muted:#5E5A50;--accent:#7A2E22;--rule:#C9C0AA;
--display:'Fraunces',Georgia,serif;--text:'Newsreader',Georgia,serif;--ui:'Inter',system-ui,sans-serif}
*{box-sizing:border-box}
html{-webkit-text-size-adjust:100%}
body{margin:0;background:var(--paper);color:var(--ink);font-family:var(--text);font-size:18px;line-height:1.6}
[hidden]{display:none!important}
a{color:var(--accent)}a:hover{color:var(--ink)}
.skip{position:absolute;left:-999px;top:0;background:var(--ink);color:var(--paper);padding:12px 16px;z-index:10}
.skip:focus{left:0}
.wrap{max-width:1200px;margin:0 auto;padding-left:40px;padding-right:40px}
.eyebrow{margin:0 0 20px;font-family:var(--ui);font-size:12px;font-weight:600;letter-spacing:.14em;text-transform:uppercase;color:var(--accent)}
.eyebrow.muted{color:var(--muted)}
/* en-tete */
.site-header{border-bottom:1px solid var(--ink)}
.header-in{display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:12px 32px;padding-top:20px;padding-bottom:20px}
.brand{display:flex;align-items:center;gap:12px;text-decoration:none;color:var(--ink);min-height:44px;font-family:var(--display);font-size:24px;font-weight:500;letter-spacing:-.01em}
.main-nav{display:flex;flex-wrap:wrap;align-items:center;gap:0 26px;font-family:var(--ui);font-size:14px}
.main-nav a{color:var(--ink);text-decoration:none;padding:12px 0;border-bottom:2px solid transparent}
.main-nav a[aria-current=page]{border-bottom-color:var(--accent)}
.main-nav a:hover{border-bottom-color:var(--ink)}
.main-nav .btn-nav{background:var(--ink);color:var(--paper);padding:0 20px;min-height:44px;display:inline-flex;align-items:center;border:0}
.main-nav .btn-nav:hover{background:var(--accent);color:var(--paper)}
/* accueil */
.hero{display:flex;flex-wrap:wrap;align-items:center;gap:56px;padding-top:72px;padding-bottom:88px}
.hero-t{flex:1 1 520px;min-width:0}
.hero h1{margin:0;font-family:var(--display);font-weight:400;font-size:48px;line-height:1.14;letter-spacing:-.015em}
.hero h1 em{color:var(--accent)}
.hero-art{flex:0 1 400px;min-width:260px}
.mosaic{position:relative;width:100%;aspect-ratio:440/520}
.mo{position:absolute;display:block;overflow:hidden;background:#D9D1BD}
.mo img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;display:block;transition:transform .5s}
.mo:hover img,.mo:focus-visible img{transform:scale(1.06)}
.mo-c{position:absolute;left:0;right:0;bottom:0;padding:22px 10px 8px;background:linear-gradient(to top,rgba(28,27,24,.85),rgba(28,27,24,0));color:#F3EFE6;font-family:var(--display);font-size:13px;line-height:1.25;opacity:0;transition:opacity .25s}
.mo:hover .mo-c,.mo:focus-visible .mo-c{opacity:1}
.mo:focus-visible{outline:3px solid var(--accent);outline-offset:2px}
.mosaic{container-type:inline-size}
.mo-dot{position:absolute;left:0;top:0;width:100%;height:100%;pointer-events:none;z-index:3;overflow:hidden}.mo-dot circle{fill:var(--accent)}
.mo-s .mo-c{padding:14px 5px 5px;font-size:9.5px;font-size:2.35cqw;line-height:1.18;display:-webkit-box;-webkit-box-orient:vertical;-webkit-line-clamp:3;line-clamp:3;overflow:hidden}
.mo-n .mo-c{font-size:11px;padding:18px 8px 7px}
@media(max-width:700px){.mo-c{display:none}}
.hero-art svg{display:block;width:100%;height:auto}
.hero-art p{margin:16px 0 0;font-size:15px;font-style:italic;color:var(--muted)}
.follow{margin-top:48px;max-width:520px}
.follow label,.follow-t{display:block;margin:0 0 12px;font-size:17px;font-style:italic;color:var(--muted)}
.follow-l{margin:0;font-family:var(--ui);font-size:15px}
.follow-brevo{}.follow form{position:relative}.follow .nl-msg{margin:12px 0 0;font-family:var(--ui);font-size:15px;color:var(--ink)}.follow .nl-msg:empty{display:none}.follow .nl-note{margin:10px 0 18px;font-family:var(--ui);font-size:13px;color:var(--muted)}
.cta{margin:56px 0 8px;padding:36px 32px;background:var(--paper2);border-top:4px solid var(--accent)}
.cta-k{margin:0 0 8px;font-family:var(--ui);font-size:12px;font-weight:600;letter-spacing:.14em;text-transform:uppercase;color:var(--accent)}
.cta h2{margin:0 0 10px;font-family:var(--display);font-size:30px;line-height:1.2;font-weight:500}
.cta-p{margin:0 0 4px;font-size:18px;color:var(--muted)}
.cta .follow{margin-top:18px;max-width:none}
.cta .follow label{position:absolute;left:-9999px}
@media(max-width:600px){.cta{padding:28px 20px}.cta h2{font-size:25px}}
.follow .row{display:flex;flex-wrap:wrap;gap:8px}
.follow input{flex:1 1 240px;min-width:0;min-height:48px;padding:0 16px;border:1px solid var(--ink);border-radius:0;background:#FBF9F4;color:var(--ink);font-family:var(--ui);font-size:15px}
.follow button,.btn{min-height:48px;padding:0 24px;border:1px solid var(--ink);border-radius:0;background:var(--ink);color:var(--paper);font-family:var(--ui);font-size:15px;font-weight:500;cursor:pointer;text-decoration:none;display:inline-flex;align-items:center}
.btn:hover,.follow button:hover{background:var(--accent);border-color:var(--accent);color:var(--paper)}
.feature{background:var(--paper2);border-top:1px solid var(--ink);border-bottom:1px solid var(--ink)}
.feature .wrap{padding-top:72px;padding-bottom:72px}
.feat-grid{display:flex;flex-wrap:wrap;gap:56px;align-items:flex-start}
.feat-fig{flex:1 1 420px;min-width:0}.feat-txt{flex:1 1 440px;min-width:0}
.feat-txt h2{margin:0 0 20px;font-family:var(--display);font-weight:400;font-size:44px;line-height:1.12;letter-spacing:-.015em}
.feat-txt h2 a{color:var(--ink);text-decoration:none}.feat-txt h2 a:hover{color:var(--accent)}
.feat-x{margin:0 0 28px;font-size:20px;line-height:1.55}
.plate{margin:0}
.plate img{display:block;width:100%;max-height:420px;object-fit:cover;border:1px solid var(--ink);background:#D9D1BD}
.plate figcaption{margin-top:14px;font-size:17px;font-style:italic}
.plate-empty{height:340px;border:1px solid var(--ink);background:#D9D1BD}
.side-t{margin:0 0 12px;font-family:var(--ui);font-size:12px;font-weight:600;letter-spacing:.14em;text-transform:uppercase;color:var(--muted)}
.toc{margin:0 0 28px;padding:0;list-style:none;border-top:1px solid var(--ink);line-height:1.35}
.toc li{border-bottom:1px solid var(--rule)}
.toc a{display:flex;gap:14px;padding:11px 0;color:var(--ink);text-decoration:none;font-size:17px}
.toc a:hover{color:var(--accent)}
.toc span{font-family:var(--ui);font-size:13px;color:var(--accent);padding-top:3px}
.latest{padding-top:88px;padding-bottom:40px}
.sec-head{display:flex;flex-wrap:wrap;align-items:baseline;justify-content:space-between;gap:8px 24px;margin-bottom:40px}
.sec-head h2,.enter h2,.thinkers h2{margin:0;font-family:var(--display);font-weight:400;font-size:36px;letter-spacing:-.01em}
.sec-head a{font-family:var(--ui);font-size:14px;padding:12px 0}
.cards{display:flex;flex-wrap:wrap;gap:40px 32px}
.card{flex:1 1 250px;min-width:0;border-top:2px solid var(--ink);padding-top:20px}
.card .date{margin:0 0 12px;font-family:var(--ui);font-size:12px;color:var(--muted)}
.card h3{margin:0 0 14px;font-family:var(--display);font-weight:400;font-size:26px;line-height:1.2}
.card h3 a{color:var(--ink);text-decoration:none}.card h3 a:hover{color:var(--accent)}
.card-x{margin:0 0 14px;font-size:17px;font-style:italic;color:var(--muted)}
.card-ex{margin:0;font-family:var(--ui);font-size:12px;color:var(--muted)}
.enter{background:var(--ink);color:var(--paper);margin-top:48px}
.enter .wrap{padding-top:80px;padding-bottom:80px}.enter h2{margin-bottom:40px}
.tiles{display:flex;flex-wrap:wrap;gap:16px}
.tiles a{flex:1 1 240px;min-width:0;min-height:168px;padding:24px;border:1px solid var(--paper);color:var(--paper);text-decoration:none;display:flex;flex-direction:column;justify-content:space-between}
.tiles a:hover{background:var(--paper);color:var(--ink)}
.tiles span{font-family:var(--ui);font-size:12px;letter-spacing:.14em;text-transform:uppercase;color:#D9B8AE}
.tiles a:hover span{color:var(--accent)}
.tiles strong{font-family:var(--display);font-weight:400;font-size:26px;line-height:1.2}
.thinkers{display:flex;flex-wrap:wrap;gap:40px 64px;align-items:flex-start;padding-top:88px;padding-bottom:88px}
.th-t{flex:1 1 280px}.th-t p{margin:16px 0 0;color:var(--muted);font-size:17px}
.thinkers .chips{flex:2 1 480px}
.chips{margin:0;padding:0;list-style:none;display:flex;flex-wrap:wrap;gap:8px}
.chips a{display:inline-flex;align-items:center;gap:8px;min-height:44px;padding:0 14px;border:1px solid var(--ink);color:var(--ink);text-decoration:none;font-family:var(--ui);font-size:13px}
.chips a:hover{background:var(--ink);color:var(--paper)}
.chips.big a{padding:0 18px;font-size:14px}
.chips a span{color:var(--muted);font-size:12px}.chips a:hover span{color:var(--paper)}
/* articles */
.article-wrap{padding-top:40px;padding-bottom:88px}
.crumb{margin:0 0 24px;font-family:var(--ui);font-size:14px;color:var(--muted)}
.crumb a{display:inline-block;padding:8px 0}
.art-grid{display:flex;flex-wrap:wrap;gap:56px;align-items:flex-start}
.art-main{flex:1 1 560px;min-width:0;max-width:720px}
.art-side{flex:0 1 280px;min-width:240px}
.art-title{margin:0 0 36px;font-family:var(--display);font-weight:400;font-size:52px;line-height:1.08;letter-spacing:-.02em}
.art-main .plate{margin-bottom:44px}
.side-block{padding:0 0 28px;margin:0 0 28px;border-bottom:1px solid var(--ink)}
.side-block .toc{margin-bottom:0}
.prose{font-size:21px;line-height:1.65}
.prose p{margin:0 0 1.15em}
.prose .standfirst{font-size:24px;line-height:1.5;color:var(--muted);margin-bottom:1.4em}
.prose h2{margin:2.2em 0 .7em;padding-top:1.2em;border-top:1px solid var(--ink);font-family:var(--display);font-weight:400;font-size:34px;line-height:1.2;letter-spacing:-.01em}
.prose h3{margin:1.8em 0 .6em;font-family:var(--display);font-weight:500;font-size:26px;line-height:1.25}
.prose h4,.prose h5,.prose h6{margin:1.6em 0 .5em;font-family:var(--display);font-size:21px}
.prose blockquote{margin:1.6em 0;padding:4px 0 4px 28px;border-left:3px solid var(--accent);font-family:var(--display);font-style:italic;font-weight:300;font-size:27px;line-height:1.35}
.prose blockquote p{margin:0 0 .6em}
.prose ul,.prose ol{margin:0 0 1.2em;padding-left:1.3em}.prose li{margin-bottom:.4em}
.prose hr{border:0;height:12px;margin:2.4em 0;background:linear-gradient(90deg,var(--ink) 0 28px,transparent 28px 36px,var(--accent) 36px 52px,transparent 52px 60px,var(--ink) 60px 88px) no-repeat}
.prose figure{margin:1.8em 0}
.prose img{max-width:100%;height:auto}
.prose figcaption{margin-top:10px;font-size:16px;font-style:italic;color:var(--muted)}
.prose .wp-block-gallery{display:flex;flex-wrap:wrap;gap:12px}
.prose .wp-block-gallery figure{flex:1 1 220px;margin:0}
.prose a{overflow-wrap:anywhere}
.page-wrap{padding-top:64px;padding-bottom:88px;max-width:1000px}
.wp-block-columns{display:flex;flex-wrap:wrap;gap:40px}
.wp-block-column{flex:1 1 280px!important;min-width:0}
.wp-block-cover{position:relative;display:flex;align-items:center;justify-content:center;min-height:260px;overflow:hidden;background:var(--ink);margin:0 0 1.6em}
.wp-block-cover__image-background{position:absolute;inset:0;width:100%;height:100%;object-fit:cover}
.wp-block-cover__background{position:absolute;inset:0;background:rgba(28,27,24,.55)}
.wp-block-cover__inner-container{position:relative;z-index:1;color:var(--paper);text-align:center;padding:24px}
.wp-block-cover__inner-container p{margin:0;font-family:var(--display);font-size:44px;letter-spacing:.04em}
.aligncenter,.has-text-align-center{text-align:center}
.contact-note{font-family:var(--ui);font-size:16px}
.share{margin-top:32px;display:flex;flex-wrap:wrap;align-items:center;gap:0 20px;font-family:var(--ui);font-size:14px}
.share span{color:var(--muted)}.share a{padding:12px 0;color:var(--ink)}.share a:hover{color:var(--accent)}
.comments{margin-top:48px;border-top:1px solid var(--ink);padding-top:28px}
.comments h2{margin:0 0 20px;font-family:var(--display);font-weight:400;font-size:28px}
.comments ol{list-style:none;margin:0;padding:0}.comments ol ol{margin:12px 0 0 24px;border-left:1px solid var(--rule);padding-left:20px}
.comment{margin:0 0 24px}.c-meta{margin:0 0 6px;font-family:var(--ui);font-size:13px;color:var(--muted)}
.c-body{font-size:18px}.c-body p{margin:0 0 .6em}
.pn-wrap{margin-top:56px;display:flex;flex-wrap:wrap;gap:16px}
.pn{flex:1 1 260px;display:block;padding:22px;border:1px solid var(--ink);color:var(--ink);text-decoration:none;font-family:var(--display);font-size:22px;line-height:1.25}
.pn:hover{background:var(--ink);color:var(--paper)}
.pn span{display:block;margin-bottom:8px;font-family:var(--ui);font-size:12px;letter-spacing:.1em;text-transform:uppercase;color:var(--muted)}
.pn:hover span{color:#D9B8AE}.pn-r{text-align:right}
/* listes */
.list-wrap{padding-top:64px;padding-bottom:88px}
.lede{margin:-12px 0 32px;font-size:20px;color:var(--muted)}
.search{max-width:560px;margin:0 0 40px}
.search label{display:block;margin-bottom:8px;font-family:var(--ui);font-size:13px;color:var(--muted)}
.search input{width:100%;min-height:52px;padding:0 16px;border:1px solid var(--ink);border-radius:0;background:#FBF9F4;color:var(--ink);font-family:var(--ui);font-size:16px}
.count{margin:10px 0 0;font-family:var(--ui);font-size:13px;color:var(--muted)}
.year h2{margin:40px 0 12px;font-family:var(--display);font-weight:400;font-size:32px;border-bottom:1px solid var(--ink);padding-bottom:8px}
.more{margin:56px 0 8px}.more-t{font-family:var(--display);font-weight:400;font-size:26px;margin:0 0 12px}
.plist{margin:0;padding:0;list-style:none}
.plist li{border-bottom:1px solid var(--rule)}
.plist a{display:flex;flex-wrap:wrap;gap:4px 24px;padding:14px 0;color:var(--ink);text-decoration:none}
.plist a:hover .pl-t{color:var(--accent)}
.pl-d{flex:0 0 150px;font-family:var(--ui);font-size:13px;color:var(--muted);padding-top:5px}
.pl-t{flex:1 1 320px;font-family:var(--display);font-size:22px;line-height:1.25}
/* pied */
.site-footer{border-top:1px solid var(--ink);background:var(--paper2)}
.foot-in{display:flex;flex-wrap:wrap;gap:40px 64px;padding-top:64px;padding-bottom:64px}
.foot-brand{flex:1 1 320px;min-width:0;font-size:16px;color:var(--muted);max-width:420px}
.foot-name{margin:0 0 12px;font-family:var(--display);font-size:26px;font-weight:500;color:var(--ink)}
.foot-in nav{flex:0 1 220px;display:flex;flex-direction:column;font-family:var(--ui);font-size:14px}
.foot-in nav a{color:var(--ink);text-decoration:none;padding:10px 0}.foot-in nav a:hover{color:var(--accent)}
.count{font-family:var(--ui);font-size:14px;color:var(--ink);margin:22px 0 6px;opacity:.75}
.start-link{margin:18px 0 0;font-family:var(--ui);font-size:15px}.start-link a{color:var(--accent);font-weight:500}
.foot-line a{color:inherit;text-decoration:underline;text-underline-offset:3px}.foot-line a:hover{color:var(--accent)}
.foot-line{border-top:1px solid var(--rule);font-family:var(--ui);font-size:12px;color:var(--muted);padding:20px 0}
.menu-chk,.menu-btn{display:none}
@media (max-width:720px){
.wrap{padding-left:20px;padding-right:20px}
.header-in{padding-top:14px;padding-bottom:14px;gap:0 16px}
.brand{flex:1 1 0;min-width:0}.brand span{font-size:19px;line-height:1.2}
.menu-btn{margin-left:auto;flex:none;display:inline-flex;align-items:center;min-height:44px;padding:0 18px;border:1px solid var(--ink);font-family:var(--ui);font-size:15px;font-weight:500;cursor:pointer;color:var(--ink)}
.menu-chk{position:absolute;opacity:0;width:1px;height:1px;display:block}
.menu-chk:focus-visible+.menu-btn{outline:3px solid var(--accent);outline-offset:2px}
.menu-chk:checked+.menu-btn{background:var(--ink);color:var(--paper)}
.main-nav{display:none;flex-basis:100%;flex-direction:column;align-items:stretch;gap:0;margin-top:8px;border-top:1px solid var(--rule)}
.menu-chk:checked~.main-nav{display:flex}
.main-nav a{padding:14px 0;border-bottom:1px solid var(--rule)}
.main-nav a[aria-current=page]{color:var(--accent);border-bottom-color:var(--rule)}
.main-nav .btn-nav{margin-top:14px;justify-content:center;border-bottom:0}
.hero{flex-direction:column;align-items:stretch;flex-wrap:nowrap;padding-top:28px;padding-bottom:48px;gap:0}
.hero-t{display:contents}
.hero .eyebrow{order:1;margin:0 0 12px}.hero h1{order:2;font-size:27px;line-height:1.2;margin:0 0 24px}
.hero-art{order:3;flex:none;min-width:0;margin:0 0 28px}.hero-art p{font-size:13px;margin-top:10px}
.hero .follow{order:4;margin-top:0}
.hero .start-link{order:5}
.follow .row{flex-wrap:nowrap}.follow input{flex:1 1 auto;min-width:0;padding:0 12px}.follow button{padding:0 16px;flex:none}
.follow-t,.follow label{font-size:16px}
.feat-txt h2{font-size:32px}.art-title{font-size:36px}.prose{font-size:19px}.prose h2{font-size:28px}
.prose blockquote{font-size:22px}.feature .wrap{padding-top:48px;padding-bottom:48px}.feat-grid{gap:32px}
.enter .wrap,.thinkers{padding-top:56px;padding-bottom:56px}.latest{padding-top:56px}.pn-r{text-align:left}
.pl-d{flex-basis:100%}
}
"""

JS = r"""(function(){
[].forEach.call(document.querySelectorAll('form[data-nl]'),function(f){
 f.addEventListener('submit',function(e){
  e.preventDefault();
  var msg=f.querySelector('.nl-msg'),mail=f.querySelector('input[name=EMAIL]');
  msg.textContent='Envoi en cours…';
  fetch(f.action,{method:'POST',body:new FormData(f),mode:'no-cors'}).then(function(){
   msg.textContent='Merci ! Un e-mail de confirmation vient de vous être envoyé : cliquez sur le lien qu’il contient pour finaliser votre inscription.';
   mail.value='';
  }).catch(function(){
   msg.innerHTML='Un problème est survenu. <a href="'+f.getAttribute('data-alt')+'">Ouvrir le formulaire d’inscription</a>.';
  });
 });
});
})();
(function(){
var q=document.getElementById('q');if(!q)return;
var items=[].slice.call(document.querySelectorAll('[data-s]'));
var years=[].slice.call(document.querySelectorAll('.year'));
var count=document.getElementById('count');
function norm(s){return s.normalize('NFD').replace(/[̀-ͯ]/g,'').toLowerCase();}
function run(){
 var v=norm(q.value.trim()),n=0;
 items.forEach(function(el){var ok=!v||norm(el.getAttribute('data-s')).indexOf(v)>-1;el.hidden=!ok;if(ok)n++;});
 years.forEach(function(y){y.hidden=!y.querySelector('li:not([hidden])');});
 count.textContent=v?(n+' résultat'+(n>1?'s':'')):'';
}
q.addEventListener('input',run);
var m=location.search.match(/[?&]q=([^&]+)/);
if(m){q.value=decodeURIComponent(m[1].replace(/\+/g,' '));}
run();
if(location.hash==='#recherche'){q.focus();}
})();

(function(){
var svg=document.querySelector('.mo-dot');if(!svg)return;
var dot=svg.querySelector('circle'),R=7.5,I=R+1;
var N={A:[208,I],B:[208,158],C:[208,248],D:[328,158],E:[328,248],F:[440-I,158],G:[I,248],H:[440-I,248],I:[128,248],J:[128,384],K:[128,520-I],L:[294,384],M:[440-I,384],N:[294,520-I]};
var E=[['A','B'],['B','C'],['B','D'],['D','F'],['D','E'],['G','I'],['I','C'],['C','E'],['E','H'],['I','J'],['J','K'],['J','L'],['L','M'],['L','N']];
var adj={};E.forEach(function(e){(adj[e[0]]=adj[e[0]]||[]).push(e[1]);(adj[e[1]]=adj[e[1]]||[]).push(e[0])});
var ENDS=['A','F','G','H','K','M','N'],seen={};
var still=matchMedia('(prefers-reduced-motion:reduce)').matches;
function put(p){dot.setAttribute('cx',p[0]);dot.setAttribute('cy',p[1])}
put(N.C);if(still)return;
function path(a,b){var prev={},q=[a],i=0;prev[a]=null;while(i<q.length){var u=q[i++];if(u===b)break;adj[u].forEach(function(v){if(!(v in prev)){prev[v]=u;q.push(v)}})}var r=[],c=b;while(c!==null){r.unshift(c);c=prev[c]}return r}
function pick(a){return a[Math.floor(Math.random()*a.length)]}
var cur='C',lastP='',wp=[];
function plan(){var pats=['tour','tour','tour','rot','cross'].filter(function(p){return p!==lastP}),p=pick(pats);lastP=p;
 if(p==='tour'){var n=1+Math.floor(Math.random()*2);for(var k=0;k<n;k++){var e=ENDS.slice().sort(function(a,b){return (seen[a]||0)+Math.random()*.9-((seen[b]||0)+Math.random()*.9)})[0];if(e===cur)e=pick(ENDS.filter(function(x){return x!==cur}));seen[e]=(seen[e]||0)+1;var pa=path(cur,e);pa.shift();pa.forEach(function(x){wp.push(x)});cur=e;var back=adj[e][0];wp.push(back);cur=back}}
 else if(p==='rot'){var pa=path(cur,'B');pa.shift();pa.forEach(function(x){wp.push(x)});var ring=['B','D','E','C'],d=Math.random()<.5?1:-1,t=1+Math.floor(Math.random()*2);for(var k=1;k<=4*t;k++)wp.push(ring[(d*k+40)%4]);cur=ring[(d*4*t+40)%4]}
 else{var pr=pick([['G','H'],['H','G'],['M','G'],['K','A'],['N','F'],['A','K']]);var pa=path(cur,pr[0]);pa.shift();pa.forEach(function(x){wp.push(x)});var pb=path(pr[0],pr[1]);pb.shift();pb.forEach(function(x){wp.push(x)});cur=pr[1];var bk=adj[cur][0];wp.push(bk);cur=bk}}
var from=N.C,to=null,t0=0,dur=1,clock=0,last=null;
function ease(e){return e*e*(3-2*e)}
function step(T){if(last!==null)clock+=Math.min(T-last,100);last=T;var t=clock;
 if(!to||t-t0>=dur){if(to)from=to;if(!wp.length)plan();var id=wp.shift();to=N[id];var edge=ENDS.indexOf(id)>=0||ENDS.some(function(z){return N[z]===from});
  var dist=Math.hypot(to[0]-from[0],to[1]-from[1]);t0=t+(edge&&Math.random()<.6?120+Math.random()*300:0);dur=Math.max(380,dist*(8+Math.random()*8))}
 var e=ease(Math.max(0,Math.min(1,(t-t0)/dur)));put([from[0]+(to[0]-from[0])*e,from[1]+(to[1]-from[1])*e]);requestAnimationFrame(step)}
requestAnimationFrame(step);
})();
"""

if __name__ == "__main__":
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    root = sys.argv[1] if len(sys.argv) > 1 else here
    out = sys.argv[2] if len(sys.argv) > 2 else os.path.join(root, "site")
    today = datetime.date.fromisoformat(sys.argv[3]) if len(sys.argv) > 3 else datetime.date.today()
    posts, pages = load(root, today)
    tl = build(posts, pages, out, root)
    print(f"{len(posts)} articles, {len(pages)} pages, {len(tl)} penseurs -> {out}")
