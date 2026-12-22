"""Durable pre-dispatch physical-attempt capture; no actual dispatch or automatic retry.
All physical sends must use a unique correlation ID registered before sending.
One local SQLite file; trusted caller and storage, not a tamper-proof external ledger.
"""
from contextlib import contextmanager
from pathlib import Path
import sqlite3, re, json
from .core import Invalid, exact, identity, count, canonical, fingerprint
from .tariff_gate import amount
from .correlation import STATIC, ATTESTATION, compile_contract
from .native_tariff import assess, finish_report
from .native_bridge import decode, load_jsonl, MAX_BYTES, MAX_ROWS

START_PHYSICAL={'attempt','provider','account','model','revision','trace_id'}
START_EVIDENCE={'policy','task','attempt','runtime_sha256','label_revision','verifier'}
FINISH={'request','zero_cost_verified','gateway_status','overhead','terminal','outcome'}

class CaptureError(Invalid): pass

def require(condition, message):
    if not condition: raise CaptureError(message)

def _scope(template,binding):
    exact(template,STATIC)
    exact(binding,{'reference','attestation','gateway_path','observation_path','model_aliases'})
    require(binding['attestation']==ATTESTATION,'capture scope requires reviewed binding')
    b,c=identity(template['baseline']),identity(template['candidate'])
    tasks=template['tasks'];require(b!=c and isinstance(tasks,dict) and 0<len(tasks)<=MAX_ROWS//2,'invalid capture scope')
    for t,row in tasks.items():
        identity(t);exact(row,{'input_sha256','label_revision','verifier'})
        require(isinstance(row['input_sha256'],str) and bool(re.fullmatch('[0-9a-f]{64}',row['input_sha256'])),'invalid input digest')
        identity(row['label_revision']);identity(row['verifier'])
    require(isinstance(binding['model_aliases'],list) and binding['model_aliases'],'model aliases required')
    models=set()
    for a in binding['model_aliases']:
        exact(a,{'provider','model','revision','gateway_model','langfuse_model'})
        for v in a.values():identity(v)
        k=tuple(a[x] for x in ('provider','model','revision'));require(k not in models,'duplicate model alias');models.add(k)
    return (b,c),tasks,models

def _start(row,template,binding,validated=None):
    exact(row,{'physical','evidence'});p,e=row['physical'],row['evidence'];exact(p,START_PHYSICAL);exact(e,START_EVIDENCE)
    for v in p.values():identity(v)
    policy,task=identity(e['policy']),identity(e['task']);ordinal=count(e['attempt'])
    policies,tasks,models=validated if validated is not None else _scope(template,binding)
    require(policy in policies and task in tasks,'attempt outside frozen scope')
    require(tuple(p[k] for k in ('provider','model','revision')) in models,'model outside frozen scope')
    t=tasks[task];require(e['runtime_sha256']==t['input_sha256'] and e['label_revision']==t['label_revision'] and e['verifier']==t['verifier'],'attempt evidence differs from frozen task')
    return p['attempt'],policy,task,ordinal

def _finish(row):
    exact(row,FINISH);identity(row['request'])
    require(type(row['zero_cost_verified']) is bool and type(row['terminal']) is bool,'invalid completion flags')
    require(row['gateway_status'] in ('success','failure'),'invalid gateway status')
    require(row['outcome'] in (('passed','failed') if row['terminal'] else ('incomplete',)),'invalid outcome sequence')
    exact(row['overhead'],{'verification','human','tools','infrastructure'})
    for v in row['overhead'].values():amount(v)

def split_row(row):
    """Fixture/migration helper only; retrospective starts are NOT pre-dispatch evidence."""
    p,e=row['physical'],row['evidence']
    return {'physical':{k:p[k] for k in START_PHYSICAL},'evidence':{k:e[k] for k in START_EVIDENCE}}, {k:p[k] for k in ('request','zero_cost_verified')}|{k:e[k] for k in ('overhead','terminal','outcome')}|{'gateway_status':row['gateway_status']}

def merge(start,finish):
    return {'physical':start['physical']|{k:finish[k] for k in ('request','zero_cost_verified')},'evidence':start['evidence']|{k:finish[k] for k in ('overhead','terminal','outcome')},'gateway_status':finish['gateway_status']}

class AttemptCapture:
    def __init__(self,path):
        self.path=Path(path).resolve()
        with self._tx() as db:self._meta(db)

    @classmethod
    def create(cls,path,template,binding):
        _scope(template,binding);payload=canonical({'template':template,'binding':binding})
        require(len(payload.encode())<=MAX_BYTES,'capture scope exceeds limit')
        path=Path(path).resolve()
        with path.open('xb'):pass
        db=sqlite3.connect(path)
        try:
            db.execute('PRAGMA synchronous=FULL');db.executescript('''BEGIN IMMEDIATE;
            CREATE TABLE meta(id INTEGER PRIMARY KEY CHECK(id=1),version INTEGER NOT NULL,scope TEXT NOT NULL,scope_sha TEXT NOT NULL,sealed_sha TEXT);
            CREATE TABLE starts(id TEXT PRIMARY KEY,policy TEXT NOT NULL,task TEXT NOT NULL,ordinal INTEGER NOT NULL,provider TEXT NOT NULL,account TEXT NOT NULL,payload TEXT NOT NULL,UNIQUE(policy,task,ordinal));
            CREATE TABLE finishes(id TEXT PRIMARY KEY REFERENCES starts(id),provider TEXT NOT NULL,account TEXT NOT NULL,request TEXT NOT NULL,terminal INTEGER NOT NULL,payload TEXT NOT NULL,UNIQUE(provider,account,request));''')
            db.execute('INSERT INTO meta VALUES(1,1,?,?,NULL)',(payload,fingerprint(json.loads(payload))));db.commit()
        finally:db.close()
        return cls(path)

    @contextmanager
    def _tx(self):
        db=sqlite3.connect(self.path.as_uri()+'?mode=rw',uri=True,timeout=10)
        try:
            db.execute('PRAGMA synchronous=FULL');db.execute('PRAGMA foreign_keys=ON');db.execute('BEGIN IMMEDIATE');yield db;db.commit()
        except BaseException:db.rollback();raise
        finally:db.close()

    @staticmethod
    def _meta(db):
        r=db.execute('SELECT version,scope,scope_sha,sealed_sha FROM meta WHERE id=1').fetchone()
        require(r is not None and r[0]==1,'unknown capture schema')
        scope=json.loads(r[1]);require(fingerprint(scope)==r[2],'capture scope digest mismatch')
        return scope,r[2],r[3]

    def begin(self,row):
        """Commit before send. Duplicate begin ALWAYS rejects; never grants redispatch."""
        with self._tx() as db:
            scope,_,sealed=self._meta(db);require(sealed is None,'capture sealed')
            a,p,t,n=_start(row,**scope)
            require(db.execute('SELECT 1 FROM starts WHERE id=?',(a,)).fetchone() is None,'correlation ID already used; no redispatch')
            require(db.execute('SELECT COUNT(*) FROM starts').fetchone()[0]<MAX_ROWS,'capture row limit')
            prev=db.execute('SELECT s.ordinal,f.terminal FROM starts s LEFT JOIN finishes f ON f.id=s.id WHERE s.policy=? AND s.task=? ORDER BY s.ordinal DESC LIMIT 1',(p,t)).fetchone()
            require((prev is None and n==0) or (prev is not None and prev[0]+1==n and prev[1]==0),'previous attempt unresolved, terminal, or wrong ordinal')
            physical=row['physical'];db.execute('INSERT INTO starts VALUES(?,?,?,?,?,?,?)',(a,p,t,n,physical['provider'],physical['account'],canonical(row)))
        return a

    def finish(self,a,row):
        """Record caller-reviewed result. Identical finish may be retried, not the physical send."""
        identity(a);_finish(row);payload=canonical(row)
        with self._tx() as db:
            _,_,sealed=self._meta(db);require(sealed is None,'capture sealed')
            start=db.execute('SELECT provider,account FROM starts WHERE id=?',(a,)).fetchone();require(start is not None,'attempt not registered')
            prev=db.execute('SELECT payload FROM finishes WHERE id=?',(a,)).fetchone()
            if prev is not None:
                require(prev[0]==payload,'conflicting completion');return
            require(db.execute('SELECT 1 FROM finishes WHERE provider=? AND account=? AND request=?',(*start,row['request'])).fetchone() is None,'physical request already recorded')
            db.execute('INSERT INTO finishes VALUES(?,?,?,?,?,?)',(a,*start,row['request'],int(row['terminal']),payload))

    def status(self):
        with self._tx() as db:
            _,sha,sealed=self._meta(db);n=db.execute('SELECT COUNT(*) FROM starts').fetchone()[0];m=db.execute('SELECT COUNT(*) FROM finishes').fetchone()[0]
            return {'scope_sha256':sha,'sealed_sha256':sealed,'registered':n,'completed':m,'unresolved':n-m}

    @staticmethod
    def _materialize(db,scope,scope_sha):
        validated=_scope(**scope);policies,tasks,_=validated;groups={};rows=[];physical=set()
        for a,p,t,n,provider,account,sp,fp,request,terminal,fp_provider,fp_account in db.execute('SELECT s.id,s.policy,s.task,s.ordinal,s.provider,s.account,s.payload,f.payload,f.request,f.terminal,f.provider,f.account FROM starts s LEFT JOIN finishes f ON f.id=s.id ORDER BY s.policy,s.task,s.ordinal'):
            require(fp is not None,'unresolved physical attempt; cannot seal or evaluate')
            s,f=json.loads(sp),json.loads(fp);require(_start(s,**scope,validated=validated)==(a,p,t,n),'stored attempt index mismatch');_finish(f)
            require((s['physical']['provider'],s['physical']['account'])==(provider,account)==(fp_provider,fp_account) and f['request']==request and int(f['terminal'])==terminal,'stored completion index mismatch')
            k=(provider,account,f['request']);require(k not in physical,'duplicate physical request');physical.add(k)
            groups.setdefault((p,t),[]).append((n,f['terminal']));rows.append(merge(s,f))
        require(set(groups)=={(p,t) for p in policies for t in tasks},'incomplete frozen task-policy coverage')
        for seq in groups.values():require([n for n,_ in seq]==list(range(len(seq))) and all(not end for _,end in seq[:-1]) and seq[-1][1],'incomplete terminal sequence')
        require(db.execute('SELECT COUNT(*) FROM finishes').fetchone()[0]==len(rows),'orphan completion')
        digest=fingerprint({'scope_sha256':scope_sha,'journal':rows})
        return rows,digest

    def seal(self):
        with self._tx() as db:
            scope,sha,sealed=self._meta(db);_,digest=self._materialize(db,scope,sha)
            if sealed is None:db.execute('UPDATE meta SET sealed_sha=? WHERE id=1',(digest,))
            else:require(sealed==digest,'sealed journal digest mismatch')
        return digest

    def snapshot(self,*,expected_seal=None):
        with self._tx() as db:
            scope,sha,sealed=self._meta(db);require(sealed is not None,'journal not sealed');rows,digest=self._materialize(db,scope,sha)
            require(digest==sealed,'sealed journal digest mismatch')
            if expected_seal is not None:require(expected_seal==sealed,'external seal mismatch')
        return scope,rows,{'scope_sha256':sha,'sealed_sha256':sealed,'physical_attempts':len(rows),'external_seal_checked':expected_seal is not None}


def captured_assessment(gateway, observations, capture, *, expected_seal):
    """Reconcile a sealed capture and assess basic externally justified tariffs.

    This experimental API does not dispatch or select a deployment portfolio.
    Retain the seal independently. All physical sends must have been registered.
    """
    return _captured_report(gateway, observations, capture, expected_seal)[0]


def _captured_report(gateway, observations, capture, expected_seal):
    require(isinstance(expected_seal, str) and bool(re.fullmatch('[0-9a-f]{64}', expected_seal)), 'external seal required')
    scope, journal, receipt = capture.snapshot(expected_seal=expected_seal)
    contract, summary = compile_contract(gateway, observations, scope['template'], journal, scope['binding'])
    return assess(gateway, observations, contract) | {'capture_receipt': receipt, 'correlation': summary,
        'capture_scope': 'caller must register every physical send; identities, timing and storage remain externally trusted'}, contract


def _read(path):
    with open(path,'rb') as f:raw=f.read(MAX_BYTES+1)
    require(len(raw)<=MAX_BYTES,'input limit');return decode(raw)


def main(argv=None):
    import argparse,hashlib
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest='command',required=True)
    for cmd in ('create','begin','finish','status','seal','assess'):
        q=sub.add_parser(cmd);q.add_argument('--db',required=True)
        if cmd=='create':q.add_argument('--template',required=True);q.add_argument('--binding',required=True)
        if cmd in ('begin','finish'):q.add_argument('--record',required=True)
        if cmd=='finish':q.add_argument('--attempt',required=True)
        if cmd=='assess':
            for k in ('gateway','observations'):q.add_argument('--'+k,required=True)
            q.add_argument('--summary', help='Write Markdown to a NEW file alongside JSON stdout')
            q.add_argument('--expected-seal',required=True,help='Seal digest retained independently after capture')
    a=p.parse_args(argv)
    try:
        if a.command=='create':r=AttemptCapture.create(a.db,_read(a.template),_read(a.binding)).status()
        else:
            j=AttemptCapture(a.db)
            if a.command=='begin':r={'registered':j.begin(_read(a.record))}
            elif a.command=='finish':j.finish(a.attempt,_read(a.record));r=j.status()
            elif a.command=='status':r=j.status()
            elif a.command=='seal':r={'sealed_sha256':j.seal()}
            else:
                g,gr=load_jsonl(a.gateway);t,tr=load_jsonl(a.observations)
                r,contract=_captured_report(g,t,j,a.expected_seal)
                r['receipts']={'gateway':gr,'observations':tr}
                print(json.dumps(r,indent=2))
                return finish_report(r, contract, a.summary, (a.gateway, a.observations, a.db))
        print(json.dumps(r,indent=2));return 0
    except CaptureError as err:
        r={'status':'invalid_evidence','reason':str(err),'decision':None}
    except (Invalid,ValueError,TypeError,KeyError,OSError,sqlite3.Error,RecursionError,ArithmeticError):
        r={'status':'invalid_evidence','decision':None}
    print(json.dumps(r))
    if a.command=='assess':
        return finish_report(r, None, a.summary, (a.gateway, a.observations, a.db))
    return 2

if __name__=='__main__':raise SystemExit(main())
