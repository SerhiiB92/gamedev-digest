import json, os, pathlib
from datetime import datetime, timezone

ROOT = pathlib.Path(__file__).resolve().parent.parent
INBOX = ROOT / "data" / "inbox.json"
STATUS = ROOT / "data" / "status.json"
NOTIFIED = ROOT / "data" / "notified.json"


def load(path, default=None):
    return json.loads(path.read_text("utf-8")) if path.exists() else default


def save(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=1) + "\n", "utf-8")


def now():
    return datetime.now(timezone.utc).replace(microsecond=0)


def parse_iso(s):
    d = datetime.fromisoformat(s.replace("Z", "+00:00"))
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def digests():
    """All issues, newest first."""
    return [load(p) for p in sorted((ROOT / "digests").glob("*.json"), reverse=True)]


def norm_url(u):
    return u.split("#")[0].split("?")[0].rstrip("/").replace("http://", "https://")


def site_url():
    if os.environ.get("SITE_URL"):
        return os.environ["SITE_URL"].rstrip("/")
    owner, _, repo = os.environ.get("GITHUB_REPOSITORY", "").partition("/")
    return f"https://{owner.lower()}.github.io/{repo}"
