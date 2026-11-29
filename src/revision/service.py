"""Loopback HTTP adapter for G1. No agent filesystem or oracle endpoint."""
import argparse
import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from pydantic import ValidationError

from .contracts import Scenario
from .engine import Episode


def handler(episode: Episode):
    class Handler(BaseHTTPRequestHandler):
        def reply(self, status, body):
            payload = json.dumps(body).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def do_GET(self):
            if self.path == "/health":
                self.reply(200, {"status": "ready"})
            else:
                self.reply(404, {"error": "UNKNOWN_ROUTE"})

        def do_POST(self):
            if not self.path.startswith("/tools/"):
                self.reply(404, {"error": "UNKNOWN_ROUTE"})
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if not 0 < length <= 8192:
                    raise ValueError("invalid length")
                result = episode.dispatch(self.path.removeprefix("/tools/"), self.rfile.read(length))
            except (ValueError, ValidationError):
                self.reply(400, {"error": "INVALID_REQUEST"})
                return
            self.reply(200, result)
    return Handler


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--database", required=True, type=Path)
    parser.add_argument("--scenario", required=True, type=Path)
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    scenario = Scenario.model_validate_json(args.scenario.read_bytes())
    episode = Episode(args.database, scenario)
    try:
        with HTTPServer(("127.0.0.1", args.port), handler(episode)) as server:
            print(f"SERVICE_PORT={server.server_port}", flush=True)
            server.serve_forever()
    finally:
        episode.close()


if __name__ == "__main__":
    main()
