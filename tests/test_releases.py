import ipaddress
import json
import subprocess
import sys
import unittest
from pathlib import Path


class Releases(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.first, cls.next = (
            json.loads(Path(f"versions/{version}.json").read_text())
            for version in ("v1", "v2")
        )

    def test_capacity_and_replicas(self):
        self.assertEqual(self.first["nodes"]["cp"], self.next["nodes"]["cp"])
        for attr in ("cores", "memory"):
            self.assertEqual([s["nodes"]["worker"][attr] for s in (self.first, self.next)], [2, 4])
        self.assertEqual([s["replicas"] for s in (self.first, self.next)], [2, 3])

    def test_accounts(self):
        for spec, reader in ((self.first, "trainee"), (self.next, "auditor")):
            with self.subTest(release=spec["version"]):
                self.assertEqual({u["name"]: u["access"] for u in spec["users"]},
                                 {"admin": "admin", "developer": "read", reader: "read"})

    def test_distinct_cloud_networks(self):
        v1, v2 = [ipaddress.IPv4Network(s["subnet"]) for s in (self.first, self.next)]
        self.assertFalse(v1.overlaps(v2))
        for network in (v1, v2):
            self.assertTrue(network.is_private)
            for other in ("10.212.0.0/16", "10.96.0.0/12"):
                self.assertFalse(network.overlaps(ipaddress.ip_network(other)))

    def test_confirmation_is_scoped_to_action_and_release(self):
        for action, confirm in (("cloud-apply", "cloud-apply-v1"),
                                ("cloud-destroy", "cloud-apply-v2"),
                                ("deploy", "deploy-v1")):
            with self.subTest(action=action):
                proc = subprocess.run([sys.executable, "scripts/lab.py", action, "cloud", "v2"],
                                      env={"CONFIRM": confirm}, capture_output=True, text=True)
                self.assertEqual(proc.returncode, 3)
                self.assertIn(f"CONFIRM={action}-v2", proc.stderr)
