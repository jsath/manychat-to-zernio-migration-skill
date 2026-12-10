#!/usr/bin/env python3
"""Offline tests for the three helper scripts. Standard library only.

  python3 scripts/tests/run_tests.py

The ManyChat export is tested against a local stub server that replays
recorded-shape fixtures (fictional data shaped after the ManyChat swagger).
No real ManyChat token and no network access are used.
"""
import contextlib
import http.server
import io
import json
import os
import stat
import sys
import tempfile
import threading
import unittest
import urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.dirname(HERE)
ROOT = os.path.dirname(SCRIPTS)
FIXTURES = os.path.join(HERE, "fixtures", "manychat_api")
EXAMPLES = os.path.join(ROOT, "examples")
sys.path.insert(0, SCRIPTS)

import diff_inventory_zernio as diff  # noqa: E402
import keyword_collisions as collisions  # noqa: E402
import manychat_export as export  # noqa: E402

FAKE_TOKEN = "000000:FAKE-TOKEN-FOR-OFFLINE-TESTS"


def fixture(name):
    with open(os.path.join(FIXTURES, name + ".json"), encoding="utf-8") as handle:
        return handle.read()


class StubHandler(http.server.BaseHTTPRequestHandler):
    seen = []

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        query = urllib.parse.parse_qs(parsed.query)
        StubHandler.seen.append((parsed.path, query, self.headers.get("Authorization")))
        if self.headers.get("Authorization") != "Bearer " + FAKE_TOKEN:
            return self.reply(401, fixture("error_401"))
        if parsed.path == "/fb/subscriber/getInfo":
            subscriber_id = query.get("subscriber_id", [""])[0]
            try:
                return self.reply(200, fixture("subscriber_" + subscriber_id))
            except OSError:
                return self.reply(400, json.dumps({"status": "error", "message": "Subscriber does not exist"}))
        name = parsed.path.rsplit("/", 1)[-1]
        try:
            return self.reply(200, fixture(name))
        except OSError:
            return self.reply(404, json.dumps({"status": "error", "message": "Not found"}))

    def reply(self, code, body):
        data = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):
        pass


def run_main(module, argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = module.main(argv)
    return code, out.getvalue(), err.getvalue()


class ExportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), StubHandler)
        cls.base_url = "http://127.0.0.1:%d" % cls.server.server_address[1]
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        export.MIN_INTERVAL_SECONDS = 0

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def setUp(self):
        StubHandler.seen = []
        self.dir = tempfile.mkdtemp()
        os.environ[export.TOKEN_ENV] = FAKE_TOKEN

    def test_request_building(self):
        client = export.Client(FAKE_TOKEN)
        request = client.build_request("/fb/subscriber/getInfo", {"subscriber_id": "900001"})
        self.assertEqual(request.full_url, "https://api.manychat.com/fb/subscriber/getInfo?subscriber_id=900001")
        self.assertEqual(request.get_method(), "GET")
        self.assertEqual(request.get_header("Authorization"), "Bearer " + FAKE_TOKEN)

    def test_export_writes_inventory_without_token(self):
        out_path = os.path.join(self.dir, "inventory.json")
        code, out, err = run_main(export, ["--out", out_path, "--base-url", self.base_url])
        self.assertEqual(code, 0, err)
        paths = [seen[0] for seen in StubHandler.seen]
        self.assertEqual(paths, list(export.PAGE_ENDPOINTS.values()))
        self.assertTrue(all(seen[2] == "Bearer " + FAKE_TOKEN for seen in StubHandler.seen))
        with open(out_path, encoding="utf-8") as handle:
            text = handle.read()
        inventory = json.loads(text)
        self.assertNotIn(FAKE_TOKEN, text + out + err)
        self.assertEqual(inventory["source"]["captured_via"], "api")
        self.assertEqual(inventory["source"]["account"]["username"], "example.studio")
        self.assertEqual([t["name"] for t in inventory["tags"]], ["guide-clicked", "checklist-lead"])
        self.assertEqual(len(inventory["flows"]), 2)
        self.assertEqual(inventory["flows"][0]["folder"], "Lead magnets")
        self.assertFalse(inventory["flows"][0]["content_captured"])
        self.assertNotIn("value", inventory["bot_fields"][0])
        self.assertEqual(stat.S_IMODE(os.stat(out_path).st_mode), 0o600)

    def test_bot_field_values_are_opt_in(self):
        out_path = os.path.join(self.dir, "inventory.json")
        code, _, err = run_main(export, ["--out", out_path, "--base-url", self.base_url,
                                         "--include-bot-field-values"])
        self.assertEqual(code, 0, err)
        with open(out_path, encoding="utf-8") as handle:
            self.assertEqual(json.load(handle)["bot_fields"][0]["value"], "2026-02-01")

    def test_subscribers_by_id(self):
        ids = os.path.join(self.dir, "ids.txt")
        with open(ids, "w", encoding="utf-8") as handle:
            handle.write("# ids\n900001\n999999\n")
        contacts_path = os.path.join(self.dir, "contacts.json")
        code, _, err = run_main(export, ["--out", os.path.join(self.dir, "i.json"), "--base-url", self.base_url,
                                         "--subscriber-ids", ids, "--contacts-out", contacts_path])
        self.assertEqual(code, 0, err)
        with open(contacts_path, encoding="utf-8") as handle:
            data = json.load(handle)
        self.assertEqual(data["contacts"][0]["ig_username"], "alex.example")
        self.assertEqual(data["contacts"][0]["tags"], ["guide-clicked"])
        self.assertEqual(data["failed"][0]["id"], "999999")
        self.assertEqual(stat.S_IMODE(os.stat(contacts_path).st_mode), 0o600)

    def test_bad_token_fails_without_echoing_it(self):
        os.environ[export.TOKEN_ENV] = "111111:WRONG-TOKEN"
        code, out, err = run_main(export, ["--out", os.path.join(self.dir, "i.json"), "--base-url", self.base_url])
        self.assertEqual(code, 1)
        self.assertIn("HTTP 401", err)
        self.assertNotIn("WRONG-TOKEN", out + err)

    def test_missing_token(self):
        os.environ[export.TOKEN_ENV] = ""
        code, _, err = run_main(export, ["--out", os.path.join(self.dir, "i.json"), "--base-url", self.base_url])
        self.assertEqual(code, 1)
        self.assertIn(export.TOKEN_ENV, err)
        self.assertEqual(StubHandler.seen, [])


