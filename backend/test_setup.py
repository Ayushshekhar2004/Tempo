import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
from .main import create_app
from .setup import recommended


class SetupTests(unittest.TestCase):
    def test_choices(self):
        self.assertEqual([recommended(n) for n in (0,4,6,8,16)],
                         ["off","off","qwen3:1.7b","qwen3:4b-instruct","qwen3:4b-instruct"])

    def test_permissions_and_persistence(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "private.db"
            with TestClient(create_app(db)) as c:
                self.assertEqual(c.get("/api/setup", headers={"Host":"site.invalid"}).status_code,400)
                self.assertEqual(c.post("/api/setup/engine",headers={"Origin":"https://site.invalid"}).status_code,403)
                self.assertEqual(c.put("/api/setup",json={"model":"other"}).status_code,422)
                c.put("/api/setup",json={"model":"off","auto":True}).raise_for_status()
                self.assertEqual(c.post("/api/coach",json={"question":"Help"}).status_code,409)
                self.assertFalse(c.get("/api/setup").json()["settings"]["auto"])
                c.put("/api/setup",json={"model":"qwen3:1.7b"}).raise_for_status()
            with TestClient(create_app(db)) as c:
                self.assertEqual(c.get("/api/setup").json()["settings"]["model"],"qwen3:1.7b")
                self.assertEqual(c.post("/api/coach",json={"automatic":True,"question":"Explain","url":"demo","ply":1}).status_code,409)
                c.delete("/api/setup/explanations").raise_for_status()
