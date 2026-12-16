"""Offline, single-host shared lifetime budget. All dispatch must use this guard.
Caller supplies a verified hard maximum for the entire execution, including retries.
No provider calls, network enforcement, reset, or automatic uncertain-hold release.
"""
from contextlib import contextmanager
from decimal import Decimal, InvalidOperation
from pathlib import Path
import re
import sqlite3

SCALE = 10**12
MAX = 10**18  # up to USD 1 million, fits SQLite signed integers

class Rejected(ValueError):
    pass

def units(value):
    if type(value) not in (str, int, Decimal):
        raise Rejected('exact decimal required')
    try:
        d = Decimal(value)
        if not d.is_finite() or d < 0 or d > Decimal(1_000_000):
            raise Rejected('invalid amount')
        if d.as_tuple().exponent < -12:
            raise Rejected('unsupported precision')
        n, den = d.as_integer_ratio()
        q, r = divmod(n*SCALE, den)
        if r or q > MAX:
            raise Rejected('unsupported precision or magnitude')
        return q
    except (InvalidOperation, OverflowError, ValueError) as e:
        raise Rejected('invalid exact amount') from e

def identity(s):
    if not isinstance(s,str) or not re.fullmatch(r'[A-Za-z0-9_.:/-]{1,128}',s):
        raise Rejected('invalid request id')
    return s

class GlobalBudget:
    def __init__(self, path):
        self.path = Path(path).resolve()
        with self._tx() as db:
            if db.execute('SELECT version FROM budget WHERE id=1').fetchone() != (1,):
                raise Rejected('unknown budget schema')

    @classmethod
    def create(cls, path, cap):
        cap = units(cap)
        path = Path(path).resolve()
        # Explicit creation only; never silently recreate a missing ledger.
        with path.open('xb'):
            pass
        db = sqlite3.connect(path)
        try:
            db.execute('PRAGMA synchronous=FULL')
            db.executescript('''BEGIN IMMEDIATE;
            CREATE TABLE budget(id INTEGER PRIMARY KEY CHECK(id=1), version INTEGER NOT NULL,
                cap INTEGER NOT NULL, blocked INTEGER NOT NULL CHECK(blocked IN (0,1)));
            CREATE TABLE holds(id TEXT PRIMARY KEY, upper INTEGER NOT NULL CHECK(upper>=0),
                actual INTEGER CHECK(actual>=0 AND actual<=upper));''')
            db.execute('INSERT INTO budget VALUES(1,1,?,0)',(cap,))
            db.commit()
        finally:
            db.close()
        return cls(path)

    @contextmanager
    def _tx(self):
        # mode=rw refuses a missing database. All operations serialize across processes.
        db = sqlite3.connect(self.path.as_uri()+'?mode=rw', uri=True, timeout=10)
        try:
            db.execute('PRAGMA synchronous=FULL')
            db.execute('BEGIN IMMEDIATE')
            yield db
            db.commit()
        except BaseException:
            db.rollback()
            raise
        finally:
            db.close()

    @staticmethod
    def _state(db):
        cap, blocked = db.execute('SELECT cap,blocked FROM budget WHERE id=1').fetchone()
        spent, held = db.execute('SELECT COALESCE(SUM(actual),0), COALESCE(SUM(CASE WHEN actual IS NULL THEN upper ELSE 0 END),0) FROM holds').fetchone()
        return cap, blocked, spent, held

    def reserve(self, request_id, upper, *, bounds_verified=False):
        identity(request_id)
        if bounds_verified is not True:
            raise Rejected('verified whole-execution bound required')
        upper = units(upper)
        with self._tx() as db:
            cap, blocked, spent, held = self._state(db)
            if blocked or spent+held+upper > cap:
                raise Rejected('budget blocked or insufficient capacity')
            if db.execute('SELECT 1 FROM holds WHERE id=?',(request_id,)).fetchone():
                raise Rejected('request id already used; never redispatch')
            db.execute('INSERT INTO holds VALUES(?,?,NULL)',(request_id, upper))
        # Return only after durable commit. Caller may dispatch once.
        return upper

    def settle(self, request_id, actual):
        identity(request_id)
        error = None
        with self._tx() as db:
            row = db.execute('SELECT upper,actual FROM holds WHERE id=?',(request_id,)).fetchone()
            if row is None:
                error = 'unknown request'
            else:
                upper, prior = row
                try:
                    a = units(actual)
                    if a > upper or (prior is not None and a != prior):
                        raise Rejected('bound breached or conflicting settlement')
                except Rejected as exc:
                    error = str(exc)
                else:
                    if prior is None:
                        db.execute('UPDATE holds SET actual=? WHERE id=?',(a,request_id))
            if error:
                db.execute('UPDATE budget SET blocked=1 WHERE id=1')
        if error:
            raise Rejected(error)

    def snapshot(self):
        with self._tx() as db:
            cap, blocked, spent, held = self._state(db)
            return dict(cap=cap, blocked=bool(blocked), spent=spent, held=held, remaining=cap-spent-held, units_per_usd=SCALE)
