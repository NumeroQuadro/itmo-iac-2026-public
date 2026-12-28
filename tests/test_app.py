import json
import os
import subprocess
import sys
import threading
import unittest
from datetime import datetime
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from app.server import Handler


class Application(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.http = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        cls.url = f"http://127.0.0.1:{cls.http.server_port}"
        cls.thread = threading.Thread(target=cls.http.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.http.shutdown()
        cls.http.server_close()
        cls.thread.join(timeout=3)

    def test_page(self):
        with urlopen(self.url + "/", timeout=3) as r:
            self.assertEqual(r.status, 200)
            self.assertEqual(r.headers.get_content_type(), "text/html")
            body = r.read().decode()
            self.assertIn("Какая реплика ответила?", body)
            self.assertIn('fetch("/api/health"', body)

    def test_http_health(self):
        for v in Path("versions").glob("v*.json"):
            with self.subTest(version=v.stem), patch.dict(os.environ, APP_VERSION=v.stem):
                with urlopen(self.url + "/api/health?probe=1", timeout=3) as r:
                    self.assertEqual(r.headers.get_content_type(), "application/json")
                    self.assertEqual(r.headers["Cache-Control"], "no-store")
                    data = json.load(r)
                    self.assertEqual(data["version"], v.stem)
                    self.assertEqual(data["status"], "ok")
                    self.assertIsNone(data["pod"])
                    self.assertIsNotNone(datetime.fromisoformat(data["time"]).tzinfo)

    def test_downward_api(self):
        with patch.dict(os.environ, POD_NAME="pod-a", POD_NAMESPACE="demo", NODE_NAME="worker", APP_REVISION="abc"):
            with urlopen(self.url + "/healthz", timeout=3) as r:
                body = json.load(r)
                self.assertEqual([body[k] for k in ("pod", "namespace", "node", "revision")],
                                 ["pod-a", "demo", "worker", "abc"])

    def test_head(self):
        with urlopen(Request(self.url, method="HEAD"), timeout=3) as r:
            self.assertEqual(r.read(), b"")
            self.assertGreater(int(r.headers["Content-Length"]), 0)

    def test_unknown_path(self):
        with self.assertRaises(HTTPError) as ctx:
            urlopen(self.url + "/missing", timeout=3)
        self.assertEqual(ctx.exception.code, 404)


class Controls(unittest.TestCase):
    def test_cloud_requires_confirmation(self):
        for action in ("cloud-apply", "cloud-destroy", "deploy"):
            with self.subTest(action=action):
                result = subprocess.run([sys.executable, "scripts/lab.py", action, "cloud", "v1"],
                                        env={"CONFIRM": "wrong"}, capture_output=True)
                self.assertEqual(result.returncode, 3)
                self.assertIn(b"CONFIRM", result.stderr)

    def test_unknown_version_is_rejected(self):
        result = subprocess.run([sys.executable, "scripts/lab.py", "deploy", "local", "../v1"],
                                capture_output=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(b"MODE", result.stderr)
