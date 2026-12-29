"""Tells Telegram about the newest issue, once. Needs TELEGRAM_BOT_TOKEN and
TELEGRAM_CHAT_ID (one or several ids or @channels, separated by commas)."""
import json, os, sys, time, urllib.error, urllib.request
from html import escape

from common import NOTIFIED, digests, load, now, save


def message(d, url):
    lines = "\n".join(f"• {escape(i['title'])}" for i in d["items"][:4])
    rest = len(d["items"]) - 4
    more = f"\n…і ще {rest}" if rest > 0 else ""
    return (f"🎮 <b>Вийшов новий дайджест!</b>\n{escape(d['title'])}\n\n{lines}{more}\n\n"
            f"Заходь почитати, що сталося в геймдеві за тиждень:\n{escape(url)}")


def wait_live(url, tries=20):
    for _ in range(tries):
        try:
            with urllib.request.urlopen(url, timeout=20) as r:
                if r.status == 200:
                    return True
        except urllib.error.URLError:
            pass
        time.sleep(10)
    return False


def send(token, chat, text):
    body = json.dumps({"chat_id": chat, "text": text, "parse_mode": "HTML"}).encode()
    req = urllib.request.Request(f"https://api.telegram.org/bot{token}/sendMessage", body, {"Content-Type": "application/json"})
    try:
        urllib.request.urlopen(req, timeout=30).read()
        return None
    except urllib.error.HTTPError as e:
        return json.loads(e.read() or b"{}").get("description", str(e))
    except urllib.error.URLError as e:
        return str(e.reason)


def main():
    all_d = digests()
    done = load(NOTIFIED, {})
    if not all_d or all_d[0]["date"] in done:
        return print("nothing new to announce")
    d = all_d[0]
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    chats = [c.strip() for c in os.environ.get("TELEGRAM_CHAT_ID", "").split(",") if c.strip()]
    if not token or not chats:
        return print("::warning::Telegram secrets are not set, notification skipped")
    url = f"{os.environ['SITE_URL'].rstrip('/')}/{d['date']}/"
    if not wait_live(url):
        sys.exit(f"page is not live yet: {url}")
    errors = [e for e in (send(token, c, message(d, url)) for c in chats) if e]
    if len(errors) == len(chats):
        sys.exit("Telegram: " + "; ".join(errors))
    for e in errors:
        print("::warning::Telegram:", e)
    done[d["date"]] = now().isoformat()
    save(NOTIFIED, done)
    print("sent")


if __name__ == "__main__":
    main()
