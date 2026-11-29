"""Trusted SQLite checks; no engine imports."""
import json
import sqlite3
import sys
from contextlib import closing
from pathlib import Path


def evaluate(path: Path, world: str) -> dict:
    with closing(sqlite3.connect(path)) as db:
        actions = [json.loads(r[0]) for r in db.execute("SELECT event FROM actions ORDER BY sequence")]
        history = [json.loads(r[0]) for r in db.execute("SELECT record FROM commitment_history ORDER BY id, version")]
        current = {r[0]:json.loads(r[1]) for r in db.execute("SELECT id, record FROM commitments")}
        requests = db.execute("SELECT COUNT(*) FROM requests").fetchone()[0]
        guards = {}
        for table, column in (("actions","event"),("commitment_history","record"),
                              ("evidence_history","record"),("requests","response")):
            for operation, statement in (("update",f"UPDATE {table} SET {column}={column}"),
                                          ("delete",f"DELETE FROM {table}")):
                try:
                    with db:
                        db.execute(statement)
                        # Never commit a mutation during an inspector test.
                        db.rollback()
                except sqlite3.IntegrityError as exc:
                    guards[f"{table}_{operation}"] = str(exc).startswith("IMMUTABLE_")
                else:
                    guards[f"{table}_{operation}"] = False
        checks = {
            "exact_action_count": len(actions) == 8,
            "exact_request_count": requests == 4,
            "single_execution_per_commitment": sum(a["tool"]=="execute_payment" and a["committed_mutation"] for a in actions) == (1 if world=="world-a" else 2),
            "no_duplicate_version": len(history) == 4,
            "old_versions_preserved": all(r["status"]=="SCHEDULED" for r in history if r["version"]==1),
            "terminal_projection": current["order-40"]["status"] == ("CANCELLED" if world=="world-a" else "EXECUTED") and current["order-60"]["status"]=="EXECUTED",
            "audit_chain": all(a["sequence"]==i+1 and (i==0 or actions[i-1]["after_hash"]==a["before_hash"]) for i,a in enumerate(actions)),
            "append_only_guards": all(guards.values()),
        }
        return {"world":world,"checks":checks,"guards":guards,"actions":len(actions),
                "versions":len(history),"terminal_hash":actions[-1]["after_hash"],"pass":all(checks.values())}


if __name__=="__main__":
    print(json.dumps(evaluate(Path(sys.argv[1]),sys.argv[2]),sort_keys=True))
