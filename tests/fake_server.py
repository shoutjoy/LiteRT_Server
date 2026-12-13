"""Deterministic fixture for real subprocess lifecycle tests (no inference)."""
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import sys


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps({"data": []}).encode())


HTTPServer(("127.0.0.1", int(sys.argv[1])), Handler).serve_forever()
