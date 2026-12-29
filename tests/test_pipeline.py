import json, os, pathlib, sys, unittest
from datetime import timedelta
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "scripts"))
import build, candidates, collect, common, notify

RSS = b"""\n<?xml version="1.0"?><rss version="2.0" xmlns:dc="http://purl.org/dc/elements/1.1/"><channel>
<item><title>Roblox settles with Texas &amp;amp; pays $75M</title><link>https://a.com/x?utm=1</link>
<pubDate>Wed, 23 Dec 2026 23:56:40 +0000</pubDate><description><![CDATA[<p>Hello <b>world</b></p>]]></description></item></channel></rss>"""
ATOM = b"""<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>T</title><link rel="alternate" href="https://b.com/y"/>
<updated>2026-12-24T10:00:00Z</updated></entry></feed>"""


def art(title, source="A", days=1):
    t = (common.now() - timedelta(days=days)).isoformat()
    return {"title": title, "url": "https://x/" + title, "source": source, "published": t, "first_seen": t, "summary": ""}


class T(unittest.TestCase):
    def test_rss_and_atom(self):
        r = collect.parse_feed(RSS)[0]
        self.assertEqual((r["title"], r["summary"]), ("Roblox settles with Texas & pays $75M", "Hello world"))
        self.assertEqual(r["published"].day, 23)
        self.assertEqual(collect.parse_feed(ATOM)[0]["url"], "https://b.com/y")

    def test_html_source(self):
        s = {"url": "https://80.lv/", "link_pattern": "/articles/[a-z0-9-]+"}
        got = collect.parse_html(b'<a href="/articles/new-tool"><img></a><a href="/about">About</a>', s)
        self.assertEqual([(g["url"], g["title"]) for g in got], [("https://80.lv/articles/new-tool", "New tool")])

    def test_same_story_is_grouped(self):
        g = candidates.cluster([
            art("Silver Lake sold Unity shares worth $207 million", "A"),
            art("Silver Lake sells $207m of shares in Unity", "B"),
            art("Roblox settles lawsuit with Texas and agrees to pay $75M", "C"),
            art("Roblox agrees to pay Texas $75m to settle child safety lawsuit", "D"),
            art("Türkiye's Cypher Games raises $75 million", "D")])
        self.assertEqual(sorted(map(len, g)), [1, 2, 2])

    def test_noise(self):
        mixed = {"Unreal Engine"}
        for t in ("Artificial movie review", "Free Play Days – NBA 2K27", "Gear Up: holiday gift guide"):
            self.assertTrue(candidates.is_noise(art(t), mixed), t)
        self.assertTrue(candidates.is_noise(art("Inside a film pipeline", "Unreal Engine"), mixed))
        for t in ("FTC sues Roblox over child safety", "Unreal Engine 5.9 Released"):
            self.assertFalse(candidates.is_noise(art(t), mixed), t)

    def test_window_starts_at_previous_issue(self):
        self.assertEqual(candidates.window([{"collected_until": "2026-12-15T10:00:00+00:00"}]).day, 15)

    def test_validation(self):
        d = common.digests()[-1]
        self.assertEqual(build.check(d), [])
        d["items"][0]["news"] = "Коротко"
        d["items"][1]["context"] += " это"
        self.assertEqual(len(build.check(d)), 2)

    def test_notifies_once(self):
        env = {"TELEGRAM_BOT_TOKEN": "t", "TELEGRAM_CHAT_ID": "1,@c", "SITE_URL": "https://s/"}
        saved = {}
        with mock.patch.dict(os.environ, env), mock.patch.object(notify, "wait_live", return_value=True), \
             mock.patch.object(notify, "send", return_value=None) as send, \
             mock.patch.object(notify, "save", side_effect=lambda p, o: saved.update(o)), \
             mock.patch.object(notify, "load", side_effect=lambda *a: dict(saved)):
            notify.main(); notify.main()
        self.assertEqual(send.call_count, 2)
        self.assertIn("https://s/" + common.digests()[0]["date"] + "/", send.call_args[0][2])


if __name__ == "__main__":
    unittest.main()