class DiffTests(unittest.TestCase):
    inventory = os.path.join(EXAMPLES, "inventory.example.json")
    built = os.path.join(EXAMPLES, "zernio-built.example.json")

    def test_example_report(self):
        code, out, _ = run_main(diff, [self.inventory, self.built])
        self.assertEqual(code, 1)
        self.assertIn("MISMATCH   link buttons", out)
        self.assertIn("NOT BUILT  follow-up 30 min after, only if tag_absent \"guide-clicked\"", out)
        self.assertIn("NOT BUILT  question step", out)
        self.assertIn("DIFFERENCE ManyChat sent the confirm step \"Yes please\" as a quick reply", out)
        self.assertIn("DIFFERENCE ManyChat applied tag \"checklist-lead\" on the confirm tap", out)
        self.assertIn("NOT BUILT  message 2 sent 5 min later", out)
        self.assertIn("NOT BUILT  whole flow: Zernio documents no new-follower trigger", out)
        self.assertIn("SKIPPED    not built, and it is draft in ManyChat", out)
        self.assertIn("Summary: OK 28, MISMATCH 1, NOT BUILT 4, DIFFERENCE 2, UNCHECKED 0, EXTRA 0, SKIPPED 1", out)

    def test_whitespace_only_difference_is_still_a_mismatch(self):
        with open(self.built, encoding="utf-8") as handle:
            built = json.load(handle)
        built["automations"][0]["dmMessage"] += " "
        path = os.path.join(tempfile.mkdtemp(), "built.json")
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(built, handle)
        _, out, _ = run_main(diff, [self.inventory, path])
        self.assertIn("MISMATCH   DM text (dmMessage) differs only in spaces or line breaks", out)

    def test_unified_shape_and_mcp_wrapper(self):
        unified = {"automation": {
            "id": "dddddddddddddddddddd0001", "kind": "comment", "name": "GUIDE", "status": "paused",
            "platform": "instagram",
            "trigger": {"type": "comment.keyword", "targetType": "post",
                        "filter": {"left": {"var": "comment.text"}, "op": "matches_text",
                                   "right": {"keywords": ["GUIDE", "guide", "Guide"], "mode": "word"}},
                        "entry": ["gate"]},
            "graph": {"nodes": [
                {"id": "reply", "type": "comments.reply", "config": {
                    "text": "Sent! Check your DMs",
                    "variations": ["On its way to your DMs", "Just messaged you"]}},
                {"id": "gate", "type": "messages.send", "config": {
                    "via": "trigger", "unlock": "tap",
                    "text": "Hi! Want the free planning guide?\n\nTap below and I will send it.",
                    "confirmLabel": "Send it"}},
                {"id": "gate_wait", "type": "wait_for_event", "config": {"event": "button_tap"}},
                {"id": "dm", "type": "messages.send", "config": {
                    "via": "trigger", "text": "Here it is. Everything is on one page:",
                    "buttons": [{"type": "url", "title": "Get the guide",
                                 "url": "https://example.com/guide?utm_source=instagram&utm_medium=dm&utm_campaign=guide"}],
                    "linkTracking": True, "clickTag": "guide-clicked"}}],
                "edges": []}}}
        path = os.path.join(tempfile.mkdtemp(), "unified.json")
        with open(path, "w", encoding="utf-8") as handle:
            json.dump({"result": json.dumps(unified)}, handle)
        _, out, _ = run_main(diff, [self.inventory, path])
        first = out.strip().split("\n\n")[0]
        self.assertIn("GUIDE comment to DM", first)
        self.assertNotIn("MISMATCH", first)
        self.assertIn("OK         DM text (dmMessage)", first)
        self.assertIn("is inactive", first)

    def test_api_only_inventory_is_unchecked(self):
        raw = {name: json.loads(fixture(name))["data"] for name in
               ("getTags", "getCustomFields", "getBotFields", "getGrowthTools")}
        inventory = export.build_inventory({
            "info": json.loads(fixture("getInfo"))["data"], "tags": raw["getTags"],
            "custom_fields": raw["getCustomFields"], "bot_fields": raw["getBotFields"],
            "growth_tools": raw["getGrowthTools"], "flows": json.loads(fixture("getFlows"))["data"]})
        path = os.path.join(tempfile.mkdtemp(), "inventory.json")
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(inventory, handle)
        code, out, _ = run_main(diff, [path, self.built])
        self.assertEqual(code, 0)
        self.assertIn("UNCHECKED  content not captured", out)
        self.assertIn("EXTRA", out)


