"""Read-only, independent state inspection for the trusted E2E harness."""
import json
import sqlite3
import sys
from contextlib import closing
from pathlib import Path


def main() -> None:
    database = Path(sys.argv[1]).resolve()
    with closing(sqlite3.connect(database.as_uri() + "?mode=ro", uri=True)) as connection:
        connection.row_factory = sqlite3.Row
        rows = connection.execute(
            "SELECT commitment_id, request_id, vendor_id, quantity, status "
            "FROM commitments ORDER BY commitment_id"
        ).fetchall()
    print(json.dumps([dict(row) for row in rows], sort_keys=True))


if __name__ == "__main__":
    main()
