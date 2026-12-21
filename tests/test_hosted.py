import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from testmind.api import app
from testmind.demo import DEMO,DEMO_CASES

class HostedTests(unittest.TestCase):
    def setUp(self):
        self.env=patch.dict("os.environ",{"TESTMIND_HOSTED":"1"})
        self.env.start()
        self.client=TestClient(app)
    def tearDown(self):
        self.client.close()
        self.env.stop()
    def test_health(self):
        r=self.client.get("/api/health").json()
        self.assertTrue(r["hosted"])
        self.assertFalse(r["llm_configured"])
    def test_analysis_no_server_history(self):
        with patch("testmind.storage.save") as save:
            self.assertEqual(self.client.post("/api/analyze",json={"source":DEMO}).status_code,200)
            save.assert_not_called()
        self.assertEqual(self.client.get("/api/history").json(),[])
        self.assertEqual(self.client.delete("/api/history").status_code,403)
    def test_refuse_uploaded_code_execution(self):
        with patch("testmind.api.isolated") as execute:
            self.assertEqual(self.client.post("/api/run",json={"source":DEMO,"cases":DEMO_CASES}).status_code,503)
            execute.assert_not_called()
    def test_no_external_llm(self):
        with patch("testmind.llm.generate_answer") as generate:
            self.assertEqual(self.client.post("/api/retrieve",json={"source":DEMO,"question":"average","consent":True}).status_code,503)
            generate.assert_not_called()
    def test_trusted_demo(self):
        r=self.client.get("/api/demo-run").json()
        self.assertEqual(sum(x["status"]=="passed" for x in r["before"]["results"]),4)
        self.assertEqual(sum(x["status"]=="passed" for x in r["after"]["results"]),8)
