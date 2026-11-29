#!/usr/bin/env python3
"""Cree un nouvel article a partir du modele.

Usage :  python3 outils/nouvel_article.py "Titre de l'article" [AAAA-MM-JJ]

Sans date, l'article est date d'aujourd'hui. Avec une date future, il sera publie
ce jour-la (a la prochaine construction automatique du site).
"""
import sys, os, re, datetime, unicodedata


def slugify(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    title = sys.argv[1].strip()
    date = sys.argv[2] if len(sys.argv) > 2 else datetime.date.today().isoformat()
    datetime.date.fromisoformat(date)  # leve une erreur claire si le format est faux
    words = slugify(title).split("-")
    slug = "-".join(words[:9]) if len(words) > 9 else "-".join(words)
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    path = os.path.join(root, "articles", f"{date}-{slug}.md")
    if os.path.exists(path):
        sys.exit(f"Ce fichier existe déjà : {path}")
    with open(path, "w", encoding="utf-8") as f:
        f.write(f"""---
titre: {title}
date: {date} 07:00
slug: {slug}
exergue:
exergue_legende:
exergue_alt:
---

*Phrase d’accroche en italique, sous le titre (facultative).*

Premier paragraphe.

## Premier intertitre

Suite du texte.
""")
    print("Créé :", os.path.relpath(path, root))


if __name__ == "__main__":
    main()
