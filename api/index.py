import os
import sys

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from app import VaultHandler


class handler(VaultHandler):
    def _normalize_path(self):
        clean = (self.path or "/").split("?", 1)[0]
        if clean in ("", "/api/index", "/api/index.py"):
            clean = "/"
        self.path = clean

    def do_GET(self):
        self._normalize_path()
        super().do_GET()

    def do_POST(self):
        self._normalize_path()
        super().do_POST()
