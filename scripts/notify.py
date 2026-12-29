"""Tells every subscriber of the bot about the newest issue, once."""
import os, sys, time, urllib.error, urllib.request
from html import escape

import telegram as tg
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


def main():
    all_d = digests()
    done = load(NOTIFIED, {})
    if not all_d or all_d[0]["date"] in done:
        return print("nothing new to announce")
    d = all_d[0]
    if not tg.token():
        return print("::warning::TELEGRAM_BOT_TOKEN is not set, notification skipped")
    subs = tg.load_subs()
    if not subs:
        return print("::warning::nobody has subscribed yet, notification skipped")
    url = f"{os.environ['SITE_URL'].rstrip('/')}/{d['date']}/"
    if not wait_live(url):
        sys.exit(f"page is not live yet: {url}")
    sent, real = 0, []
    for chat in sorted(subs):
        _, err, code = tg.send(chat, message(d, url))
        if not err:
            sent += 1
        elif code != 403:  # 403: the person blocked the bot
            real.append(err)
        time.sleep(0.05)
    for err in sorted(set(real)):
        print("::warning::Telegram:", err)
    if not sent and real:
        sys.exit("nothing was delivered")
    done[d["date"]] = now().isoformat()
    save(NOTIFIED, done)
    print("delivered")


if __name__ == "__main__":
    main()
