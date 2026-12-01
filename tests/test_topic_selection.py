"""Izbor tema i refill (generate_post.py). Pokretanje: python3 -m unittest discover -s tests -v"""
import json
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import generate_post as gp  # noqa: E402

gp.log = lambda *a, **k: None


def topic(title, category="training", status="pending", niche=True):
    t = {"title_seed": title, "category": category, "keywords": [title.lower()], "status": status}
    if niche:
        t["niche"] = True
    return t


class EligibleTopicsTests(unittest.TestCase):
    def test_only_pending_niche_non_gear(self):
        topics = [
            topic("Old generic topic", niche=False),
            topic("Gear topic", category="gear"),
            topic("Done topic", status="done"),
            topic("Parked topic", status="parked"),
            topic("Jack Russell recall"),
        ]
        self.assertEqual([t["title_seed"] for t in gp.eligible_topics(topics)], ["Jack Russell recall"])


class RefillTests(unittest.TestCase):
    def run_refill(self, new_topics):
        captured = {}

        def fake_http(method, url, headers=None, data=None, timeout=30):
            captured["payload"] = json.loads(data)
            return 200, json.dumps({"output": {"topics": new_topics}})

        with mock.patch.object(gp, "http_request", fake_http), \
             mock.patch.object(gp, "save_topics") as save:
            out = gp.refill_topics([topic("Existing", niche=False)], {"LUMENTA_API_URL": "x", "LUMENTA_API_KEY": "k"}, False)
        return out, captured["payload"], save

    def test_refill_marks_niche_and_skips_gear(self):
        out, payload, save = self.run_refill([
            {"title_seed": "Jack Russell digging fix", "category": "problems", "keywords": ["jrt digging"]},
            {"title_seed": "Best JRT harness", "category": "gear", "keywords": ["jrt harness"]},
            {"title_seed": "existing", "category": "training", "keywords": []},
        ])
        self.assertNotIn("gear", payload["input"]["categories"])
        added = out[1:]
        self.assertEqual([t["title_seed"] for t in added], ["Jack Russell digging fix"])
        self.assertTrue(added[0]["niche"])
        self.assertEqual(added[0]["tags"], ["jack-russell"])
        self.assertEqual(gp.eligible_topics(out), added)
        save.assert_called_once()


class LumentaCallTests(unittest.TestCase):
    def test_uses_dog_blog_post_with_long_timeout(self):
        captured = {}

        def fake_http(method, url, headers=None, data=None, timeout=30):
            captured["payload"] = json.loads(data)
            captured["timeout"] = timeout
            return 200, json.dumps({"output": {"title": "t"}})

        with mock.patch.object(gp, "http_request", fake_http):
            gp.call_lumenta(topic("Jack Russell recall"), {"LUMENTA_API_URL": "x", "LUMENTA_API_KEY": "k"}, False)
        self.assertEqual(captured["payload"]["tool"], "dog_blog_post")
        self.assertEqual(captured["payload"]["input"]["category"], "Dog Training")
        self.assertGreaterEqual(captured["timeout"], 300)

    def test_env_can_switch_back_to_seo_blog_post(self):
        captured = {}

        def fake_http(method, url, headers=None, data=None, timeout=30):
            captured["payload"] = json.loads(data)
            return 200, json.dumps({"output": {"title": "t"}})

        env = {"LUMENTA_API_URL": "x", "LUMENTA_API_KEY": "k", "LUMENTA_BLOG_TOOL": "seo_blog_post"}
        with mock.patch.object(gp, "http_request", fake_http):
            gp.call_lumenta(topic("Jack Russell recall"), env, False)
        self.assertEqual(captured["payload"]["tool"], "seo_blog_post")


if __name__ == "__main__":
    unittest.main()
