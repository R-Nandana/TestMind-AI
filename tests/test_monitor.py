import json, os, tempfile, unittest, subprocess, sys, zipfile, io
from pathlib import Path
from fastapi.testclient import TestClient
from testmind.api import app
from testmind.monitor import ProjectMonitor, TracebackMonitor, inspect_source, replace_verified, fingerprint
from testmind.packages import desktop_zip, extension_vsix

class MonitoringTests(unittest.TestCase):
    def test_fix_verifies_syntax(self):
        r=inspect_source('def f()\n    return 1\n')
        self.assertFalse(r['syntax_ok'])
        self.assertEqual(r['fix']['fixed'],'def f():\n    return 1\n')
        self.assertTrue(inspect_source(r['fix']['fixed'])['syntax_ok'])
    def test_no_ambiguous_or_semantic_fix(self):
        for source in ('def f() # comment\n    return 1\n','return 1\n','x = 1/0\n','def f(\n'):
            self.assertIsNone(inspect_source(source)['fix'])
    def test_watching_add_change_delete_and_skip(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);file=p/'main.py';file.write_text('x = 1/0\n')
            (p/'.venv').mkdir();(p/'.venv'/'ignored.py').write_text('x=1/0')
            m=ProjectMonitor(p)
            first=m.sweep();self.assertEqual(first['files'],1);self.assertEqual(first['findings'][0]['rule'],'TM004')
            self.assertEqual(len(m.sweep()['events']),1)
            file.write_text('x = 1\n');second=m.sweep()
            self.assertEqual(second['findings'],[]);self.assertEqual(second['events'][-1]['resolved'],1)
            file.unlink();self.assertEqual(m.sweep()['files'],0)
    def test_repair_rejects_changed_hash_and_path(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);f=p/'main.py';src='if True\n    pass\n';f.write_text(src)
            with self.assertRaises(ValueError):replace_verified(p,'main.py','wrong')
            with self.assertRaises(ValueError):replace_verified(p,'../main.py',fingerprint(src))
            replace_verified(p,'main.py',fingerprint(src));self.assertEqual(f.read_text(),'if True:\n    pass\n')
    def test_log_append_partial_and_rotation(self):
        with tempfile.TemporaryDirectory() as d:
            f=Path(d)/'errors.log';f.write_text('Traceback (most recent call last):\n  File "main.py", line 8, in <module>\n')
            m=TracebackMonitor(f);self.assertEqual(m.sweep(),[])
            with f.open('a') as fh:fh.write('    1 / 0\nZeroDivisionError: division by zero\n')
            result=m.sweep();self.assertEqual(result[0]['line'],8);self.assertEqual(result[0]['exception'],'ZeroDivisionError')
            self.assertEqual(len(m.sweep()),1)
    def test_no_execution(self):
        with tempfile.TemporaryDirectory() as d:
            target=Path(d)/'executed.txt'
            inspect_source(f'open({str(target)!r}, "w").write("danger")')
            self.assertFalse(target.exists())
    def test_extension_package_and_bridge(self):
        with tempfile.TemporaryDirectory() as d:
            with zipfile.ZipFile(io.BytesIO(extension_vsix())) as z:
                self.assertIsNone(z.testzip());z.extractall(d)
                self.assertIn('extension.vsixmanifest',z.namelist())
            bridge=Path(d)/'extension'/'bridge.py'
            output=subprocess.run([sys.executable,'-I',str(bridge)],input=json.dumps({'source':'if True\n    pass','filename':'test.py'}),encoding='utf-8',capture_output=True,check=True,timeout=8)
            self.assertEqual(json.loads(output.stdout)['fix']['replacement'],':')
    def test_desktop_download(self):
        with zipfile.ZipFile(io.BytesIO(desktop_zip())) as z:
            self.assertIsNone(z.testzip());self.assertIn('Start TestMind.bat',z.namelist());self.assertIn('testmind/desktop/main.py',z.namelist())
        client=TestClient(app)
        self.assertEqual(client.get('/download/desktop').status_code,200)
        self.assertTrue(client.get('/download/vscode').content.startswith(b'PK'))
        self.assertFalse(client.post('/api/live-check',json={'source':'def f()\n    pass'}).json()['syntax_ok'])
