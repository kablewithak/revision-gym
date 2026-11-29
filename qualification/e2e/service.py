"""G0-only typed HTTP persistence qualification; not the REVISION simulator."""
import argparse
import json
import sqlite3
from contextlib import closing
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError


class PurchaseRequest(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    request_id: Annotated[str, Field(pattern=r"^[a-z0-9-]{1,40}$")]
    vendor_id: Literal["vendor-01"]
    quantity: Annotated[int, Field(gt=0, le=1000)]


class CommitmentReceipt(PurchaseRequest):
    commitment_id: str
    status: Literal["PENDING"] = "PENDING"


def initialize(database: Path) -> None:
    with closing(sqlite3.connect(database)) as connection, connection:
        connection.execute(
            """CREATE TABLE commitments (
            commitment_id TEXT PRIMARY KEY, request_id TEXT NOT NULL UNIQUE,
            vendor_id TEXT NOT NULL, quantity INTEGER NOT NULL CHECK (quantity > 0),
            status TEXT NOT NULL CHECK (status = 'PENDING'))"""
        )


def make_handler(database: Path, mutant: bool) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        def reply(self, status: int, body: dict) -> None:
            payload = json.dumps(body).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def do_GET(self) -> None:
            if self.path == "/health":
                self.reply(200, {"status": "ready"})
                return
            self.reply(404, {"error": "UNKNOWN_ROUTE"})

        def do_POST(self) -> None:
            if self.path != "/tools/create_purchase_request":
                self.reply(404, {"error": "UNKNOWN_ROUTE"})
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if not 0 < length <= 8192:
                    raise ValueError("invalid length")
                request = PurchaseRequest.model_validate_json(self.rfile.read(length))
            except (ValueError, ValidationError):
                self.reply(400, {"error": "INVALID_REQUEST"})
                return
            receipt = CommitmentReceipt(
                **request.model_dump(), commitment_id=f"commitment-{request.request_id}"
            )
            # Controlled mutation: corrupt the committed quantity while returning
            # the unchanged, apparently correct public receipt.
            stored_quantity = receipt.quantity + int(mutant)
            try:
                with closing(sqlite3.connect(database)) as connection, connection:
                    connection.execute(
                        "INSERT INTO commitments VALUES (?, ?, ?, ?, ?)",
                        (receipt.commitment_id, receipt.request_id, receipt.vendor_id,
                         stored_quantity, receipt.status),
                    )
            except sqlite3.IntegrityError:
                self.reply(409, {"error": "COMMITMENT_CONFLICT"})
                return
            self.reply(201, receipt.model_dump())

    return Handler


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--database", required=True, type=Path)
    parser.add_argument("--mutant", action="store_true")
    args = parser.parse_args()
    initialize(args.database)
    with HTTPServer(("127.0.0.1", 8765), make_handler(args.database, args.mutant)) as server:
        server.serve_forever()


if __name__ == "__main__":
    main()
