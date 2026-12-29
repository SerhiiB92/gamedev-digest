"""Checks every issue and renders the static site into _site/.

Ukrainian lives at the root, English mirrors it under en/.
"""
import re, shutil, sys
from datetime import date
from html import escape as e

from common import ROOT, digests, parse_iso, site_url

OUT = ROOT / "_site"
ART = ROOT / "assets" / "art"
TEXT = ("tag", "title", "brief", "news", "context", "impact")
MONTHS = {
    "uk": "січня лютого березня квітня травня червня липня серпня вересня жовтня листопада грудня".split(),
    "en": "January February March April May June July August September October November December".split(),
}
UI = {
    "uk": {"name": "Вівторковий патч", "issues": "Усі випуски", "for": "Випуск за", "context": "Контекст", "impact": "Що це змінює",
           "source": "Джерело", "also": "Також писали", "prev": "Попередній випуск", "toc": "У цьому випуску", "langs": "Мова сайту",
           "about": "Головні новини геймдеву за тиждень: що сталося, звідки ноги ростуть і що це змінює.",
           "when": "Новий випуск щовівторка.",
           "made": "Тексти готує ШІ-редактор за матеріалами видань, картинки теж намальовані ШІ. Першоджерело є під кожною новиною."},
    "en": {"name": "Tuesday Patch", "issues": "All issues", "for": "Issue for", "context": "Context", "impact": "What it changes",
           "source": "Source", "also": "Also covered by", "prev": "Previous issue", "toc": "In this issue", "langs": "Site language",
           "about": "The week's main game development news: what happened, how we got here and what it changes.",
           "when": "A new issue every Tuesday.",
           "made": "Texts are written by an AI editor based on published reporting, and the pictures are AI-made too. The original source is linked under every story."},
}


def pic(i):
    """A drawn picture if there is one, otherwise a simple icon of that name."""
    return next((f"{i.get('art')}{x}" for x in (".jpg", ".svg") if (ART / f"{i.get('art')}{x}").exists()), None)


def human(iso, lang="uk", year=True):
    d = date.fromisoformat(iso[:10])
    return f"{d.day} {MONTHS[lang][d.month - 1]}" + (f" {d.year}" if year else "")


def period(a, b, lang):
    x, y = date.fromisoformat(a[:10]), date.fromisoformat(b[:10])
    if (x.year, x.month) == (y.year, y.month):
        return f"{x.day}–{human(b, lang)}"
    return f"{human(a, lang, x.year != y.year)} – {human(b, lang)}"


def count(n, lang):
    if lang == "en":
        return f"{n} stories"
    if n % 10 == 1 and n % 100 != 11:
        return f"{n} новина"
    return f"{n} " + ("новини" if n % 10 in (2, 3, 4) and n % 100 not in (12, 13, 14) else "новин")


def tr(obj, lang):
    """The issue or story in the given language."""
    return {**obj, **obj["en"]} if lang == "en" else obj


def check(d):
    errs = [f"missing {k}" for k in ("date", "title", "intro", "collected_from", "collected_until", "items") if not d.get(k)]
    if errs:
        return errs
    date.fromisoformat(d["date"]), parse_iso(d["collected_from"]), parse_iso(d["collected_until"])
    if not 5 <= len(d["items"]) <= 10:
        errs.append(f"{len(d['items'])} items, need 5 to 10")
    urls = [i.get("source", {}).get("url", "") for i in d["items"]]
    if len(set(urls)) != len(urls):
        errs.append("the same source link is used twice")
    for k in ("title", "intro"):
        if not d.get("en", {}).get(k):
            errs.append(f"missing English {k}")
    for n, i in enumerate(d["items"], 1):
        for lang, t in (("uk", i), ("en", i.get("en", {}))):
            for k in TEXT:
                if not t.get(k, "").strip():
                    errs.append(f"item {n}: empty {lang} {k}")
                elif re.search(r"[ыэъё]" if lang == "uk" else r"[а-яіїєґ]", t[k], re.I):
                    errs.append(f"item {n}: wrong language in {lang} {k}")
            if len(t.get("brief", "")) > 90:
                errs.append(f"item {n}: {lang} brief is longer than 90 characters")
            if len(t.get("news", "")) < 120:
                errs.append(f"item {n}: {lang} news is too short to be more than a headline")
        if not pic(i):
            errs.append(f"item {n}: no picture assets/art/{i.get('art')}.jpg or .svg")
        if not re.match(r"https?://\S+$", i.get("source", {}).get("url", "")) or not i["source"].get("name"):
            errs.append(f"item {n}: bad source")
    return errs


