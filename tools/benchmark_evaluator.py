"""Compare local evaluator runtime/errors with the pinned previous public implementation.

Runs invented inputs only. Requires a Git checkout with the pinned public commit.
No competitor comparison or product-wide speed/savings claim.
"""
import copy
from dataclasses import replace
import json
from pathlib import Path
import statistics
import subprocess
import sys
import time
import types

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'tests'))
from test_evaluate_scaling import fixture
from token_guard.evaluate import compare

BASE = '498fd367cc40192a810558d6fd284a93e0f08432'


def main():
    raw = subprocess.check_output(['git', '-c', 'safe.directory='+str(ROOT), 'show',
                                   BASE+':src/token_guard/evaluate.py'], cwd=ROOT)
    import hashlib
    original = types.ModuleType('token_guard._benchmark_baseline')
    exec(compile(raw, '<pinned-public-evaluator>', 'exec'), original.__dict__)
    timings = []
    for tasks in (50,250,1000):
        args = fixture(tasks)
        elapsed = []
        for fn in (original.compare, compare):
            values = []
            for _ in range(3):
                start = time.perf_counter()
                result = fn(*args)
                values.append(time.perf_counter()-start)
            elapsed.append(statistics.median(values))
        assert original.compare(*args) == compare(*args)
        timings.append(dict(tasks=tasks, attempts=2*tasks, baseline_seconds=elapsed[0],
                            accelerated_seconds=elapsed[1], speedup=elapsed[0]/elapsed[1]))
    variants = []
    for kind in ('clean','missing_task','duplicate','wrong_manifest','unknown_cost','retry_gap','missing_price','wrong_charge','incomplete'):
        m,e,p = fixture()
        if kind=='missing_task': e.pop()
        elif kind=='duplicate': e.append(e[0])
        elif kind=='wrong_manifest': e[-1]=replace(e[-1],manifest_sha256='0'*64)
        elif kind=='unknown_cost': e[-1]=replace(e[-1],provider_cost=None)
        elif kind=='retry_gap': e[-1]=replace(e[-1],attempt=1)
        elif kind=='missing_price':
            m['synthetic']=False
            from token_guard.core import fingerprint
            e=[replace(x,synthetic=False,manifest_sha256=fingerprint(m),usage_evidence='measured_usage',cost_evidence='reconstructed_expenditure') for x in e]
            p={}
        elif kind=='wrong_charge':
            m['synthetic']=False
            from token_guard.core import fingerprint
            e=[replace(x,synthetic=False,manifest_sha256=fingerprint(m),usage_evidence='measured_usage',cost_evidence='reconstructed_expenditure',provider_cost='0') for x in e]
        elif kind=='incomplete': e[-1]=replace(e[-1],verification='incomplete')
        outcomes=[]
        for fn in (original.compare,compare):
            try: outcomes.append(('result',fn(copy.deepcopy(m),e,p)))
            except Exception as exc: outcomes.append((type(exc).__name__,str(exc)))
        assert outcomes[0]==outcomes[1],kind
        variants.append(kind)
    print(json.dumps(dict(baseline_commit=BASE,baseline_source_sha256=hashlib.sha256(raw).hexdigest(),
                          repeats=3,timings=timings,decision_and_error_parity=variants,
                          scope='local synthetic algorithm microbenchmark; no product-wide speed claim'),indent=2))


if __name__=='__main__': main()
