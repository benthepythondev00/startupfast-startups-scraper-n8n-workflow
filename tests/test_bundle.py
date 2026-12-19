#!/usr/bin/env python3
"""Offline tests for the n8n workflow, GitHub Action runner and published bundle."""
from __future__ import annotations

import importlib.util
import json
import os
import pathlib
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = pathlib.Path(__file__).resolve().parent.parent
WORKFLOW_PATH = ROOT / "workflows" / "startupfast-launch-monitor.json"
ACTOR_URL = "https://apify.com/benthepythondev/startupfast-startups-scraper"
RUNNER_PATH = ROOT / "scripts" / "run_startupfast_watch.py"


def load_runner():
    spec = importlib.util.spec_from_file_location("run_startupfast_watch", RUNNER_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(module)
    return module


class WorkflowBundleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.workflow = json.loads(WORKFLOW_PATH.read_text(encoding="utf-8"))
        cls.nodes = {node["name"]: node for node in cls.workflow["nodes"]}
        cls.runner = load_runner()

    def test_workflow_shape(self):
        self.assertEqual(
            self.workflow["name"],
            "Monitor new StartupFast launches with Slack and Sheets",
        )
        self.assertFalse(self.workflow["active"])
        self.assertEqual(self.workflow["settings"]["executionOrder"], "v1")
        expected = {
            "Daily schedule",
            "Set watch settings",
            "Build Actor input",
            "Run StartupFast Scraper",
            "Detect launch changes",
            "Send Slack digest",
            "Split project rows",
            "Append to Google Sheets",
        }
        self.assertTrue(expected.issubset(self.nodes))
        self.assertEqual(
            self.workflow["connections"]["Daily schedule"]["main"][0][0]["node"],
            "Set watch settings",
        )
        self.assertEqual(
            self.workflow["connections"]["Set watch settings"]["main"][0][0]["node"],
            "Build Actor input",
        )
        self.assertEqual(
            self.workflow["connections"]["Build Actor input"]["main"][0][0]["node"],
            "Run StartupFast Scraper",
        )
        self.assertEqual(
            self.workflow["connections"]["Run StartupFast Scraper"]["main"][0][0]["node"],
            "Detect launch changes",
        )
        targets = [
            row["node"]
            for row in self.workflow["connections"]["Detect launch changes"]["main"][0]
        ]
        self.assertEqual(targets, ["Send Slack digest", "Split project rows"])
        self.assertEqual(
            self.workflow["connections"]["Split project rows"]["main"][0][0]["node"],
            "Append to Google Sheets",
        )

    def test_notes_and_no_embedded_credentials(self):
        notes = [node for node in self.workflow["nodes"] if node["type"] == "n8n-nodes-base.stickyNote"]
        self.assertGreaterEqual(len(notes), 5)
        all_text = json.dumps(self.workflow)
        self.assertIn(ACTOR_URL, all_text)
        self.assertNotIn('"credentials"', all_text)
        self.assertNotIn("apify_api_", all_text)
        self.assertIn("Authorization: Bearer YOUR_APIFY_TOKEN", all_text)
        for node in self.workflow["nodes"]:
            self.assertIn("position", node)
            self.assertIn("typeVersion", node)

    def test_set_node_matches_actor_inputs(self):
        assignments = {
            row["name"]: row
            for row in self.nodes["Set watch settings"]["parameters"]["assignments"]["assignments"]
        }
        expected = {
            "categories": "string",
            "sort": "string",
            "maxResultsPerCategory": "number",
            "maxPagesPerCategory": "number",
            "slackWebhookUrl": "string",
        }
        for name, value_type in expected.items():
            self.assertIn(name, assignments)
            self.assertEqual(assignments[name]["type"], value_type)
        self.assertEqual(assignments["categories"]["value"], "ai, saas")
        self.assertEqual(assignments["maxResultsPerCategory"]["value"], 20)
        self.assertEqual(assignments["maxPagesPerCategory"]["value"], 2)

    def test_build_node_reads_settings(self):
        code = self.nodes["Build Actor input"]["parameters"]["jsCode"]
        for needle in (
            "Set watch settings",
            "categories",
            "sort",
            "maxResultsPerCategory",
            "maxPagesPerCategory",
            "At most 25",
        ):
            self.assertIn(needle, code)

    def test_http_node_maps_inputs_to_actor(self):
        params = self.nodes["Run StartupFast Scraper"]["parameters"]
        self.assertEqual(
            params["url"],
            "https://api.apify.com/v2/actors/benthepythondev~startupfast-startups-scraper/run-sync-get-dataset-items?timeout=300&format=json&clean=true",
        )
        self.assertEqual(params["method"], "POST")
        self.assertEqual(params["authentication"], "genericCredentialType")
        self.assertEqual(params["genericAuthType"], "httpHeaderAuth")
        body = params["body"]
        self.assertTrue(body.startswith("={{ JSON.stringify("))
        for field in ("categorySlugs", "sort", "maxResultsPerCategory", "maxPagesPerCategory"):
            self.assertIn(field, body)

    def test_code_node_harness(self):
        proc = subprocess.run(
            ["node", str(ROOT / "tests" / "workflow_code_harness.mjs")],
            cwd=ROOT,
            text=True,
            capture_output=True,
            timeout=60,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr or proc.stdout)
        self.assertIn("all checks passed", proc.stdout)

    def test_runner_build_and_parse(self):
        payload = self.runner.build_input(
            categories="AI, saas\nai, marketing-tools",
            sort="upvotes",
            max_results=25,
            max_pages=3,
        )
        self.assertEqual(payload["categories"], ["ai", "saas", "marketing-tools"])
        self.assertEqual(
            payload["actor_input"],
            {
                "categorySlugs": ["ai", "saas", "marketing-tools"],
                "sort": "upvotes",
                "maxResultsPerCategory": 25,
                "maxPagesPerCategory": 3,
            },
        )
        self.assertEqual(payload["max_results_upper_bound"], 75)
        self.assertAlmostEqual(payload["estimated_max_cost_usd"], 0.07505)
        for bad in (
            {"categories": "", "sort": "recent", "max_results": 10, "max_pages": 2},
            {"categories": " , \n ", "sort": "recent", "max_results": 10, "max_pages": 2},
            {"categories": "a" * 121, "sort": "recent", "max_results": 10, "max_pages": 2},
            {"categories": ", ".join(f"cat{i}" for i in range(26)), "sort": "recent", "max_results": 10, "max_pages": 2},
            {"categories": "ai", "sort": "popular", "max_results": 10, "max_pages": 2},
            {"categories": "ai", "sort": "recent", "max_results": 0, "max_pages": 2},
            {"categories": "ai", "sort": "recent", "max_results": 501, "max_pages": 2},
            {"categories": "ai", "sort": "recent", "max_results": "many", "max_pages": 2},
            {"categories": "ai", "sort": "recent", "max_results": 10, "max_pages": 0},
            {"categories": "ai", "sort": "recent", "max_results": 10, "max_pages": 51},
            {"categories": "ai", "sort": "recent", "max_results": True, "max_pages": 2},
        ):
            with self.assertRaises(ValueError):
                self.runner.build_input(**bad)
        rows = self.runner.parse_projects(
            [
                {"slug": "b", "name": "Low", "rank": 2, "upvotes": 1, "comments": 5},
                {"status": "no_results"},
                {"id": "a", "name": "High", "rank": 1, "upvotes": 0, "comments": 1},
                {"slug": "a", "name": "Duplicate", "rank": 1},
                {"name": "Missing id"},
            ]
        )
        self.assertEqual([row["name"] for row in rows], ["High", "Low"])
        wrapped = self.runner.parse_projects({"data": rows})
        self.assertEqual(len(wrapped), 2)
        single = self.runner.parse_projects(rows[0])
        self.assertEqual(len(single), 1)
        fallback = self.runner.parse_projects(
            [{"slug": "c", "name": "Fallback"}],
            category="ai",
        )
        self.assertEqual(fallback[0]["matched_categories"], ["ai"])
        self.assertEqual(fallback[0]["source"], "StartupFast")

    def test_runner_detect_changes_and_digest(self):
        rows = json.loads((ROOT / "examples" / "real-run.json").read_text(encoding="utf-8"))
        at = "2026-12-18T10:00:00+00:00"
        changes, state = self.runner.detect_changes(rows, {}, observed_at=at)
        self.assertEqual(len(changes), 3)
        self.assertEqual([row["name"] for row in changes], ["FlatInbox", "Unive", "Dino AI"])
        self.assertEqual(changes[0]["change_type"], "new")
        self.assertEqual(changes[0]["first_seen"], at)
        self.assertEqual(state["flatinbox"]["first_seen"], at)
        digest = self.runner.format_digest(changes)
        self.assertIn("StartupFast launch monitor: 3 new", digest)
        self.assertIn("1. FlatInbox (new)", digest)
        self.assertIn("categories: SaaS, Productivity, Artificial Intelligence | 0 upvotes | 1 comments", digest)
        self.assertIn("tagline: FlatInbox is free business email", digest)
        self.assertIn(ACTOR_URL, digest)
        self.assertEqual(self.runner.format_digest([]), "StartupFast launch monitor: no changes")

        later = "2026-12-19T10:00:00+00:00"
        no_changes, state = self.runner.detect_changes(rows, state, observed_at=later)
        self.assertEqual(no_changes, [])
        self.assertEqual(state["flatinbox"]["last_seen"], later)
        self.assertEqual(state["flatinbox"]["first_seen"], at)

        engaged = [
            dict(rows[0], upvotes=12, comments=4),
            dict(rows[1], upvotes=3),
            rows[2],
        ]
        changes, state = self.runner.detect_changes(engaged, state, observed_at="2026-12-20T10:00:00+00:00")
        self.assertEqual(len(changes), 2)
        self.assertEqual(changes[0]["change_type"], "updated")
        self.assertEqual(changes[0]["changed_fields"], ["upvotes", "comments"])
        self.assertEqual(changes[0]["upvotes_delta"], 12)
        self.assertEqual(changes[0]["comments_delta"], 3)
        self.assertIsNone(changes[0]["previous"]["upvotes"])
        self.assertEqual(changes[0]["previous"]["comments"], 1)
        self.assertEqual(changes[1]["changed_fields"], ["upvotes"])
        self.assertEqual(changes[1]["upvotes_delta"], 3)
        digest = self.runner.format_digest(changes)
        self.assertIn("StartupFast launch monitor: 2 updated", digest)
        self.assertIn("FlatInbox (updated: upvotes ? -> 12; comments 1 -> 4)", digest)
        self.assertIn("Unive (updated: upvotes ? -> 3)", digest)

        recategorized = [
            engaged[0],
            engaged[1],
            dict(engaged[2], categories=["Artificial Intelligence", "Education Tech"], category_slugs=["ai", "edtech"]),
        ]
        changes, state = self.runner.detect_changes(recategorized, state, observed_at="2026-12-21T10:00:00+00:00")
        self.assertEqual(changes[0]["changed_fields"], ["categories", "category_slugs"])
        self.assertIn("Dino AI (updated: categories, category_slugs)", self.runner.format_digest(changes))

        renamed = [
            dict(recategorized[0], name="FlatInbox Pro", tagline="New tagline", website_url="https://pro.flatinbox.com"),
            recategorized[1],
            recategorized[2],
        ]
        changes, state = self.runner.detect_changes(renamed, state, observed_at="2026-12-22T10:00:00+00:00")
        self.assertEqual(changes[0]["changed_fields"], ["name", "tagline", "website_url"])
        self.assertEqual(changes[0]["previous"]["name"], "FlatInbox")

        duplicate_changes, _ = self.runner.detect_changes([rows[0], rows[0]], {}, observed_at=at)
        self.assertEqual(len(duplicate_changes), 1)
        self.assertEqual(self.runner.detect_changes([{"status": "no_results"}], {})[0], [])
        self.assertEqual(self.runner.detect_changes([{"name": "No slug"}], {})[0], [])

        stale_state = {
            **state,
            "old": {"slug": "old", "name": "Old", "last_seen": "2026-01-01T00:00:00+00:00"},
        }
        _, pruned = self.runner.detect_changes(rows, stale_state, observed_at="2026-06-01T10:00:00+00:00")
        self.assertNotIn("old", pruned)

    def test_cli_dry_run(self):
        proc = subprocess.run(
            [
                sys.executable, str(RUNNER_PATH), "--dry-run",
                "--categories", "AI, saas",
                "--max-results", "15",
                "--max-pages", "3",
            ],
            cwd=ROOT,
            text=True,
            capture_output=True,
            timeout=60,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        data = json.loads(proc.stdout)
        self.assertEqual(
            data["actor_input"],
            {
                "categorySlugs": ["ai", "saas"],
                "sort": "recent",
                "maxResultsPerCategory": 15,
                "maxPagesPerCategory": 3,
            },
        )
        self.assertEqual(data["max_results_upper_bound"], 30)
        self.assertAlmostEqual(data["estimated_max_cost_usd"], 0.03005)

    def _serve(self, handler_cls):
        server = ThreadingHTTPServer(("127.0.0.1", 0), handler_cls)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        return server

    def test_cli_against_mock_apify_endpoint(self):
        captured = []
        source_rows = json.loads((ROOT / "examples" / "real-run.json").read_text(encoding="utf-8"))

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                length = int(self.headers.get("Content-Length", "0"))
                body = json.loads(self.rfile.read(length).decode("utf-8"))
                captured.append({
                    "path": self.path,
                    "auth": self.headers.get("Authorization"),
                    "probe": self.headers.get("X-IE-Probe"),
                    "body": body,
                })
                rows = [
                    {**row, "matched_categories": body.get("categorySlugs", ["ai"])}
                    for row in source_rows[: body.get("maxResultsPerCategory", 2)]
                ]
                payload = json.dumps(rows).encode("utf-8")
                self.send_response(201)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

            def log_message(self, *args):
                pass

        server = self._serve(Handler)
        try:
            with tempfile.TemporaryDirectory() as tmp:
                out_path = pathlib.Path(tmp) / "projects.json"
                gh_path = pathlib.Path(tmp) / "github-output.txt"
                state_path = pathlib.Path(tmp) / "state.json"
                env = {k: v for k, v in os.environ.items() if k != "APIFY_TOKEN"}
                args = [
                    sys.executable, str(RUNNER_PATH),
                    "--token", "test-token",
                    "--endpoint", f"http://127.0.0.1:{server.server_port}/run-sync-get-dataset-items",
                    "--categories", "ai, saas",
                    "--sort", "recent",
                    "--max-results", "2",
                    "--max-pages", "1",
                    "--state-file", str(state_path),
                    "--output", str(out_path),
                    "--github-output", str(gh_path),
                    "--probe",
                ]
                proc = subprocess.run(
                    args, cwd=ROOT, text=True, capture_output=True, timeout=60, env=env,
                )
                self.assertEqual(proc.returncode, 0, proc.stderr)
                self.assertEqual(len(captured), 1)
                self.assertEqual(captured[0]["auth"], "Bearer test-token")
                self.assertEqual(captured[0]["probe"], "1")
                self.assertIn("timeout=300", captured[0]["path"])
                self.assertEqual(
                    captured[0]["body"],
                    {
                        "categorySlugs": ["ai", "saas"],
                        "sort": "recent",
                        "maxResultsPerCategory": 2,
                        "maxPagesPerCategory": 1,
                    },
                )
                written = json.loads(out_path.read_text(encoding="utf-8"))
                self.assertEqual(len(written), 2)
                self.assertEqual([row["slug"] for row in written], ["flatinbox", "unive"])
                self.assertEqual(written[0]["matched_categories"], ["ai", "saas"])
                gh_text = gh_path.read_text(encoding="utf-8")
                self.assertIn("count=2", gh_text)
                self.assertIn("new_count=2", gh_text)
                self.assertIn("updated_count=0", gh_text)
                self.assertIn("STARTUPFAST_EOF", gh_text)
                state = json.loads(state_path.read_text(encoding="utf-8"))
                self.assertEqual(len(state), 2)

                gh_path2 = pathlib.Path(tmp) / "github-output-2.txt"
                out_path2 = pathlib.Path(tmp) / "projects-2.json"
                proc = subprocess.run(
                    [
                        sys.executable, str(RUNNER_PATH),
                        "--token", "test-token",
                        "--endpoint", f"http://127.0.0.1:{server.server_port}/run-sync-get-dataset-items",
                        "--categories", "ai, saas",
                        "--sort", "recent",
                        "--max-results", "2",
                        "--max-pages", "1",
                        "--state-file", str(state_path),
                        "--output", str(out_path2),
                        "--github-output", str(gh_path2),
                        "--probe",
                    ],
                    cwd=ROOT, text=True, capture_output=True, timeout=60, env=env,
                )
                self.assertEqual(proc.returncode, 0, proc.stderr)
                self.assertIn("StartupFast launch monitor: no changes", proc.stdout)
                gh_text2 = gh_path2.read_text(encoding="utf-8")
                self.assertIn("count=0", gh_text2)
                self.assertEqual(len(json.loads(state_path.read_text(encoding="utf-8"))), 2)
        finally:
            server.shutdown()
            server.server_close()

    def test_cli_reports_http_failure(self):
        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                payload = b'{"error":{"message":"actor failed"}}'
                self.send_response(500)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

            def log_message(self, *args):
                pass

        server = self._serve(Handler)
        try:
            proc = subprocess.run(
                [
                    sys.executable, str(RUNNER_PATH),
                    "--token", "test-token",
                    "--endpoint", f"http://127.0.0.1:{server.server_port}/run-sync-get-dataset-items",
                ],
                cwd=ROOT,
                text=True,
                capture_output=True,
                timeout=60,
            )
            self.assertEqual(proc.returncode, 1)
            self.assertIn("HTTP 500", proc.stderr)
        finally:
            server.shutdown()
            server.server_close()

    def test_committed_real_run_and_snapshot(self):
        rows = json.loads((ROOT / "examples" / "real-run.json").read_text(encoding="utf-8"))
        self.assertEqual(len(rows), 3)
        required = {
            "slug", "name", "tagline", "project_url", "website_url", "logo_url",
            "categories", "category_slugs", "comments", "rank", "matched_categories",
            "scraped_at",
        }
        for row in rows:
            self.assertTrue(required.issubset(row), required - set(row))
            self.assertNotEqual(row.get("status"), "no_results")
        self.assertEqual(rows[0]["slug"], "flatinbox")
        self.assertEqual(rows[0]["name"], "FlatInbox")
        self.assertEqual(rows[1]["slug"], "unive")
        self.assertEqual(rows[2]["slug"], "dino-ai")
        input_example = json.loads((ROOT / "examples" / "input-real-run.json").read_text(encoding="utf-8"))
        self.assertEqual(
            input_example,
            {"categorySlugs": ["ai"], "sort": "recent", "maxResultsPerCategory": 3, "maxPagesPerCategory": 1},
        )
        snapshot = json.loads((ROOT / "data" / "actor.json").read_text(encoding="utf-8"))
        self.assertEqual(snapshot["actor"], "benthepythondev/startupfast-startups-scraper")
        self.assertEqual(snapshot["actor_id"], "hdafQOXYueDRcGDxH")
        self.assertEqual(snapshot["store_url"], ACTOR_URL)
        prices = {event["event"]: event["price_usd"] for event in snapshot["pricing_events"]}
        self.assertIn("apify-actor-start", prices)
        self.assertIn("apify-default-dataset-item", prices)
        self.assertGreater(prices["apify-default-dataset-item"], 0)

    def test_docs_and_metadata(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn("n8n", readme)
        self.assertIn(ACTOR_URL, readme)
        self.assertIn("Import from File", readme)
        self.assertIn("Authorization: Bearer", readme)
        self.assertIn("GitHub Action", readme)
        self.assertIn("FAQ", readme)
        llms = (ROOT / "llms.txt").read_text(encoding="utf-8")
        self.assertIn("n8n", llms)
        self.assertIn(ACTOR_URL, llms)
        action = (ROOT / "action.yml").read_text(encoding="utf-8")
        self.assertIn("using: composite", action)
        self.assertIn("apify_token", action)
        self.assertIn("github.action_path", action)
        self.assertIn("state_file", action)
        self.assertIn("output_path", action)
        listing = (ROOT / "docs" / "listing-research.md").read_text(encoding="utf-8")
        for heading in ("# Listing research:", "## Search terms", "## Rivals", "## Applied", "## Feature baseline", "## AI search"):
            self.assertIn(heading, listing)
        launch = (ROOT / "docs" / "launch-plan.md").read_text(encoding="utf-8")
        for heading in ("# Launch week:", "## Day 1", "## Day 2-3", "## Day 4-7", "## Measure"):
            self.assertIn(heading, launch)
        for path in ROOT.rglob("*"):
            if not path.is_file() or ".git" in path.parts or "tests" in path.parts:
                continue
            text = path.read_text(encoding="utf-8", errors="ignore")
            for bad in ("github.io", "stripe.com", "gumroad.com", "rapidapi.com", "paypal.com", "lemonsqueezy", "apify_api_"):
                self.assertNotIn(bad, text.lower(), f"{bad} in {path.relative_to(ROOT)}")
            if path.suffix != ".json":
                self.assertNotIn("\u2014", text, f"em dash in {path.relative_to(ROOT)}")
                self.assertNotIn("\u2013", text, f"en dash in {path.relative_to(ROOT)}")


if __name__ == "__main__":
    unittest.main()
