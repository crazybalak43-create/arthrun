"""Harness checks only; never claim these as model task performance."""
import json,tempfile
from pathlib import Path
from controller import State,conventional_keep,tg_keep
from run import dry_run,payload
from budget_guard import BudgetGuard

root=Path(__file__).parent
tasks=json.loads((root/'tasks.json').read_text())
cfg=json.loads((root/'config.json').read_text())
assert len(tasks)==4
for task in tasks:
    b=State('B');c=State('C')
    for obs in task['initial_observations']:
        assert conventional_keep(obs)==tg_keep(obs)
        b.observe(obs);c.observe(obs)
    assert 'P0' in b.retained and 'P1' not in b.retained
    for r in task['rounds']:
        for obs in r['updates']:b.observe(obs);c.observe(obs)
        assert b.context()==c.context()
        assert b.retrieve(['P1'])==c.retrieve(['P1'])
    if task['kind']=='stale_revision':
        assert b.latest['P0']['revision']==2
        assert b.retained['P0']['revision']==2
    try:b.retrieve(['unknown'])
    except ValueError:pass
    else:raise AssertionError('Unknown retrieval accepted')
with tempfile.TemporaryDirectory() as d:
    g=BudgetGuard(Path(d)/'budget.jsonl')
    for i in range(48):g.reserve(str(i),4096,256,'0.4','1.6')
    assert str(g.reserved)=='0.098304'
    try:g.reserve('49',4096,256,'0.4','1.6')
    except RuntimeError:pass
    else:raise AssertionError('49th call accepted')
    g.log.close()
try:payload([{'role':'user','content':'x'*4000}],cfg)
except RuntimeError:pass
else:raise AssertionError('Oversize prompt accepted')
result=dry_run(tasks,cfg)
result['additional_checks']=['revision_invalidation','stale_arrival_rejected',
 'B_C_equivalence','exact_retrieval','49th_call_budget_blocked','oversize_input_blocked']
(root/'offline_checks.json').write_text(json.dumps(result,indent=2)+'\n')
print('PASS: offline harness, budget and state checks; no provider inference.')