def page(lang, path, title, desc, body, image=None):
    """path is the page's address inside its language, for example '2026-12-29/'."""
    t = UI[lang]
    here = ("en/" if lang == "en" else "") + path
    root = "../" * here.count("/")
    home = root + ("en/" if lang == "en" else "")
    tab = lambda code, label, href: (f'<a href="{href or "./"}" lang="{code}" hreflang="{code}"'
                                     + (' aria-current="true"' if code == lang else "") + f">{label}</a>")
    full = site_url()
    return f"""<!doctype html>
<html lang="{lang}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)}</title>
<meta name="description" content="{e(desc)}">
<meta property="og:title" content="{e(title)}">
<meta property="og:description" content="{e(desc)}">
<meta property="og:type" content="article">
{f'<meta property="og:image" content="{e(full)}/art/{image}"><meta name="twitter:card" content="summary_large_image">' if image else ""}
<meta property="og:url" content="{e(full)}/{here}">
<link rel="alternate" hreflang="uk" href="{e(full)}/{path}">
<link rel="alternate" hreflang="en" href="{e(full)}/en/{path}">
<link rel="icon" href="data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'><rect width='32' height='32' rx='7' fill='%232438D6'/><path d='M13 7h6v6h6v6h-6v6h-6v-6H7v-6h6z' fill='%23FFD83D'/></svg>">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Onest:wght@400;500;700&family=Unbounded:wght@500;700&display=swap">
<link rel="stylesheet" href="{root}style.css">
</head>
<body>
<div class="bar"><div class="wrap">
<a class="logo" href="{home or './'}">{t['name']}</a>
<nav class="langs" aria-label="{t['langs']}">{tab('uk', 'Українська', root + path)}{tab('en', 'English', root + 'en/' + path)}</nav>
<a class="all" href="{home}archive/">{t['issues']}</a>
</div></div>
{body}
<footer class="wrap"><p>{e(t['about'])} {t['when']}</p><p>{t['made']}</p></footer>
</body>
</html>
"""


def card(n, i, root):
    return f"""<li><a href="#n{n}"><img src="{root}art/{pic(i)}" alt="" width="960" height="600">
<span><strong>{e(i['title'])}</strong><em>{e(i['brief'])}</em></span></a></li>"""


def story(n, i, lang, root):
    t = UI[lang]
    also = f'<span class="also">{t["also"]}: {e(", ".join(i["also"]))}</span>' if i.get("also") else ""
    note = " (in Ukrainian)" if lang == "en" and i["source"].get("lang") == "uk" else ""
    return f"""<article id="n{n}">
<img src="{root}art/{pic(i)}" alt="" width="960" height="600" loading="lazy">
<div>
<p class="tag">{e(i['tag'])}</p>
<h2>{e(i['title'])}</h2>
<p>{e(i['news'])}</p>
<h3>{t['context']}</h3>
<p>{e(i['context'])}</p>
<div class="impact"><h3>{t['impact']}</h3>
<p>{e(i['impact'])}</p></div>
<p class="src"><a href="{e(i['source']['url'])}" target="_blank" rel="noopener">{t['source']}: {e(i['source']['name'])}{note}</a>{also}</p>
</div>
</article>"""


def issue(d, older, lang, path):
    t, d = UI[lang], tr(d, lang)
    root = "../" * (("en/" if lang == "en" else "") + path).count("/")
    home = root + ("en/" if lang == "en" else "")
    items = [tr(i, lang) for i in d["items"]]
    cards = "\n".join(card(n, i, root) for n, i in enumerate(items, 1))
    body = "\n".join(story(n, i, lang, root) for n, i in enumerate(items, 1))
    prev = f'<p class="older"><a href="{home}{older["date"]}/">{t["prev"]}: {e(tr(older, lang)["title"])}</a></p>' if older else ""
    # Rows of four; the leftover stories (n % 4) become bigger cards on top.
    return f"""<header class="hero"><div class="wrap">
<p class="when">{t['for']} {period(d['collected_from'], d['collected_until'], lang)}</p>
<h1>{e(d['title'])}</h1>
<p class="intro">{e(d['intro'])}</p>
</div></header>
<main class="wrap">
<ol class="cards lead{len(items) % 4}{' odd' if len(items) % 2 else ''}" aria-label="{t['toc']}">
{cards}
</ol>
{body}
{prev}
</main>"""


def write(lang, path, html):
    p = OUT / ("en" if lang == "en" else "") / path / "index.html"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(html, "utf-8")


def main():
    ds = digests()
    bad = [f"{d.get('date', '?')}: {x}" for d in ds for x in check(d)]
    if bad:
        sys.exit("\n".join(bad))
    if not ds:
        sys.exit("no digests")
    shutil.rmtree(OUT, ignore_errors=True)
    shutil.copytree(ROOT / "assets", OUT)
    (OUT / ".nojekyll").touch()
    for lang, t in UI.items():
        for n, d in enumerate(ds):
            older = ds[n + 1] if n + 1 < len(ds) else None
            x = tr(d, lang)
            for path in [f"{d['date']}/"] + ([""] if n == 0 else []):
                write(lang, path, page(lang, path, f"{x['title']} | {t['name']}", x["intro"], issue(d, older, lang, path), pic(d["items"][0])))
        rows = "\n".join(
            f'<li><a href="../{d["date"]}/"><span>{human(d["date"], lang)}</span><strong>{e(tr(d, lang)["title"])}</strong>'
            f'<em>{count(len(d["items"]), lang)}</em></a></li>' for d in ds)
        write(lang, "archive/", page(lang, "archive/", f"{t['issues']} | {t['name']}", t["about"],
              f'<main class="wrap"><h1 class="plain">{t["issues"]}</h1><ul class="archive">{rows}</ul></main>'))
    print(f"built {len(ds)} issue(s) in {len(UI)} languages")


if __name__ == "__main__":
    main()
