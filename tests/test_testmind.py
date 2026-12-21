import unittest, os, tempfile, base64, io, zipfile
from unittest.mock import patch
from fastapi.testclient import TestClient
from testmind.api import app
from testmind.analyzer import scan,FEATURES
from testmind.ml import train,predict
from testmind.demo import DEMO,FIXED,DEMO_CASES
from testmind.testgen import plan,pytest_source
from testmind.retrieval import retrieve
from testmind.runner import trusted_local
class EngineTests(unittest.TestCase):
    def test_mutable_default(self): self.assertEqual(scan("def f(x=[]):\n return x")["findings"][0]["rule"],"TM001")
    def test_syntax(self): self.assertFalse(scan("def :")["syntax_ok"])
    def test_zero_divisor(self): self.assertIn("TM004",[x["rule"] for x in scan("x=5/0")["findings"]])
    def test_secret_value_not_echoed(self): self.assertNotIn("sensitive",scan("password='sensitive'")["findings"][0]["evidence"])
    def test_unsafe_eval(self): self.assertIn("TM003",[x["rule"] for x in scan("eval('1')")["findings"]])
    def test_scan_never_executes(self):
        self.assertTrue(scan("raise SystemExit(1)")["syntax_ok"])
    def test_model_train(self):
        _,_,report=train()
        self.assertTrue(set(report["training_groups"]).isdisjoint(report["test_groups"]))
        self.assertEqual(report["samples"],240)
        self.assertIn("Random Forest",report["models"])
    def test_prediction(self):
        result=predict(scan(DEMO)["features"]);self.assertTrue(0<=result["score"]<=100)
        self.assertTrue(result["contributions"])
    def test_test_plan(self):
        cases=plan(scan(DEMO)["functions"]);self.assertTrue(cases);self.assertFalse(any(c["expected_set"] for c in cases))
        self.assertIn("pytest.skip",pytest_source(cases))
    def test_demo_regression(self):
        before=trusted_local(DEMO,DEMO_CASES);after=trusted_local(FIXED,DEMO_CASES)
        self.assertEqual(sum(x["status"]=="passed" for x in before["results"]),4)
        self.assertEqual(sum(x["status"]=="passed" for x in after["results"]),8)
    def test_retrieval(self):
        r=retrieve(DEMO,"mutable default argument")
        self.assertTrue(any("TM001" in x["ref"] for x in r["matches"]))
class APITests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.env=patch.dict(os.environ,{"TESTMIND_DB":self.tmp.name+"/test.db"});self.env.start()
        self.client=TestClient(app)
    def tearDown(self):
        self.client.close();self.env.stop();self.tmp.cleanup()
    def test_frontend(self):
        self.assertEqual(self.client.get("/").status_code,200)
        self.assertEqual(self.client.get("/app.js").status_code,200)
    def test_analyze_and_history(self):
        r=self.client.post("/api/analyze",json={"source":DEMO})
        self.assertEqual(r.status_code,200);self.assertEqual(len(r.json()["findings"]),4)
        h=self.client.get("/api/history").json();self.assertEqual(len(h),1);self.assertNotIn("evidence",h[0]["report"]["findings"][0])
        self.assertEqual(self.client.delete("/api/history").status_code,200);self.assertEqual(self.client.get("/api/history").json(),[])
    def test_compare(self):
        r=self.client.post("/api/compare",json={"source":FIXED,"previous":DEMO}).json()
        self.assertIn({"rule":"TM001","count":1},r["resolved"])
    def test_demo(self):
        self.assertEqual(self.client.get("/api/demo-run").status_code,200)
    def test_disabled_docker(self):
        with patch("testmind.runner.docker_available",return_value=False):
            self.assertEqual(self.client.post("/api/run",json={"source":DEMO,"cases":DEMO_CASES}).status_code,503)
    def test_archive(self):
        b=io.BytesIO()
        with zipfile.ZipFile(b,"w") as z:z.writestr("proj/source.py",DEMO)
        r=self.client.post("/api/archive",json={"content":base64.b64encode(b.getvalue()).decode()})
        self.assertEqual(r.status_code,200);self.assertEqual(len(r.json()["files"]),1)
    def test_archive_invalid(self):
        self.assertEqual(self.client.post("/api/archive",json={"content":"bad"}).status_code,400)
    def test_export(self):
        r=self.client.post("/api/export-tests",json={"source":DEMO,"cases":DEMO_CASES})
        self.assertEqual(r.status_code,200);compile(r.json()["code"],"test_source.py","exec")
    def test_rag_requires_configuration(self):
        with patch("testmind.llm.configured",return_value=False):
            r=self.client.post("/api/retrieve",json={"source":DEMO,"question":"average","consent":True})
            self.assertEqual(r.status_code,503)
    def test_rag_consent_gate(self):
        with patch("testmind.llm.generate_answer",return_value="example answer") as mock:
            r=self.client.post("/api/retrieve",json={"source":DEMO,"question":"average","consent":False})
            self.assertEqual(r.status_code,200);mock.assert_not_called()
            r=self.client.post("/api/retrieve",json={"source":DEMO,"question":"average","consent":True})
            self.assertEqual(r.json()["answer"],"example answer")
if __name__=="__main__":unittest.main()
