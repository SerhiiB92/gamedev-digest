"""Checks every issue and renders the static site into _site/."""
import os, re, shutil, sys
from datetime import date
from html import escape as e

from common import ROOT, digests, parse_iso

OUT = ROOT / "_site"
SITE = os.environ.get("SITE_URL", "").rstrip("/")
NAME = "Вівторковий патч"
ABOUT = "Головні новини геймдеву за тиждень: що сталося, звідки ноги ростуть і що це змінює."
MONTHS = "січня лютого березня квітня травня червня липня серпня вересня жовтня листопада грудня".split()


def human(iso, year=True):
    d = date.fromisoformat(iso[:10])
    return f"{d.day} {MONTHS[d.month - 1]}" + (f" {d.year}" if year else "")


def period(a, b):
    a, b = date.fromisoformat(a[:10]), date.fromisoformat(b[:10])
    if (a.year, a.month) == (b.year, b.month):
        return f"{a.day}–{human(b.isoformat())}"
    return f"{human(a.isoformat(), a.year != b.year)} – {human(b.isoformat())}"


def plural(n, one, few, many):
    if n % 10 == 1 and n % 100 != 11:
        return one
    return few if n % 10 in (2, 3, 4) and n % 100 not in (12, 13, 14) else many


def check(d):
    errs = []
    for k in ("date", "title", "intro", "collected_from", "collected_until", "items"):
        if not d.get(k):
            errs.append(f"missing {k}")
    if errs:
        return errs
    date.fromisoformat(d["date"]), parse_iso(d["collected_from"]), parse_iso(d["collected_until"])
    if not 5 <= len(d["items"]) <= 10:
        errs.append(f"{len(d['items'])} items, need 5 to 10")
    urls = [i.get("source", {}).get("url", "") for i in d["items"]]
    if len(set(urls)) != len(urls):
        errs.append("the same source link is used twice")
    for n, i in enumerate(d["items"], 1):
        for k in ("tag", "title", "news", "context", "impact"):
            if not i.get(k, "").strip():
                errs.append(f"item {n}: empty {k}")
            elif re.search(r"[ыэъё]", i[k], re.I):
                errs.append(f"item {n}: Russian letters in {k}")
        if not re.match(r"https?://\S+$", i.get("source", {}).get("url", "")) or not i["source"].get("name"):
            errs.append(f"item {n}: bad source")
        if len(i.get("news", "")) < 120:
            errs.append(f"item {n}: news is too short to be more than a headline")
    return errs


def page(title, desc, body, depth, path):
    up = "../" * depth
    og = f'<meta property="og:url" content="{e(SITE)}/{path}">' if SITE else ""
    return f"""<!doctype html>
<html lang="uk">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)}</title>
<meta name="description" content="{e(desc)}">
<meta property="og:title" content="{e(title)}">
<meta property="og:description" content="{e(desc)}">
<meta property="og:type" content="article">{og}
<link rel="icon" href="data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'><rect width='32' height='32' rx='7' fill='%232438D6'/><path d='M13 7h6v6h6v6h-6v6h-6v-6H7v-6h6z' fill='%23FFD83D'/></svg>">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Onest:wght@400;500;700&family=Unbounded:wght@500;700&display=swap">
<link rel="stylesheet" href="{up}style.css">
</head>
<body>
<nav class="bar"><a class="logo" href="{up or './'}">{NAME}</a><a href="{up}archive/">Усі випуски</a></nav>
{body}
<footer><p>{e(ABOUT)} Новий випуск щовівторка.</p><p>Тексти готує ШІ-редактор за матеріалами видань. Першоджерело є під кожною новиною.</p></footer>
</body>
</html>
"""


def item(n, i):
    also = f'<span class="also">Також писали: {e(", ".join(i["also"]))}</span>' if i.get("also") else ""
    return f"""<article id="n{n}">
<p class="tag">{e(i['tag'])}</p>
<h2>{e(i['title'])}</h2>
<p>{e(i['news'])}</p>
<h3>Контекст</h3>
<p>{e(i['context'])}</p>
<div class="impact"><h3>Що це змінює</h3>
<p>{e(i['impact'])}</p></div>
<p class="src"><a href="{e(i['source']['url'])}" target="_blank" rel="noopener">Джерело: {e(i['source']['name'])}</a>{also}</p>
</article>"""


def issue(d, older, depth):
    up = "../" * depth
    toc = "\n".join(f'<li><a href="#n{n}">{e(i["title"])}</a></li>' for n, i in enumerate(d["items"], 1))
    body = "\n".join(item(n, i) for n, i in enumerate(d["items"], 1))
    prev = f'<p class="older"><a href="{up}{older["date"]}/">Попередній випуск: {e(older["title"])}</a></p>' if older else ""
    return f"""<header class="hero"><div>
<p class="when">Випуск за {period(d['collected_from'], d['collected_until'])}</p>
<h1>{e(d['title'])}</h1>
<p class="intro">{e(d['intro'])}</p>
</div></header>
<main>
<ol class="toc" aria-label="У цьому випуску">
{toc}
</ol>
{body}
{prev}
</main>"""


def main():
    ds = digests()
    bad = [f"{d.get('date', '?')}: {x}" for d in ds for x in check(d)]
    if bad:
        sys.exit("\n".join(bad))
    if not ds:
        sys.exit("no digests")
    shutil.rmtree(OUT, ignore_errors=True)
    OUT.mkdir()
    shutil.copy(ROOT / "assets" / "style.css", OUT / "style.css")
    (OUT / ".nojekyll").touch()

    def write(path, text):
        p = OUT / path / "index.html"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, "utf-8")

    for n, d in enumerate(ds):
        older = ds[n + 1] if n + 1 < len(ds) else None
        title = f"{d['title']} | {NAME}"
        write(d["date"], page(title, d["intro"], issue(d, older, 1), 1, f"{d['date']}/"))
        if n == 0:
            write("", page(title, d["intro"], issue(d, older, 0), 0, ""))
    rows = "\n".join(
        f'<li><a href="../{d["date"]}/"><span>{human(d["date"])}</span><strong>{e(d["title"])}</strong>'
        f'<em>{len(d["items"])} {plural(len(d["items"]), "новина", "новини", "новин")}</em></a></li>' for d in ds)
    write("archive", page(f"Усі випуски | {NAME}", ABOUT,
                          f'<main><h1 class="plain">Усі випуски</h1><ul class="archive">{rows}</ul></main>', 1, "archive/"))
    print(f"built {len(ds)} issue(s)")


if __name__ == "__main__":
    main()
