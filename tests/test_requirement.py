import unittest
from fastapi.testclient import TestClient
from testmind.api import app

class RequirementDemoTests(unittest.TestCase):
    def test_boundary_verification(self):
        with TestClient(app) as client:
            result=client.get('/api/requirement-demo')
            self.assertEqual(result.status_code,200)
            data=result.json()
            self.assertEqual(data['gate_before'],'failed')
            self.assertEqual(data['gate_after'],'passed')
            self.assertEqual([x['status'] for x in data['before']['results']],['passed','failed','passed','passed'])
            self.assertTrue(all(x['status']=='passed' for x in data['after']['results']))
    def test_requires_get_and_no_user_code(self):
        with TestClient(app) as client:
            self.assertEqual(client.post('/api/requirement-demo',json={'source':'raise SystemExit()'}).status_code,405)
