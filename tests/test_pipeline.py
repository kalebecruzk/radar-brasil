import io
import json
import os
import unittest
from contextlib import ExitStack, redirect_stdout
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from radar_brasil import sources
from radar_brasil.__main__ import main, run_pipeline

NOW = datetime(2026, 11, 30, tzinfo=timezone.utc)
TEST_KEY = "chave-ficticia"


def expense(code, value):
    return {"ano": 2026, "codigoOrgao": code, "codigoOrgaoSuperior": "36000", "pago": value}


class PipelineTest(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        self.out = Path(stack.enter_context(TemporaryDirectory()))
        self.months = {f"2026{month:02}": "-0.20" for month in range(5, 11)}
        self.ibge = [{
            "id": "63", "unidade": "%",
            "resultados": [{"series": [{
                "localidade": {"id": "1", "nivel": {"id": "N1"}},
                "serie": self.months,
            }]}],
        }]
        self.bcb = [
            {"data": (NOW - timedelta(days=day)).strftime("%d/%m/%Y"), "valor": "14.50"}
            for day in reversed(range(30))
        ]
        self.portal = {1: [expense("36000", "2.000.000,50")], 2: [expense("36901", "5250,24")]}
        self.requests = []
        self.overrides = {}

        class Handler(BaseHTTPRequestHandler):
            def do_GET(handler):
                url = urlsplit(handler.path)
                query = parse_qs(url.query)
                key = handler.headers.get("chave-api-dados")
                self.requests.append((url.path, query, key))
                if url.path in self.overrides:
                    status, mime, body, headers = self.overrides[url.path]
                elif url.path == "/portal" and key != TEST_KEY:
                    status, mime, body, headers = 401, "application/json", b"{}", {}
                else:
                    responses = {
                        "/ibge": self.ibge, "/bcb": self.bcb,
                        "/portal": self.portal.get(int(query.get("pagina", ["1"])[0]), []),
                    }
                    status, mime, body, headers = 200, "application/json", json.dumps(responses[url.path]).encode(), {}
                handler.send_response(status)
                handler.send_header("Content-Type", mime)
                for name, value in headers.items():
                    handler.send_header(name, value)
                handler.end_headers()
                handler.wfile.write(body)

            def log_message(self, *args):
                pass

        server = stack.enter_context(ThreadingHTTPServer(("127.0.0.1", 0), Handler))
        thread = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01})
        thread.start()
        stack.callback(thread.join)
        stack.callback(server.shutdown)
        base = f"http://127.0.0.1:{server.server_port}"
        for source in ("ibge", "bcb", "portal"):
            stack.enter_context(patch.object(sources, f"{source.upper()}_URL", f"{base}/{source}"))

    def run_once(self, key=TEST_KEY, publish=True, now=NOW):
        return run_pipeline(self.out, key=key, publish=publish, now=now)

    def read(self, file):
        return json.loads((self.out / file).read_text(encoding="utf-8"))

    def test_full_run_publishes_and_compares_the_next_run(self):
        first, exit_code = self.run_once()
        self.assertEqual(exit_code, 0)
        self.assertTrue(first["published"])
        self.assertIsNone(first["baseline_run"])
        self.assertEqual({name: row["rows"] for name, row in first["sources"].items()},
                         {"ibge": 6, "bcb": 30, "portal": 2})
        self.assertTrue(all(row["validation"] == "passed" for row in first["sources"].values()))
        self.assertEqual(self.requests[:2], [
            ("/ibge", {"localidades": ["N1[1]"]}, None),
            ("/bcb", {"formato": ["json"], "dataInicial": ["01/11/2026"], "dataFinal": ["30/11/2026"]}, None),
        ])
        self.assertEqual(self.requests[2:], [
            ("/portal", {"ano": ["2026"], "orgaoSuperior": ["36000"], "pagina": [str(page)]}, TEST_KEY)
            for page in range(1, 4)
        ])
        snapshot = self.read("latest.json")
        self.assertEqual(snapshot["sources"]["ibge"][0]["value"], "-0.2")
        self.assertEqual(snapshot["sources"]["bcb"][0]["value"], "14.5")
        self.assertEqual(snapshot["sources"]["portal"][0]["value"], "2000000.5")
        self.assertEqual(self.read(f"runs/{first['run_id']}/report.json"), first)
        self.assertNotIn(TEST_KEY, json.dumps(first) + json.dumps(snapshot))

        self.bcb.pop(0)
        self.bcb.append({"data": "01/12/2026", "valor": "14.75"})
        self.portal[1][0]["pago"] = "2.080.000,50"
        second, exit_code = self.run_once(now=NOW + timedelta(days=1))
        self.assertEqual(exit_code, 0)
        self.assertEqual(second["baseline_run"], first["run_id"])
        self.assertEqual(second["sources"]["bcb"]["comparison"], {
            "added": 1, "removed": 1, "changed": 0, "unchanged": 29, "anomalies": [],
        })
        self.assertEqual(second["sources"]["portal"]["comparison"]["changed"], 1)
        self.assertEqual(self.read("latest.json")["run_id"], second["run_id"])

    def test_suspicious_revision_and_new_observation_are_not_published(self):
        first, _ = self.run_once()
        self.portal[1][0]["pago"] = "3.000.000,50"
        self.bcb.pop(0)
        self.bcb.append({"data": "01/12/2026", "valor": "15.50"})
        report, exit_code = self.run_once(now=NOW + timedelta(days=1))
        self.assertEqual((report["status"], exit_code), ("review_required", 2))
        revision = report["sources"]["portal"]["comparison"]["anomalies"][0]
        self.assertEqual((revision["kind"], revision["previous"]["value"], revision["current"]["value"]),
                         ("revision", "2000000.5", "3000000.5"))
        self.assertEqual(report["sources"]["bcb"]["comparison"]["anomalies"][0]["kind"], "new_period")
        self.assertFalse(report["published"])
        self.assertEqual(self.read("latest.json")["run_id"], first["run_id"])
        self.assertEqual(self.read(f"runs/{report['run_id']}/candidate.json")["run_id"], report["run_id"])

    def test_new_period_compares_to_the_revised_previous_period(self):
        first, _ = self.run_once()
        self.bcb[-1]["valor"] = "14.00"
        self.bcb.pop(0)
        self.bcb.append({"data": "01/12/2026", "valor": "15.10"})
        report, exit_code = self.run_once(now=NOW + timedelta(days=1))
        self.assertEqual(exit_code, 2)
        anomalies = report["sources"]["bcb"]["comparison"]["anomalies"]
        self.assertEqual(len(anomalies), 1)
        self.assertEqual(anomalies[0]["kind"], "new_period")
        self.assertEqual(anomalies[0]["previous"]["value"], "14")
        self.assertEqual(self.read("latest.json")["run_id"], first["run_id"])

    def test_missing_key_is_reported_without_calling_portal_or_overwriting_baseline(self):
        first, _ = self.run_once()
        self.requests.clear()
        report, exit_code = self.run_once(key=None)
        self.assertEqual((report["status"], exit_code), ("incomplete", 1))
        self.assertEqual(report["sources"]["portal"]["status"], "skipped")
        self.assertIsNone(report["sources"]["portal"]["comparison"])
        self.assertNotIn("/portal", [request[0] for request in self.requests])
        self.assertEqual(self.read("latest.json")["run_id"], first["run_id"])

    def test_invalid_data_and_transport_failure_are_distinct(self):
        self.months["202610"] = "..."
        self.overrides["/bcb"] = (200, "text/html", b"<title>Request Rejected</title>", {})
        report, exit_code = self.run_once()
        self.assertEqual(exit_code, 1)
        self.assertEqual(report["sources"]["ibge"]["validation"], "failed")
        self.assertEqual(report["sources"]["bcb"]["status"], "failed")
        self.assertIn("HTML", report["sources"]["bcb"]["error"])
        self.assertEqual(report["sources"]["portal"]["rows"], 2)
        self.assertFalse((self.out / "latest.json").exists())

    def test_duplicate_portal_rows_fail_validation(self):
        self.portal[2] = self.portal[1]
        report, exit_code = self.run_once()
        self.assertEqual(exit_code, 1)
        self.assertEqual(report["sources"]["portal"]["validation"], "failed")
        self.assertIn("duplicadas", report["sources"]["portal"]["error"])

    def test_selic_rejects_future_or_missing_dates(self):
        last = self.bcb.pop()
        self.bcb.append({"data": "01/12/2026", "valor": last["valor"]})
        report, exit_code = self.run_once()
        self.assertEqual(exit_code, 1)
        self.assertIn("futura", report["sources"]["bcb"]["error"])
        self.bcb[-1] = self.bcb[0]
        report, exit_code = self.run_once()
        self.assertEqual(exit_code, 1)
        self.assertIn("fora da janela", report["sources"]["bcb"]["error"])

    def test_portal_http_errors_do_not_echo_the_key_or_response(self):
        self.overrides["/portal"] = (403, "application/json", TEST_KEY.encode(), {})
        report, exit_code = self.run_once()
        self.assertEqual(exit_code, 1)
        self.assertIn("HTTP 403", report["sources"]["portal"]["error"])
        self.assertNotIn(TEST_KEY, json.dumps(report))

    def test_portal_key_is_not_forwarded_to_redirect(self):
        self.overrides["/portal"] = (302, "text/plain", b"", {"Location": "/elsewhere"})
        report, exit_code = self.run_once()
        self.assertEqual(exit_code, 1)
        self.assertIn("HTTP 302", report["sources"]["portal"]["error"])
        self.assertNotIn("/elsewhere", [request[0] for request in self.requests])

    def test_no_publish_is_default_in_cli(self):
        output = io.StringIO()
        with patch.dict(os.environ, {sources.PORTAL_KEY: TEST_KEY}), redirect_stdout(output):
            with patch("radar_brasil.__main__.datetime") as clock:
                clock.now.return_value = NOW
                self.assertEqual(main(["--output-dir", str(self.out)]), 0)
        report = json.loads(output.getvalue())
        self.assertFalse(report["published"])
        self.assertFalse((self.out / "latest.json").exists())
        self.assertEqual(self.read(f"runs/{report['run_id']}/report.json"), report)

    def test_corrupt_baseline_is_not_overwritten(self):
        path = self.out / "latest.json"
        path.write_text('{"schema_version": 0}', encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "base anterior"):
            self.run_once()
        self.assertEqual(self.requests, [])
        self.assertEqual(self.read("latest.json"), {"schema_version": 0})
