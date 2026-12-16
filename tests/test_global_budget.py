import multiprocessing as mp
from pathlib import Path
import sqlite3
import tempfile
import unittest
from token_guard.global_budget import GlobalBudget, Rejected, units

def worker(path, i, start, queue):
    g = GlobalBudget(path)
    start.wait()
    try:
        g.reserve(f'r{i}', '0.04', bounds_verified=True)
        queue.put(True)
    except Rejected:
        queue.put(False)

def crash_worker(path):
    import os
    GlobalBudget(path).reserve('crashed','0.08',bounds_verified=True)
    os._exit(19)

class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/'b.db'; self.g=GlobalBudget.create(self.path,'0.10')
    def reserve(self, i='a', amount='0.06'):
        return self.g.reserve(i,amount,bounds_verified=True)
    def test_exact_fit(self):
        self.reserve('a','0.06'); self.reserve('b','0.04'); self.assertEqual(self.g.snapshot()['remaining'],0)
    def test_overcommit(self):
        self.reserve(); self.assertRaises(Rejected,self.reserve,'b','0.05')
    def test_restart(self):
        self.reserve(); self.g=GlobalBudget(self.path); self.assertRaises(Rejected,self.reserve,'b','0.05')
    def test_reuse(self):
        self.reserve(); self.g.settle('a','0'); self.assertRaises(Rejected,self.reserve)
    def test_settlement(self):
        self.reserve(); self.g.settle('a','0.02'); self.reserve('b','0.08'); self.assertEqual(self.g.snapshot()['remaining'],0)
    def test_idempotence(self):
        self.reserve(); self.g.settle('a','0.02'); self.g.settle('a','0.02'); self.assertEqual(self.g.snapshot()['spent'],units('0.02'))
    def test_unknown(self):
        self.reserve(); self.assertRaises(Rejected,self.g.settle,'a',None); self.assertTrue(GlobalBudget(self.path).snapshot()['blocked']); self.assertEqual(self.g.snapshot()['held'],units('0.06')); self.assertRaises(Rejected,self.reserve,'b','0.01')
    def test_breach(self):
        self.reserve(); self.assertRaises(Rejected,self.g.settle,'a','0.07'); self.assertTrue(self.g.snapshot()['blocked'])
    def test_conflict(self):
        self.reserve(); self.g.settle('a','0.02'); self.assertRaises(Rejected,self.g.settle,'a','0.03'); self.assertTrue(self.g.snapshot()['blocked'])
    def test_unrecognized_settlement(self):
        self.assertRaises(Rejected,self.g.settle,'missing','0'); self.assertTrue(self.g.snapshot()['blocked'])
    def test_no_recreation(self):
        self.path.unlink(); self.assertRaises(sqlite3.OperationalError,GlobalBudget,self.path); self.assertFalse(self.path.exists())
    def test_existing_db(self): self.assertRaises(FileExistsError,GlobalBudget.create,self.path,'0.20')
    def test_invalid_bound(self):
        for x in [True,0.1,'NaN','-1','0.0000000000001',None]:
            with self.subTest(x=x): self.assertRaises(Rejected,self.reserve,'a',x)
    def test_attestation(self): self.assertRaises(Rejected,self.g.reserve,'a','0.01')
    def test_concurrent(self):
        ctx=mp.get_context('spawn'); start=ctx.Event(); q=ctx.Queue(); procs=[ctx.Process(target=worker,args=(self.path,i,start,q)) for i in range(8)]
        for p in procs:p.start()
        start.set(); results=[q.get(timeout=20) for _ in procs]
        for p in procs:p.join(20); self.assertEqual(p.exitcode,0)
        self.assertEqual(sum(results),2); self.assertEqual(self.g.snapshot()['held'],units('0.08'))
    def test_crash(self):
        ctx=mp.get_context('spawn'); p=ctx.Process(target=crash_worker,args=(self.path,)); p.start(); p.join(20); self.assertEqual(p.exitcode,19)
        self.g=GlobalBudget(self.path); self.assertRaises(Rejected,self.reserve,'b','0.03'); self.assertEqual(self.g.snapshot()['held'],units('0.08'))

if __name__=='__main__': unittest.main()
