"""Handles /start and /stop sent to the bot. Runs every few minutes.

`sync` answers people and saves the list; `ack` runs after the list is pushed,
so a failed push makes Telegram deliver the same messages again.
"""
import json, os, sys

import telegram as tg
from common import ROOT, digests

PENDING = ROOT / "_site_pending.json"


def welcome():
    ds = digests()
    link = f"{os.environ['SITE_URL'].rstrip('/')}/"
    last = f"\n\nСвіжий випуск уже чекає: {link}" if ds else ""
    return "Привіт! 🎮 Щовівторка надсилатиму посилання на свіжий дайджест новин геймдеву. Відписатися можна командою /stop." + last


def apply(updates, subs):
    """Updates subs in place; returns replies as (chat, text)."""
    replies = []
    for u in updates:
        if "my_chat_member" in u:  # the person blocked the bot
            m = u["my_chat_member"]
            if m["new_chat_member"]["status"] in ("kicked", "left"):
                subs.discard(m["chat"]["id"])
            continue
        m = u.get("message") or {}
        chat, words = (m.get("chat") or {}).get("id"), (m.get("text") or "").split()
        cmd = words[0].split("@")[0].lower() if words else ""
        if cmd == "/start":
            subs.add(chat)
            replies.append((chat, welcome()))
        elif cmd == "/stop":
            subs.discard(chat)
            replies.append((chat, "Готово, більше не надсилатиму. Захочеш повернутися, натисни /start."))
    return replies


def sync():
    if not tg.token():
        return print("::warning::TELEGRAM_BOT_TOKEN is not set")
    subs = tg.load_subs()
    before = set(subs)
    updates, err, _ = tg.call("getUpdates", limit=100, allowed_updates=["message", "my_chat_member"])
    if err:
        sys.exit(f"Telegram: {err}")
    replies = apply(updates, subs)
    if subs != before:
        tg.save_subs(subs)
    if updates:
        PENDING.write_text(json.dumps(updates[-1]["update_id"] + 1))
    for chat, text in replies:
        tg.send(chat, text)
    print(f"{len(updates)} updates processed")


def ack():
    if PENDING.exists():
        tg.call("getUpdates", offset=json.loads(PENDING.read_text()), limit=1)


if __name__ == "__main__":
    {"sync": sync, "ack": ack}[sys.argv[1]]()
