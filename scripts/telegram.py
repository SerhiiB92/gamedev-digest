"""Telegram API calls and the subscriber list.

The repository is public, so data/subscribers.enc is encrypted. The key is
SUBSCRIBERS_KEY if set, otherwise the bot token. After replacing the token,
put the old one in SUBSCRIBERS_KEY, or the list can't be read.
"""
import json, os, subprocess, time, urllib.error, urllib.request

from common import ROOT

STORE = ROOT / "data" / "subscribers.enc"


def token():
    return os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()


def call(method, **params):
    """Returns (result, error, code). Error text never contains the token."""
    req = urllib.request.Request(f"https://api.telegram.org/bot{token()}/{method}",
                                 json.dumps(params).encode(), {"Content-Type": "application/json"})
    for _ in range(3):
        try:
            with urllib.request.urlopen(req, timeout=40) as r:
                return json.load(r)["result"], None, 200
        except urllib.error.HTTPError as e:
            body = json.loads(e.read() or b"{}")
            if e.code == 429:
                time.sleep(body.get("parameters", {}).get("retry_after", 5) + 1)
                continue
            return None, body.get("description", f"HTTP {e.code}"), e.code
        except urllib.error.URLError as e:
            return None, str(e.reason), 0
    return None, "rate limited", 429


def send(chat, text):
    return call("sendMessage", chat_id=chat, text=text, parse_mode="HTML")


def _crypt(data, *flags):
    env = {**os.environ, "DIGEST_KEY": os.environ.get("SUBSCRIBERS_KEY", "").strip() or token()}
    p = subprocess.run(["openssl", "enc", "-aes-256-cbc", "-pbkdf2", "-iter", "200000", "-salt", "-pass", "env:DIGEST_KEY", *flags],
                       input=data, capture_output=True, env=env)
    if p.returncode:
        raise SystemExit("Can't read or write the subscriber list: check SUBSCRIBERS_KEY (see scripts/telegram.py)")
    return p.stdout


def load_subs():
    if not STORE.exists():
        return set()
    try:
        return set(json.loads(_crypt(STORE.read_bytes(), "-d")))
    except ValueError:
        raise SystemExit("Subscriber list was encrypted with another key: check SUBSCRIBERS_KEY")


def save_subs(subs):
    STORE.write_bytes(_crypt(json.dumps(sorted(subs)).encode()))
