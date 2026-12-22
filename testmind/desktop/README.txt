TESTMIND AI - LOCAL DESKTOP MONITOR
1. Extract this ZIP to a folder.
2. Install Python 3.10+ with Tk from python.org if not installed.
3. Windows: double-click Start TestMind.bat. macOS/Linux: open Terminal in this folder and run python3 -m testmind.desktop.main (Linux may require python3-tk).
4. Select your Python project folder. Keep TestMind open while coding in any editor. It checks saved .py files approximately every 1.5 seconds.
5. Select a finding for line, evidence and remediation. Only missing-colon fixes are automatically proposed; review the diff before applying.
6. Optional: pip install -r requirements-ml.txt then enable ML ranking. Experimental risk scores are trained on synthetic examples and are not calibrated probabilities.

Source stays on your machine. No code is executed by the scanner. Excludes common dependency/cache directories, symlinks, files over 120 KB and scans at most 500 files. It cannot detect all logic/runtime errors. For unsaved editor edits, install the paired VS Code extension separately.
7. To observe actual runtime errors, run your program yourself with stderr redirected, for example: python app.py 2> errors.log. Click Attach runtime log and select that file. New complete Python tracebacks are displayed with exception, file and line; runtime logs are never uploaded.
