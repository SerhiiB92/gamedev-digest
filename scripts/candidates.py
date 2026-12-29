"""Prints articles since the previous issue: filtered, grouped by topic, ranked.

Grouping here is a first pass by shared rare words. The editor (the agent)
merges what it missed, for example the same story in Ukrainian and English.
"""
import math, re, sys
from collections import Counter
from datetime import timedelta

from common import INBOX, STATUS, digests, load, norm_url, now, parse_iso

NOISE = re.compile(
    r"\b(reviews?|hands-on|walkthrough|guide|tips and tricks|how to|tutorial|best of|games? of the year|goty|"
    r"deals?\b.*\b(off|sale|save)|% off|on sale|discounts?|giveaway|gift guide|free play days|next week on xbox|"
    r"game digest|podcast|company spotlight|to speak at|pgc |pg connects|webinar|sponsored|"
    r"now available on xbox|out now on xbox|learning content|breakdown|fan art|round-?up|obituary)\b", re.I)
FILM = re.compile(r"\b(film|movie|animation studio|vfx|virtual production|tv series|short film|broadcast|automotive|architecture)\b", re.I)
STOP = set("the a an of to in on for and with from by at as is are was be it its his her their this that new game games gaming "
           "studio studios developer developers says said will after over into how why what who report reports company "
           "launch launches announces first more than has have about out up not year million billion 2026 2027 2028".split())


def tokens(t):
    ws = re.findall(r"[a-zа-яіїєґ0-9]+", re.sub(r"[’'`]", "", t.lower()))
    return {w[:-1] if len(w) > 4 and w.endswith("s") else w for w in ws if len(w) > 2 and w not in STOP}


def is_noise(item, mixed):
    if NOISE.search(item["title"]):
        return True
    return item["source"] in mixed and bool(FILM.search(item["title"]))


def cluster(items):
    toks = [tokens(i["title"]) for i in items]
    df = Counter(w for t in toks for w in t)
    idf = {w: math.log((len(items) + 1) / c) for w, c in df.items()}
    weight = lambda s: sum(idf[w] for w in s)
    groups = []
    for n, t in enumerate(toks):
        best, score = None, 0
        for g in groups:
            for m in g:
                common = t & toks[m]
                if len(common) < 2 or abs(parse_iso(items[n]["published"]) - parse_iso(items[m]["published"])) > timedelta(days=5):
                    continue
                s = weight(common) / max(min(weight(t), weight(toks[m])), 1e-9)
                if s > score:
                    best, score = g, s
        if best is not None and score >= 0.42:
            best.append(n)
        else:
            groups.append([n])
    return [[items[i] for i in g] for g in groups]


def window(prev):
    """Start of the collection window: the moment the previous issue was collected."""
    return parse_iso(prev[0]["collected_until"]) if prev else now() - timedelta(days=7)


def main():
    from common import ROOT
    prev = digests()
    since = window(prev)
    used = {norm_url(i["source"]["url"]) for d in prev for i in d["items"]}
    mixed = {s["name"] for s in load(ROOT / "sources.json")["sources"] if s.get("mixed")}
    fresh = []
    for i in load(INBOX, []):
        if norm_url(i["url"]) in used:
            continue
        # first_seen catches posts that reached a feed late; the 2-day slack
        # stops a newly added source from flooding in its old posts.
        if parse_iso(i["first_seen"]) > since and parse_iso(i["published"]) > since - timedelta(days=2):
            fresh.append(i)
    noise = [i for i in fresh if is_noise(i, mixed)]
    good = [i for i in fresh if not is_noise(i, mixed)]
    groups = cluster(good)
    groups.sort(key=lambda g: (len({i["source"] for i in g}), max(i["published"] for i in g)), reverse=True)

    st = load(STATUS, {})
    print(f"# Window: {since.isoformat()} -> {now().isoformat()}")
    print(f"# Collected at: {st.get('collected_at')}")
    print("# Failed sources:", ", ".join(k for k, v in st.get("sources", {}).items() if v["error"]) or "none")
    print(f"# {len(fresh)} articles, {len(groups)} topics, {len(noise)} filtered\n")
    for n, g in enumerate(groups, 1):
        print(f"[{n}] mentions={len({i['source'] for i in g})}")
        for i in g:
            print(f"  - {i['published'][:10]} {i['source']}: {i['title']}\n    {i['url']}")
            if i["summary"]:
                print(f"    {i['summary'][:220]}")
    if "--noise" in sys.argv:
        print("\n# Filtered out (check that nothing important is here)")
        for i in noise:
            print(f"  - {i['source']}: {i['title']}")


if __name__ == "__main__":
    main()
