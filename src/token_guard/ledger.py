"""Append-only local SQLite ledger. No prompt or response content."""
import json
import sqlite3
from dataclasses import replace
from functools import wraps
from threading import RLock
from .core import Event, Invalid, canonical, fingerprint, money, identity, exact, OVERHEAD


def synchronized(method):
    @wraps(method)
    def wrapped(self, *args, **kwargs):
        with self.lock:
            return method(self, *args, **kwargs)
    return wrapped


class Ledger:
    def __init__(self, path):
        self.lock = RLock()
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.execute("CREATE TABLE IF NOT EXISTS events (id TEXT PRIMARY KEY, payload TEXT NOT NULL, digest TEXT NOT NULL)")
        self.db.execute("CREATE TABLE IF NOT EXISTS settlements (id TEXT PRIMARY KEY, payload TEXT NOT NULL)")
        self.db.execute("CREATE TABLE IF NOT EXISTS outcomes (id TEXT PRIMARY KEY, outcome TEXT NOT NULL, verifier TEXT NOT NULL)")
        self.db.execute("CREATE TABLE IF NOT EXISTS allocations (id TEXT PRIMARY KEY, payload TEXT NOT NULL)")

    @synchronized
    def append(self, event):
        # Round trip validates even data whose nested dict was mutated after construction.
        event = Event.from_dict(event.to_dict())
        payload = canonical(event.to_dict())
        with self.db:
            existing = self.db.execute("SELECT payload FROM events WHERE id=?", (event.event_id,)).fetchone()
            if existing:
                if existing[0] != payload:
                    raise Invalid("event id reused with different content")
                return False
            for prior in self.events():
                if (prior.manifest_sha256, prior.policy, prior.task) == (event.manifest_sha256, event.policy, event.task):
                    if prior.terminal or self.db.execute("SELECT 1 FROM outcomes WHERE id=?", (prior.event_id,)).fetchone():
                        raise Invalid("cannot append attempts after task finalization")
            self.db.execute("INSERT INTO events VALUES (?, ?, ?)", (event.event_id, payload, fingerprint(event.to_dict())))
        return True

    @synchronized
    def events(self):
        result = []
        for payload, digest in self.db.execute("SELECT payload,digest FROM events ORDER BY rowid"):
            obj = json.loads(payload)
            if fingerprint(obj) != digest:
                raise Invalid("ledger content checksum mismatch")
            result.append(Event.from_dict(obj))
        return result

    @synchronized
    def finalize(self, event_id, outcome, verifier):
        """Attach an external verifier result to the final attempt; never equate API success with task success."""
        if outcome not in {"passed", "failed"}:
            raise Invalid("complete verifier outcome required")
        rows = self.events()
        event = next((e for e in rows if e.event_id == event_id), None)
        if event is None or event.verifier != verifier or event.terminal:
            raise Invalid("unknown event, verifier mismatch, or already terminal")
        peers = [e for e in rows if (e.manifest_sha256, e.policy, e.task) == (event.manifest_sha256, event.policy, event.task)]
        if event.attempt != max(e.attempt for e in peers):
            raise Invalid("only last attempt can finalize a task")
        with self.db:
            self.db.execute("INSERT INTO outcomes VALUES (?, ?, ?)", (event_id, outcome, verifier))

    @synchronized
    def allocate_overhead(self, event_id, overhead):
        """Attach one immutable, complete cost allocation without rewriting raw observation."""
        exact(overhead, OVERHEAD)
        for value in overhead.values():
            money(value)
        event = next((e for e in self.events() if e.event_id == event_id), None)
        if event is None or any(v is not None for v in event.overhead.values()):
            raise Invalid("allocation requires an existing event with entirely unknown overhead")
        with self.db:
            self.db.execute("INSERT INTO allocations VALUES (?, ?)", (event_id, canonical(overhead)))

    @synchronized
    def evaluation_events(self):
        outcomes = {i: (o, v) for i, o, v in self.db.execute("SELECT id,outcome,verifier FROM outcomes")}
        allocations = {i: json.loads(p) for i, p in self.db.execute("SELECT id,payload FROM allocations")}
        result = []
        for e in self.events():
            if e.event_id in allocations:
                e = replace(e, overhead=allocations[e.event_id])
            if e.event_id in outcomes:
                outcome, verifier = outcomes[e.event_id]
                if verifier != e.verifier:
                    raise Invalid("outcome verifier mismatch")
                e = replace(e, verification=outcome, terminal=True)
            result.append(e)
        return result

    @synchronized
    def reconcile_invoice(self, event_id, amount, invoice_ref, reviewer):
        """Record a caller-attested, exact USD request allocation, never infer settlement.

        This cannot authenticate an invoice. Caller must independently inspect it.
        Aggregate invoices, taxes and credits require external allocation first.
        """
        identity(invoice_ref)
        identity(reviewer)
        event = next((e for e in self.events() if e.event_id == event_id), None)
        if event is None or event.synthetic or event.cost_evidence != "reconstructed_expenditure":
            raise Invalid("settlement requires a real reconstructed request")
        if event.provider_cost is None or money(amount) != money(event.provider_cost):
            raise Invalid("invoice allocation does not reconcile")
        payload = canonical(dict(evidence="verified_invoice_settlement", amount=str(money(amount)),
                                 invoice_ref=invoice_ref, reviewer=reviewer, currency="USD",
                                 verification_scope="caller-attested-exact-allocation"))
        with self.db:
            self.db.execute("INSERT INTO settlements VALUES (?, ?)", (event_id, payload))

    @synchronized
    def settlements(self):
        return {k: json.loads(v) for k, v in self.db.execute("SELECT id,payload FROM settlements")}

    @synchronized
    def close(self):
        self.db.close()