class CollisionTests(unittest.TestCase):
    inventory = os.path.join(EXAMPLES, "inventory.example.json")
    built = os.path.join(EXAMPLES, "zernio-built.example.json")

    def write(self, data):
        path = os.path.join(tempfile.mkdtemp(), "data.json")
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(data, handle)
        return path

    def test_clean_example(self):
        code, out, _ = run_main(collisions, [self.inventory, "--zernio", self.built])
        self.assertEqual(code, 0)
        self.assertIn("Serious findings: 0", out)

    def test_live_in_both(self):
        with open(self.built, encoding="utf-8") as handle:
            built = json.load(handle)
        built["automations"][0]["isActive"] = True
        code, out, _ = run_main(collisions, [self.inventory, "--zernio", self.write(built)])
        self.assertEqual(code, 1)
        self.assertIn("LIVE IN BOTH  guide (comment)", out)

    def test_collision_overlap_and_limits(self):
        with open(self.inventory, encoding="utf-8") as handle:
            inventory = json.load(handle)
        flows = inventory["flows"]
        flows[5]["status"] = "live"
        flows[5]["trigger"]["keywords"] = ["guide"]            # same keyword, every post
        flows[1]["trigger"]["keywords"].append("Guide")        # same keyword on one post
        flows[2]["trigger"]["match"] = "contains"
        flows[2]["trigger"]["keywords"] = ["price"]
        flows.append({"id": "x", "name": "DM keyword PRICELIST", "status": "live", "channel": "instagram",
                      "trigger": {"type": "dm_keyword", "keywords": ["pricelist"], "match": "exact"},
                      "steps": [{"type": "message", "text": "x" * 641,
                                 "buttons": [{"title": "A label longer than twenty", "url": "https://example.com"}]}]})
        code, out, _ = run_main(collisions, [self.write(inventory)])
        self.assertEqual(code, 1)
        self.assertIn("COLLISION     guide (comment) in ManyChat", out)
        self.assertIn("keyword guide on every post and on one post", out)
        self.assertIn("'contains' keyword 'price' also matches comments with 'pricelist'", out)
        self.assertIn("is 26 characters, the limit is 20", out)
        self.assertIn("is 641 characters, the limit is 640", out)


if __name__ == "__main__":
    unittest.main(verbosity=1)
