"""Fictional replay-only browser entry point. All data and computation stay in memory."""
from __future__ import annotations

import csv
import io
import json

from .contracts import ContractError, canonical
from .demo import packet, deliveries
from .engine import Engine
from .rpc import dispatch
from .storage import Store

READ = {"state", "match", "matches", "history", "compare", "coverage", "ticker"}
CSV_FIELDS = ("person_id", "name", "match_id", "version", "known_at", "model_id", "mode", "status",
              "currency", "median", "delta", "move_probability", "target", "interval_low", "interval_high",
              "prior_interval_low", "prior_interval_high", "source_version", "rating_model_id", "price_vintage",
              "horizon", "reason", "freshness_state", "freshness_age_seconds", "freshness_evaluated_at")


def export_csv(rows):
    out = io.StringIO(newline="")
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(CSV_FIELDS)
    for row in rows:
        record = dict(row)
        for field in ("interval", "prior_interval"):
            values = row.get(field)
            if isinstance(values, list) and len(values) == 2:
                record[field + "_low"], record[field + "_high"] = values
        freshness = row.get("freshness") or {}
        for key in ("state", "age_seconds", "evaluated_at"):
            record["freshness_" + key] = freshness.get(key)
        cells = []
        for key in CSV_FIELDS:
            value = record.get(key)
            if isinstance(value, str) and value.lstrip()[:1] in ("=", "+", "@", "-"):
                value = "'" + value
            cells.append("" if value is None else value)
        writer.writerow(cells)
    return out.getvalue()


class BrowserReplay:
    def __init__(self):
        self.store = Store(":memory:", max_bytes=32_000_000)
        self.engine = Engine(self.store)
        self.engine.seed(packet())

    def request(self, operation, args):
        if not isinstance(args, dict):
            raise ContractError("Expected object arguments.")
        if operation == "csv":
            return export_csv(dispatch(self.engine, "ticker", args))
        if operation == "step":
            if set(args) - {"finish"} or type(args.get("finish", False)) is not bool:
                raise ContractError("Invalid replay controls.")
            row = self.store.db.execute("SELECT value FROM metadata WHERE key='replay-index:demo-harbor-athletic'").fetchone()
            if row and int(row[0]) >= len(deliveries()) + 1:
                raise ContractError("Replay already complete. Reload to restart the fictional fixture.")
        elif operation not in READ:
            raise ContractError("The hosted lab supports authored replay and read-only research only.")
        return dispatch(self.engine, operation, args)


replay = None


def browser_dispatch(operation, body):
    global replay
    try:
        if len(body.encode("utf-8")) > 65536:
            raise ContractError("Browser request exceeds 64 KiB.")
        if replay is None:
            replay = BrowserReplay()
        return canonical({"value": replay.request(operation, json.loads(body))})
    except (ContractError, ValueError, KeyError, TypeError) as exc:
        return canonical({"error": str(exc)})
