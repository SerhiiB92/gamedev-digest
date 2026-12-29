"""Reads every source and adds unseen articles to data/inbox.json. Runs daily.

Daily on purpose: some feeds only keep the last ~10 posts, so a weekly read
would silently lose articles.
"""
import html, re, sys, urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from email.utils import parsedate_to_datetime
from urllib.parse import urljoin
import xml.etree.ElementTree as ET

from common import INBOX, ROOT, STATUS, load, norm_url, now, parse_iso, save
from datetime import timezone

KEEP_DAYS = 45
UA = "GamedevDigestBot/1.0 (weekly news digest; RSS reader)"


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/rss+xml, application/xml, text/html;q=0.9, */*;q=0.5"})
    with urllib.request.urlopen(req, timeout=40) as r:
        return r.read(15_000_000)


def clean(s, limit=600):
    s = html.unescape(re.sub(r"<[^>]+>", " ", html.unescape(s or "")))
    return re.sub(r"\s+", " ", s).strip()[:limit]


def local(tag):
    return tag.rsplit("}", 1)[-1]


def parse_date(s):
    s = (s or "").strip()
    if not s:
        return None
    for f in (parsedate_to_datetime, parse_iso):
        try:
            d = f(s)
            d = d if d.tzinfo else d.replace(tzinfo=timezone.utc)
            return d.astimezone(timezone.utc)
        except (ValueError, TypeError):
            pass
    return None


def parse_feed(raw):
    # ElementTree refuses text before the XML declaration, which some feeds have.
    root = ET.fromstring(raw.lstrip(b"\xef\xbb\xbf \r\n\t"))
    out = []
    for el in root.iter():
        if local(el.tag) not in ("item", "entry"):
            continue
        f = {}
        for c in el:
            k = local(c.tag)
            if k == "link" and c.get("href"):
                if c.get("rel", "alternate") == "alternate":
                    f["link"] = c.get("href")
            elif k not in f:
                f[k] = "".join(c.itertext())
        link = (f.get("link") or "").strip()
        if not link.startswith("http"):
            continue
        out.append({
            "title": clean(f.get("title"), 300), "url": link,
            "published": parse_date(f.get("pubDate") or f.get("published") or f.get("date") or f.get("updated")),
            "summary": clean(f.get("description") or f.get("summary") or f.get("encoded") or f.get("content")),
        })
    return out


def parse_html(raw, src):
    text, out, seen = raw.decode("utf-8", "replace"), [], set()
    for m in re.finditer(r'<a\b[^>]*href="([^"]+)"[^>]*>(.*?)</a>', text, re.S):
        url = norm_url(urljoin(src["url"], m[1]))
        title = re.sub(r"^\d+ (?=[A-Z])", "", clean(m[2], 300))  # numbered "trending" lists
        if not re.search(src["link_pattern"] + "$", url) or url in seen or url.endswith("/category"):
            continue
        if len(title) < 15:
            title = url.rsplit("/", 1)[-1].replace("-", " ").capitalize()
        seen.add(url)
        out.append({"title": title, "url": url, "published": None, "summary": ""})
    return out


def read(src):
    try:
        raw = fetch(src["url"])
        items = parse_html(raw, src) if src.get("type") == "html" else parse_feed(raw)
        return src, items, None if items else "no items found"
    except Exception as e:  # one dead source must not stop the others
        return src, [], f"{type(e).__name__}: {e}"[:200]


def main():
    ts = now()
    inbox = load(INBOX, [])
    known = {norm_url(i["url"]) for i in inbox}
    status, added = {}, 0
    with ThreadPoolExecutor(8) as ex:
        results = list(ex.map(read, load(ROOT / "sources.json")["sources"]))
    for src, items, err in results:
        status[src["name"]] = {"items": len(items), "error": err}
        print(f"{'FAIL' if err else 'ok  '} {src['name']}: {len(items)} {err or ''}")
        for it in items:
            key = norm_url(it["url"])
            pub = min(it["published"] or ts, ts)
            if key in known or not it["title"] or pub < ts - timedelta(days=KEEP_DAYS):
                continue
            known.add(key)
            added += 1
            inbox.append({**it, "source": src["name"], "published": pub.isoformat(), "first_seen": ts.isoformat()})
    inbox = [i for i in inbox if parse_iso(i["first_seen"]) > ts - timedelta(days=KEEP_DAYS * 2)]
    inbox.sort(key=lambda i: i["published"], reverse=True)
    save(INBOX, inbox)
    save(STATUS, {"collected_at": ts.isoformat(), "sources": status})
    print(f"added {added}, total {len(inbox)}")
    if all(s["error"] for s in status.values()):
        sys.exit("every source failed")


if __name__ == "__main__":
    main()
