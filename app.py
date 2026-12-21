"""Vercel FastAPI entry point. Local development still uses run.py."""
import os
os.environ.setdefault("TESTMIND_HOSTED", "1")
from testmind.api import app
